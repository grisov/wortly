# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Checking of the typed answers and the reasons of mistakes. This module does not depend on NVDA."""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum, auto
from functools import cache
from itertools import combinations_with_replacement
from typing import NamedTuple

from .conjugation import AUXILIARIES, PERSONS, THIRD_PERSON, Part, VerbParts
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
# A clarification of a translation: "знати (факт)"
CLARIFICATION = re.compile(r"\([^()]*\)")
# A longer answer about a verb is not analysed
MAX_VERB_WORDS = 12
PRONOUNS = frozenset("/".join(PERSONS).lower().split("/"))
# The auxiliary verbs of the perfect as they are typed in the three forms of a verb: hat, ist
PERFECT_AUXILIARIES = frozenset(AUXILIARIES[name][THIRD_PERSON] for name in ("haben", "sein"))
# Added to the number of mistakes if an auxiliary verb would be taken for another form: more than the longest
# possible difference between leaving the form out with a wrong auxiliary verb and comparing the two words
MISPLACED_AUXILIARY = 7
# Two ways to write the same, they sound alike
SPELLINGS = (
	("zu Hause", "zuhause"),
	("nach Hause", "nachhause"),
	("selbstständig", "selbständig"),
	("E-Mail", "Email"),
)
# The capital letter of these words is not that of a noun
POLITE_PRONOUNS = frozenset(("Sie", "Ihnen", "Ihr", "Ihre", "Ihren", "Ihrem", "Ihrer", "Ihres"))


class Flaw(Enum):
	"""A kind of mistake in the letters of the answer."""

	UMLAUT = auto()
	MISSING = auto()
	EXTRA = auto()
	DIFFERENT = auto()
	SWAPPED = auto()
	# A letter of another alphabet, e.g. a Latin "i" in a Cyrillic word: it may look and sound the same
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


@dataclass(frozen=True)
class PartMatch:
	"""The result of checking one part of an answer about a verb."""

	part: Part
	# Empty if the part is missing
	typed: str
	match: Match


@dataclass(frozen=True)
class WordMatch:
	"""A mistake in one word of a sentence."""

	# The number of the word in the right sentence from 1, 0 for an extra word
	number: int
	# Empty for an extra word
	expected: str
	# Empty for a missing word
	typed: str
	# The mistakes in the letters, empty if another word is typed
	edits: tuple[Edit, ...] = ()


@dataclass(frozen=True)
class SentenceMatch:
	"""What is wrong in a typed sentence."""

	mistakes: tuple[WordMatch, ...] = ()
	# Whether all words are right, but their order is not; then there are no mistakes in the words
	isOrderWrong: bool = False


def clean(text: str) -> str:
	"""Remove the differences that never matter: the Unicode form, extra spaces and trailing punctuation.

	:param text: the typed answer or an expected word
	:return: the text to compare
	"""
	return " ".join(unicodedata.normalize("NFC", text).split()).rstrip(TRAILING_PUNCTUATION)


def removeClarification(text: str) -> str:
	"""Remove the text in brackets: a clarification is shown with the right answer, so it may be typed as well.

	:param text: the typed answer or a saved translation
	:return: only the translation
	"""
	return CLARIFICATION.sub(" ", text)


def cleanTranslation(text: str) -> str:
	"""Prepare a translation for comparing: also without a clarification and stress marks, with one kind of apostrophe
	and case.

	:param text: the typed answer or an expected translation
	:return: the text to compare
	"""
	decomposed = unicodedata.normalize("NFD", removeClarification(text))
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


def checkTranslation(answer: str, word: Word) -> Match:
	"""Check a translation, any of the accepted ones is right, also several of them separated by commas.

	:param answer: the typed answer
	:param word: the word in question
	:return: the result, for several translations that of the first wrong one
	"""
	# There may be a comma in a clarification
	answer = removeClarification(answer)
	texts = (*word.translations, *word.translationsAlso)
	accepted = {key: text for text in texts if (key := cleanTranslation(text))}
	match = _matchBest(cleanTranslation(answer), accepted)
	parts = [part for part in map(cleanTranslation, SEPARATORS.split(answer)) if part]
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


