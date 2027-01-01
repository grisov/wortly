# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The translations that the user has marked as right too. This module does not depend on NVDA."""

from collections.abc import Iterable, Iterator
from dataclasses import replace
from enum import Enum, auto
from typing import Any, cast

from .answers import SEPARATORS, clean, cleanTranslation, removeClarification, splitArticle
from .exercises import Question
from .wordsets import ARTICLES, LANGUAGE, Synonym, Word

# A longer text is not a translation, but e.g. pasted by mistake
MAX_LENGTH = 100
GERMAN = "de"


class OwnChange(Enum):
	"""What has happened to the answer when the user wanted it to be right."""

	ADDED = auto()
	# It was saved before and is not right any more
	REMOVED = auto()
	NOT_CHECKED = auto()
	ALREADY_RIGHT = auto()
	ARTICLE_MISSING = auto()
	# Not a translation, or nothing is typed
	UNSUITABLE = auto()


def _parseSynonym(text: str, word: Word) -> Synonym:
	"""Read a saved German answer, a noun may have its article."""
	first, _space, rest = text.partition(" ")
	return Synonym(rest, (first,)) if word.isNoun and rest and first in ARTICLES else Synonym(text, ())


def _getGermanKey(text: str, word: Word) -> str:
	return clean(_parseSynonym(text, word).de).lower()


class OwnAnswers:
	"""The answers saved by the user. They belong to the German word, so they work in all sets that contain it."""

	def __init__(self) -> None:
		"""Create an empty collection."""
		super().__init__()
		# The answers by the German word with its article and by the language
		self._answers: dict[str, dict[str, list[str]]] = {}

	def _get(self, word: Word, language: str) -> list[str]:
		return self._answers.get(word.full, {}).get(language, [])

	def _set(self, word: Word, language: str, texts: Iterable[str]) -> None:
		answers = self._answers.setdefault(word.full, {})
		answers[language] = list(texts)
		if not any(answers.values()):
			del self._answers[word.full]

	def extend(self, word: Word, withArticle: bool = False) -> Word:
		"""Add the saved answers to the accepted ones.

		:param word: the word
		:param withArticle: whether the article is a part of the answer, so the nouns saved without it do not suit
		:return: the same word with more accepted answers
		"""
		if word.full not in self._answers:
			return word
		known = {clean(text).lower() for text in (word.de, *(synonym.de for synonym in word.deAlso))}
		synonyms = [_parseSynonym(text, word) for text in self._get(word, GERMAN)]
		return replace(
			word,
			translationsAlso=(*word.translationsAlso, *self._get(word, word.language)),
			deAlso=(
				*word.deAlso,
				*(
					synonym
					for synonym in synonyms
					if clean(synonym.de).lower() not in known and (synonym.article or not withArticle)
				),
			),
		)

	def change(self, question: Question, answer: str, isWordRight: bool, isRight: bool) -> OwnChange:
		"""Save a wrong answer as a right one, or forget it if it is right only because it was saved.

		:param question: the question
		:param answer: the typed answer
		:param isWordRight: whether the word is accepted now, maybe with a wrong article
		:param isRight: whether the whole answer is accepted now
		:return: what is done
		"""
		if not question.exercise.isTranslation:
			return OwnChange.UNSUITABLE
		if question.exercise.isAnswerInGerman:
			return self._changeGerman(question, answer, isWordRight, isRight)
		return self._changeTranslation(question.word, answer, isRight)

	def _changeTranslation(self, word: Word, answer: str, isRight: bool) -> OwnChange:
		saved = self._get(word, word.language)
		parts = SEPARATORS.split(removeClarification(answer))
		typed = {cleanTranslation(part): clean(part) for part in parts if clean(part)}
		if isRight:
			left = [text for text in saved if cleanTranslation(text) not in typed]
			if left == saved:
				return OwnChange.ALREADY_RIGHT
			self._set(word, word.language, left)
			return OwnChange.REMOVED
		accepted = {cleanTranslation(text) for text in (*word.translations, *word.translationsAlso, *saved)}
		new = [text for key, text in typed.items() if key not in accepted]
		if not new or len(answer) > MAX_LENGTH:
			return OwnChange.UNSUITABLE
		self._set(word, word.language, [*saved, *new])
		return OwnChange.ADDED

	def _changeGerman(self, question: Question, answer: str, isWordRight: bool, isRight: bool) -> OwnChange:
		word = question.word
		saved = self._get(word, GERMAN)
		article, typed = splitArticle(clean(answer), word)
		others = [text for text in saved if _getGermanKey(text, word) != typed.lower()]
		if isWordRight:
			if others != saved:
				self._set(word, GERMAN, others)
				return OwnChange.REMOVED
			return OwnChange.ALREADY_RIGHT if isRight else OwnChange.UNSUITABLE
		if not typed or len(answer) > MAX_LENGTH:
			return OwnChange.UNSUITABLE
		if article not in ARTICLES:
			if question.exercise.withArticle:
				return OwnChange.ARTICLE_MISSING
			article = ""
		if word.isNoun:
			typed = typed[0].upper() + typed[1:]
		# The same noun may be saved without its article
		self._set(word, GERMAN, [*others, f"{article} {typed}".strip()])
		return OwnChange.ADDED

	def merge(self, other: "OwnAnswers") -> None:
		"""Take over the answers of another collection, they replace those of the same words.

		:param other: newer answers, maybe without some words
		"""
		self._answers.update(other._answers)

	def join(self, other: "OwnAnswers") -> int:
		"""Add the answers of another collection that are not in this one.

		:param other: answers, e.g. from another computer
		:return: the number of added answers
		"""
		count = 0
		for word, answers in other._answers.items():
			for language, texts in answers.items():
				own = self._answers.setdefault(word, {}).setdefault(language, [])
				new = [text for text in dict.fromkeys(texts) if text not in own]
				own += new
				count += len(new)
		return count

	def toData(self) -> dict[str, dict[str, list[str]]]:
		"""Convert the answers for saving.

		:return: the data for JSON
		"""
		return {
			word: {language: list(texts) for language, texts in answers.items() if texts}
			for word, answers in self._answers.items()
		}

	@classmethod
	def fromData(cls, data: object) -> tuple["OwnAnswers", bool]:
		"""Read the saved answers, damaged ones are skipped.

		:param data: the data of JSON
		:return: the answers and whether all data were valid
		"""
		own = cls()
		valid = True

		def check(condition: bool) -> bool:
			nonlocal valid
			valid = valid and condition
			return condition

		def items(value: object) -> Iterator[tuple[str, object]]:
			if check(isinstance(value, dict)):
				yield from cast(dict[str, object], value).items()

		for word, answers in items(data):
			for language, texts in items(answers):
				if not check(LANGUAGE.fullmatch(language) is not None and isinstance(texts, list)):
					continue
				good = [
					text
					for text in cast(list[Any], texts)
					if check(isinstance(text, str) and bool(clean(text)))
				]
				if good:
					own._answers.setdefault(word, {})[language] = good
		return own, valid
