# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Checking of the typed answers and the reasons of mistakes. This module does not depend on NVDA."""

import re
import unicodedata
from dataclasses import dataclass
from enum import Enum, auto

from .wordsets import ARTICLES, Word

# The letters that can be typed without a German keyboard layout
DIGRAPHS = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}
UMLAUTS = {"ä": "a", "ö": "o", "ü": "u"}
TRAILING_PUNCTUATION = " .,;:!?…"
# Characters typed as an apostrophe on different keyboards, replaced with the first one
APOSTROPHES = "’'ʼ‘`´′＇ʹ"
# The combining acute and grave accents
STRESS_MARKS = ("\u0301", "\u0300")
# An answer with more mistakes is another word rather than a misspelled one
MAX_EDITS = 2
# Other words that may be typed instead of the article
OTHER_ARTICLES = ("den", "dem", "des", "ein", "eine", "einen", "einem", "einer", "eines")
# Separate several translations typed in one answer
SEPARATORS = re.compile("[,;/]")


class Flaw(Enum):
	"""A kind of mistake in the letters of the answer."""

	UMLAUT = auto()
	MISSING = auto()
	EXTRA = auto()
	DIFFERENT = auto()
	SWAPPED = auto()
	# A letter of another alphabet, e.g. a Latin "i" in a Ukrainian word: it may look and sound the same
	LATIN = auto()
	CYRILLIC = auto()
	# The space between the article and the noun is not typed
	SPACE = auto()


@dataclass(frozen=True)
class Edit:
	"""One mistake in the letters of the answer."""

	flaw: Flaw
	# The number of the letter from 1: in the answer for an extra letter, otherwise in the right word
	position: int
	typed: str
	expected: str


@dataclass(frozen=True)
class Match:
	"""The result of comparing the answer with the accepted words."""

	right: bool
	# The accepted word closest to the answer
	expected: str
	# The mistakes, empty if the answer is right or is not similar to the expected word
	edits: tuple[Edit, ...] = ()
	# Whether a noun is typed without its capital letter
	capitalMissing: bool = False


class ArticleFlaw(Enum):
	"""A kind of mistake in the article."""

	WRONG = auto()
	MISSING = auto()


@dataclass(frozen=True)
class ArticleMatch:
	"""The result of checking the article."""

	flaw: ArticleFlaw | None
	typed: str
	# The right articles of the word that is typed: the word being learned or its synonym
	expected: tuple[str, ...]

	@property
	def right(self) -> bool:
		"""Whether the article is right."""
		return self.flaw is None


def clean(text: str) -> str:
	"""Remove the differences that never matter: the Unicode form, extra spaces and trailing punctuation.

	:param text: the typed answer or an expected word
	:return: the text to compare
	"""
	return " ".join(unicodedata.normalize("NFC", text).split()).rstrip(TRAILING_PUNCTUATION)


def cleanUkrainian(text: str) -> str:
	"""Prepare a Ukrainian text for comparing: also without stress marks, with one kind of apostrophe and case.

	:param text: the typed answer or an expected translation
	:return: the text to compare
	"""
	decomposed = unicodedata.normalize("NFD", text)
	text = clean("".join(char for char in decomposed if char not in STRESS_MARKS)).lower()
	return "".join(APOSTROPHES[0] if char in APOSTROPHES else char for char in text)


def _compareLetters(typed: str, expected: str) -> Flaw | None:
	if typed == expected:
		return None
	if UMLAUTS.get(expected) == typed:
		return Flaw.UMLAUT
	# The names of letters begin with the alphabet, e.g. LATIN SMALL LETTER I
	alphabets = tuple(unicodedata.name(letter, "").partition(" ")[0] for letter in (typed, expected))
	return {("LATIN", "CYRILLIC"): Flaw.LATIN, ("CYRILLIC", "LATIN"): Flaw.CYRILLIC}.get(
		alphabets,
		Flaw.DIFFERENT,
	)


def findEdits(typed: str, expected: str) -> list[Edit]:
	"""Find the smallest set of mistakes that turns the expected word into the typed one.
	ae, oe, ue and ss typed for ä, ö, ü and ß are not mistakes.

	:param typed: the typed word in lower case
	:param expected: the expected word in lower case
	:return: the mistakes in the order of letters, empty if the words are equal
	"""
	# Each cell has the number of mistakes, the previous cell and the last mistake (optimal string alignment)
	type Cell = tuple[int, tuple[int, int] | None, Edit | None]
	table: dict[tuple[int, int], Cell] = {(0, 0): (0, None, None)}
	for i in range(len(typed) + 1):
		for j in range(len(expected) + 1):
			steps: list[Cell] = []

			def step(di: int, dj: int, flaw: Flaw | None) -> None:
				edit = None
				if flaw is not None:
					position = i if flaw is Flaw.EXTRA else j - dj + 1
					edit = Edit(flaw, position, typed[i - di : i], expected[j - dj : j])
				previous = (i - di, j - dj)
				steps.append((table[previous][0] + (edit is not None), previous, edit))

			if i and j:
				step(1, 1, _compareLetters(typed[i - 1], expected[j - 1]))
			if i > 1 and j and DIGRAPHS.get(expected[j - 1]) == typed[i - 2 : i]:
				step(2, 1, None)
			if i > 1 and j > 1 and typed[i - 2 : i] == expected[j - 1] + expected[j - 2]:
				step(2, 2, Flaw.SWAPPED)
			if j:
				step(0, 1, Flaw.MISSING)
			if i:
				step(1, 0, Flaw.EXTRA)
			if steps:
				table[i, j] = min(steps, key=lambda cell: cell[0])
	edits: list[Edit] = []
	position: tuple[int, int] | None = (len(typed), len(expected))
	while position is not None:
		_count, position, edit = table[position]
		if edit is not None:
			edits.append(edit)
	return edits[::-1]


