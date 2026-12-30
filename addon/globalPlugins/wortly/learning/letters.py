# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The messages for speech and braille and the spelling of words. This module does not depend on NVDA."""

import unicodedata
from typing import NamedTuple

from ..translation import _

# Shown instead of a letter that is to be guessed
GAP = "_"


class Message(NamedTuple):
	"""A message to the user."""

	speech: str
	# Shows the letters themselves instead of their names
	braille: str


def getLetterName(letter: str) -> str:
	"""Name a letter that a voice may skip or read as another one.

	:param letter: a letter
	:return: its translated name or the letter itself
	"""
	names = {
		# Translators: The name of the German letter ä
		"ä": _("a umlaut"),
		# Translators: The name of the German letter ö
		"ö": _("o umlaut"),
		# Translators: The name of the German letter ü
		"ü": _("u umlaut"),
		# Translators: The name of the German letter ß
		"ß": _("eszett"),
		# Translators: The name of the Belarusian letter ў, it sounds like the usual u
		"ў": _("short u"),
		# Translators: A letter that is not shown in a German word, spoken when the word is spelled
		GAP: _("gap"),
		# Translators: The name of the space character in the explanation of a mistake
		" ": _("space"),
		# Translators: The name of the hyphen character in the explanation of a mistake
		"-": _("hyphen"),
		# Translators: The name of the apostrophe character in the explanation of a mistake
		"’": _("apostrophe"),
	}
	return names.get(letter, letter)


def showLetter(letter: str) -> str:
	"""Get a letter for braille.

	:param letter: a letter
	:return: the letter itself, only a space has a name
	"""
	return letter if letter.strip() else getLetterName(letter)


def spell(text: str) -> Message:
	"""Spell a text.

	:param text: the text
	:return: the names of its letters for speech, the text itself for braille
	"""
	names: list[str] = []
	for letter in text:
		name = getLetterName(letter.lower())
		# Translators: A capital letter in a spelled word
		names.append(_("capital {letter}").format(letter=name) if letter.isupper() else name)
	return Message(", ".join(names), text)


def splitByAlphabet(text: str) -> list[tuple[str, bool]]:
	"""Split a text into the parts in the Cyrillic and in another alphabet.
	The spaces, digits and punctuation marks stay with the letters before them.

	:param text: the text
	:return: the parts and whether each of them is Cyrillic, together they are the whole text
	"""
	parts: list[tuple[str, bool]] = []
	# The characters before the first letter
	start = ""
	for char in text:
		# An apostrophe may also be a letter for Unicode, but it belongs to no alphabet
		if char.isalpha() and unicodedata.category(char) != "Lm":
			isCyrillic = unicodedata.name(char, "").startswith("CYRILLIC")
			if not parts or parts[-1][1] != isCyrillic:
				parts.append((start, isCyrillic))
				start = ""
		if parts:
			parts[-1] = parts[-1][0] + char, parts[-1][1]
		else:
			start += char
	return parts or [(text, False)]