def checkVerbForms(answer: str, parts: VerbParts, right: str) -> tuple[Match, tuple[PartMatch, ...]]:
	"""Check the three forms of a verb separated by commas or spaces, e.g. "geht, ging, ist gegangen".
	The auxiliary verb may be omitted. The pronouns er, sie, es are ignored.

	:param answer: the typed answer
	:param parts: the present, the preterite, the auxiliary verb and the participle
	:param right: the main right answer
	:return: the results for the whole answer and for its parts
	"""
	pronouns = PERSONS[THIRD_PERSON].split("/")
	groups = [
		[word for word in group.split() if word not in pronouns]
		for group in SEPARATORS.split(clean(answer).lower())
	]
	if sum(map(len, groups)) > MAX_VERB_WORDS:
		return Match(False, right), ()
	joined = _matchParts([word for group in groups for word in group], parts, isAuxiliaryOptional=True)
	matches = joined
	isPreteriteSkipped = len(groups) == 3 and len(groups[1]) == 1 and groups[1][0] in PERFECT_AUXILIARIES
	if len(groups) == 3 and not isPreteriteSkipped and not all(item.match.right for item in joined):
		# The commas tell for sure which form is wrong or missing
		matches = (
			*_matchParts(groups[0], parts[:1]),
			*_matchParts(groups[1], parts[1:2]),
			*_matchParts(groups[2], parts[2:], isAuxiliaryOptional=True),
		)
	return _summarizeParts(matches, right)


def checkConjugation(
	answer: str,
	parts: VerbParts,
	person: int,
	right: str,
) -> tuple[Match, tuple[PartMatch, ...]]:
	"""Check a form of a verb typed with or without a pronoun of the person.

	:param answer: the typed answer
	:param parts: the parts of the form
	:param person: the number of the person in PERSONS
	:param right: the main right answer
	:return: the results for the whole answer and for its parts
	"""
	words = clean(answer).lower().replace("/", " ").split()
	expected = PERSONS[person]
	wrongPronouns: list[str] = []
	while words and words[0] in PRONOUNS:
		pronoun = words.pop(0)
		if pronoun not in expected.lower().split("/"):
			wrongPronouns.append(pronoun)
	if len(words) > MAX_VERB_WORDS:
		return Match(False, right), ()
	match, matches = _summarizeParts(_matchParts(words, parts), right)
	if not wrongPronouns:
		return match, matches
	# Told even if the rest is not similar to the right answer
	pronounMatch = PartMatch(Part.PRONOUN, " ".join(wrongPronouns), Match(False, expected))
	return Match(False, right), (pronounMatch, *matches)


def _summarizeParts(matches: tuple[PartMatch, ...], right: str) -> tuple[Match, tuple[PartMatch, ...]]:
	"""Join the results of the parts, which are not told if the answer is not similar to the right one."""
	isSimilar = any(item.typed and (item.match.right or item.match.edits) for item in matches)
	return Match(all(item.match.right for item in matches), right), matches if isSimilar else ()


def _matchParts(
	words: list[str],
	parts: VerbParts,
	isAuxiliaryOptional: bool = False,
) -> tuple[PartMatch, ...]:
	"""Divide the typed words between the parts of the right answer so that there are as few mistakes as possible."""

	def compare(typed: str, form: str) -> int:
		# As in _matchBest: a much longer text is not compared
		isLong = len(typed) > len(form) * 2 + MAX_EDITS
		return len(typed) if isLong else len(findEdits(typed, form.lower()))

	@cache
	def countMistakes(number: int, start: int, end: int) -> int:
		part, forms = parts[number]
		typed = " ".join(words[start:end])
		if not typed:
			return 0 if isAuxiliaryOptional and part is Part.AUXILIARY else len(forms[0])
		mistakes = min(compare(typed, form) for form in forms)
		if isAuxiliaryOptional and part is not Part.AUXILIARY:
			misplaced = PERFECT_AUXILIARIES.intersection(words[start:end]).difference(" ".join(forms).split())
			mistakes += MISPLACED_AUXILIARY * len(misplaced)
		return mistakes

	def getSegments(cuts: tuple[int, ...]) -> list[tuple[int, int, int]]:
		return list(zip(range(len(parts)), (0, *cuts), (*cuts, len(words)), strict=True))

	def rate(cuts: tuple[int, ...]) -> tuple[int, int]:
		mistakes = [countMistakes(*segment) for segment in getSegments(cuts)]
		# Of equal variants the one with more right parts is better
		return sum(mistakes), -mistakes.count(0)

	best = min(combinations_with_replacement(range(len(words) + 1), len(parts) - 1), key=rate)
	result: list[PartMatch] = []
	for number, start, end in getSegments(best):
		part, forms = parts[number]
		typed = " ".join(words[start:end])
		match = _matchBest(typed, {form.lower(): form for form in forms})
		if not typed and isAuxiliaryOptional and part is Part.AUXILIARY:
			match = Match(True, forms[0])
		result.append(PartMatch(part, typed, match))
	return tuple(result)


