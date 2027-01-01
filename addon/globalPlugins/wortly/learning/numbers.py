# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Numbers, times and prices typed in digits. This module does not depend on NVDA."""

import re

# How a word set writes them: a time "3:15", a price "2,50", also "34,00" and "0,75", any other number "1200"
FORMAT = re.compile(r"\d{1,2}:\d{2}|\d+,\d{2}|\d+")
MAX_LENGTH = 50


def _compileUnit(words: str) -> re.Pattern[str]:
	return re.compile(rf"(?<!\w)(?:{words})(?!\w)\.?")


# The units in every language of the add-on and the letters that replace them. A unit of another kind is not replaced,
# so the answer is wrong: "16 Euro 30" is not a time. The Ukrainian "год" is an hour, the Belarusian one is a year
TIME_UNITS = {"H": _compileUnit(r"uhr|h|год\w*|гадз\w*"), "M": _compileUnit(r"min\w*|хв\w*")}
PRICE_UNITS = {"E": _compileUnit(r"eur|euro|євро|еўра"), "C": _compileUnit(r"cent|ct|цент\w*|цэнт\w*")}
YEAR_UNITS = {"Y": _compileUnit(r"jahr|рік|року|р|год|годзе|года")}

# Thousands may be separated
INTEGER = r"(\d{1,3}(?:[ .,]\d{3})+|\d+)"
NUMBER = re.compile(rf"{INTEGER}(?: ?Y)?")
TIME = re.compile(r"(\d{1,2})[:. -]*(\d{2})?(?: ?H)?")
TIME_WITH_UNITS = re.compile(r"(\d{1,2}) ?H[ ,]*(?:(\d{1,2})(?: ?M)?)?")
PRICE = re.compile(rf"(E ?)?{INTEGER}(?:[., -]+(\d{{1,2}}))?( ?E)?")
PRICE_WITH_UNITS = re.compile(r"(\d+) ?E[ ,]*(\d{1,2})(?: ?C)?")
CENTS = re.compile(r"(\d+) ?C")


def _normalize(answer: str, units: dict[str, re.Pattern[str]]) -> str:
	"""Separate the digits from the words and replace the units."""
	answer = re.sub(r"(?<=\d)(?=[^\W\d])|(?<=[^\W\d])(?=\d)", " ", answer.lower().replace("€", " euro "))
	for letter, pattern in units.items():
		answer = pattern.sub(f" {letter} ", answer)
	return " ".join(answer.split()).strip(" .,;!")


def _toInt(text: str) -> int:
	return int(re.sub(r"\D", "", text))


def _isSameTime(answer: str, number: str) -> bool:
	answer = _normalize(answer, TIME_UNITS)
	typed = TIME.fullmatch(answer) or TIME_WITH_UNITS.fullmatch(answer)
	if not typed:
		return False
	hour, minute = map(int, number.split(":"))
	# "halb vier" is said in the afternoon too, but "null Uhr dreißig" and "fünfzehn Uhr dreißig" are exact
	hours = {hour, (hour + 12) % 24} if 1 <= hour <= 12 else {hour}
	return int(typed[1]) in hours and int(typed[2] or 0) == minute


def _isSamePrice(answer: str, number: str) -> bool:
	answer = _normalize(answer, PRICE_UNITS)
	expected = tuple(map(int, number.split(",")))
	if typed := CENTS.fullmatch(answer):
		return (0, int(typed[1])) == expected
	if typed := PRICE_WITH_UNITS.fullmatch(answer):
		# "5 Euro 5" is 5,05
		return (int(typed[1]), int(typed[2])) == expected
	typed = PRICE.fullmatch(answer)
	if not typed:
		return False
	hasEuro = bool(typed[1] or typed[4])
	# Only cents are said, so they may be typed without the zero
	if not expected[0] and typed[3] is None and not hasEuro:
		return _toInt(typed[2]) == expected[1]
	# "2,5" is 2,50
	return (_toInt(typed[2]), int((typed[3] or "").ljust(2, "0"))) == expected


def isSameNumber(answer: str, number: str) -> bool:
	"""Check a number, a time or a price typed in digits.

	:param answer: the typed answer, the separators may be different and the right units may be typed too
	:param number: the right one as it is written in a word set
	:return: whether they mean the same
	"""
	if len(answer) > MAX_LENGTH:
		return False
	if ":" in number:
		return _isSameTime(answer, number)
	if "," in number:
		return _isSamePrice(answer, number)
	typed = NUMBER.fullmatch(_normalize(answer, YEAR_UNITS))
	return typed is not None and _toInt(typed[1]) == int(number)