def _matchBest(typed: str, accepted: dict[str, str]) -> Match:
	"""Compare the answer with all accepted words.

	:param typed: the prepared answer
	:param accepted: the accepted words by their prepared forms, the main one is the first
	:return: the result for the closest word, or for the main one if the answer is not similar to any
	"""
	main = next(iter(accepted.values()))
	if not typed:
		return Match(False, main)
	results = [
		(findEdits(typed, prepared), word, len(prepared))
		for prepared, word in accepted.items()
		# Even if every letter is typed with two ones, a longer answer has too many mistakes.
		# Comparing e.g. a whole pasted text would freeze NVDA
		if len(typed) <= len(prepared) * 2 + MAX_EDITS
	]
	if not results:
		return Match(False, main)
	edits, word, length = min(results, key=lambda result: len(result[0]))
	if not edits:
		return Match(True, word)
	if len(edits) <= MAX_EDITS and len(edits) * 2 < length:
		return Match(False, word, tuple(edits))
	return Match(False, main)


def checkUkrainian(answer: str, word: Word) -> Match:
	"""Check a Ukrainian translation, any of the accepted ones is right, also several of them separated by commas.

	:param answer: the typed answer
	:param word: the word in question
	:return: the result, for several translations that of the first wrong one
	"""
	accepted = {cleanUkrainian(text): text for text in (*word.uk, *word.ukAlso)}
	match = _matchBest(cleanUkrainian(answer), accepted)
	parts = [part for part in map(cleanUkrainian, SEPARATORS.split(answer)) if part]
	if match.right or not 1 < len(parts) <= len(accepted):
		return match
	matches = [_matchBest(part, accepted) for part in parts]
	return next((match for match in matches if not match.right), matches[0])


def _isLikeArticle(text: str) -> bool:
	"""Whether it is an article, another form of it or an article with one mistake."""
	if text in ARTICLES or text in OTHER_ARTICLES:
		return True
	return len(text) <= 4 and any(len(findEdits(text, article)) == 1 for article in ARTICLES)


def splitArticle(answer: str, word: Word) -> tuple[str, str]:
	"""Separate the article typed before a noun.

	:param answer: the prepared answer
	:param word: the word in question
	:return: the article in lower case, empty if there is none, and the rest of the answer
	"""
	first, _space, rest = answer.partition(" ")
	first = first.lower()
	if word.isNoun and (first in ARTICLES or (rest and " " not in word.de and _isLikeArticle(first))):
		return first, rest
	return "", answer


def checkGerman(answer: str, word: Word, synonyms: bool = True) -> tuple[Match, ArticleMatch | None]:
	"""Check a German word typed with or without its article.

	:param answer: the typed answer
	:param word: the word in question
	:param synonyms: whether the German synonyms are accepted too
	:return: the results for the word and for the article;
		the article is that of the typed synonym, if it is one, and None for a word without an article
	"""
	articles = {word.de: word.article}
	if synonyms:
		articles |= {synonym.de: synonym.article for synonym in word.deAlso if synonym.de != word.de}
	return _checkForms(answer, word, articles)


def checkPlural(answer: str, word: Word) -> tuple[Match, ArticleMatch | None]:
	"""Check the plural of a noun typed with or without its article.

	:param answer: the typed answer
	:param word: the noun in question, it must have a plural
	:return: the results for the word and for the article
	"""
	forms = (word.plural or "", *word.pluralAlso)
	match, article = _checkForms(answer, word, dict.fromkeys(forms, ("die",)))
	if (
		match.right
		and match.expected == word.de
		and article is not None
		and article.flaw is ArticleFlaw.WRONG
	):
		# The singular typed back, e.g. "der Enkel": only the article tells it from the plural "die Enkel"
		match = Match(False, match.expected)
	return match, article


def _checkForms(
	answer: str,
	word: Word,
	articles: dict[str, tuple[str, ...]],
) -> tuple[Match, ArticleMatch | None]:
	"""Check an answer that may be typed with an article.

	:param answer: the typed answer
	:param word: the word in question
	:param articles: the accepted words with their right articles, the main one is the first
	:return: the results for the word and for the article
	"""
	article, typed = splitArticle(clean(answer), word)
	accepted = {clean(text).lower(): text for text in articles}
	match = _matchBest(typed.lower(), accepted)
	if word.isNoun and not article and not match.right:
		# The whole rest must be right: the answer may be another word that merely begins like an article
		prefix = typed[:3].lower()
		joined = _matchBest(typed[3:].lower(), accepted)
		if prefix in ARTICLES and joined.right:
			article = prefix
			match = Match(False, joined.expected, (Edit(Flaw.SPACE, 4, "", " "),))
	if match.right and word.isNoun and typed[0].islower() and match.expected[0].isupper():
		match = Match(True, match.expected, capitalMissing=True)
	expected = articles[match.expected]
	if not expected:
		return match, None
	flaw = None
	if article not in expected:
		flaw = ArticleFlaw.WRONG if article else ArticleFlaw.MISSING
	return match, ArticleMatch(flaw, article, expected)