def splitSentence(text: str) -> list[str]:
	"""Divide a sentence into words without the punctuation.

	:param text: the sentence
	:return: the words
	"""
	words: list[str] = re.findall(r"[^\s.,;:!?…\"„“”«»()]+", unicodedata.normalize("NFC", text))
	# A dash between words is punctuation too
	return [word for word in words if any(map(str.isalnum, word))]


def checkSentence(answer: str, sentence: str, others: Iterable[str] = ()) -> tuple[Match, SentenceMatch]:
	"""Check a whole sentence. The punctuation does not matter, and the capital letters only bring a remark.

	:param answer: the typed answer
	:param sentence: the right sentence
	:param others: the same sentence with other right orders of its words
	:return: the result for the whole answer, and what is wrong in it
	"""
	typed, expected = splitSentence(answer), splitSentence(sentence)
	right = " ".join(expected)
	# Comparing e.g. a whole pasted text would freeze NVDA, and the message would repeat it
	if not typed or len(" ".join(typed)) > len(right) * 2 + MAX_EDITS:
		return Match(False, right), SentenceMatch()
	respelled = [sentence.replace(*spelling) for spelling in SPELLINGS if spelling[0] in sentence]
	variants = map(splitSentence, (sentence, *others, *respelled))
	# The mistakes are explained by the closest variant, although the right answer is always the main one
	results = [(_compareWords(typed, variant), variant) for variant in variants]
	mistakes, matched = min(results, key=lambda result: len(result[0]))
	if mistakes:
		isOrderWrong = _isSameWords(typed, expected)
		return Match(False, right), SentenceMatch(() if isOrderWrong else mistakes, isOrderWrong)
	isCapitalMissing = any(
		word.isalpha() and word[0].isupper() and other[0].islower() and word not in POLITE_PRONOUNS
		# The first word has a capital letter even if it is not a noun
		for word, other in zip(matched[1:], typed[1:], strict=True)
	)
	return Match(True, right, capitalMissing=isCapitalMissing), SentenceMatch()


class _Mistakes(NamedTuple):
	"""The mistakes in the beginning of a sentence and how serious they are together."""

	price: float = 0
	words: tuple[WordMatch, ...] = ()

	def add(self, word: WordMatch, price: float = 1) -> "_Mistakes":
		return _Mistakes(self.price + price, (*self.words, word))


def _compareWords(typed: list[str], expected: list[str]) -> tuple[WordMatch, ...]:
	"""Find the smallest set of mistakes in the words of a sentence, in the order of the words."""

	def compare(before: _Mistakes, word: str, right: str, number: int) -> _Mistakes:
		match = _matchBest(word.lower(), {right.lower(): right})
		if match.right:
			return before
		# Another word instead of the right one is cheaper than a missing and an extra one,
		# but more expensive than a word with a mistake in it
		return before.add(WordMatch(number, right, word, match.edits), 1 if match.edits else 1.5)

	# Each row is for the typed words up to the current one, each item for the right words up to its number
	rows: list[list[_Mistakes]] = [[_Mistakes()]]
	for number, right in enumerate(expected, 1):
		rows[0].append(rows[0][-1].add(WordMatch(number, right, "")))
	for word in typed:
		previous = rows[-1]
		row = [previous[0].add(WordMatch(0, "", word))]
		for number, right in enumerate(expected, 1):
			variants = (
				compare(previous[number - 1], word, right, number),
				previous[number].add(WordMatch(0, "", word)),
				row[-1].add(WordMatch(number, right, "")),
			)
			row.append(min(variants, key=lambda variant: variant.price))
		rows.append(row)
	return rows[-1][-1].words


def _isSameWords(typed: list[str], expected: list[str]) -> bool:
	"""Whether the words are the same in any order, also typed without a German keyboard layout."""
	rest = [word.lower() for word in expected]
	for word in typed:
		found = next((item for item in rest if _matchBest(word.lower(), {item: item}).right), None)
		if found is None:
			return False
		rest.remove(found)
	return not rest
