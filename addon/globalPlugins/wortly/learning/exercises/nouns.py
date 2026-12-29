# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The exercises about nouns: their articles and their plural. This module does not depend on NVDA."""

from collections.abc import Iterable
from typing import override

from ...translation import _
from ..answers import checkPlural
from ..letters import Message
from ..pronunciation import Pronunciation, RecordingKind
from ..wordsets import Word
from .base import Check, Exercise, Grade, Question, askInUkrainian


def hasArticleToLearn(word: Word) -> bool:
	"""Whether the article of a word is worth asking.

	:param word: the word
	:return: False also for the nouns used only in the plural: they all have "die"
	"""
	return bool(word.article) and not word.pluralOnly


class _NounExercise(Exercise):
	"""An exercise only with nouns."""

	@property
	@override
	def unsuitableTemplate(self) -> str:
		# Translators: Shown when the word set has no suitable nouns for the exercise
		return _("The exercise “{exercise}” needs nouns, but the word set “{wordSet}” has none.")


class _ArticleExercise(_NounExercise):
	"""An exercise in which a noun is typed with its article. The article and the noun have separate skills."""

	skills = ("article", "dictation")
	withArticle = True

	@property
	@override
	def progressName(self) -> str:
		# Translators: The name of the progress shared by the two exercises with nouns and articles
		return _("Nouns with the article")

	@property
	@override
	def answerLabel(self) -> str:
		# Translators: The label of the field where a German noun is typed with its article
		return _("&Answer, article and noun:")

	@override
	def getWords(self, words: Iterable[Word]) -> list[Word]:
		return [word for word in words if hasArticleToLearn(word)]

	@override
	def getHints(self, question: Question, puzzle: str) -> list[str]:
		"""Tell the whole article first, then the noun letter by letter."""
		article = " / ".join(question.word.article)
		return [article, *(f"{article} {hint}" for hint in super().getHints(question, puzzle))]

	@override
	def grade(self, question: Question, check: Check, hintCount: int, isRevealed: bool) -> list[Grade]:
		articleSkill, wordSkill = self.skills
		grades = [Grade(wordSkill, check.match.right, hintCount > 1, isRevealed)]
		if check.article is not None:
			# The first hint is the whole article
			isTold = hintCount > 0
			grades.insert(0, Grade(articleSkill, check.article.right, isTold, isTold))
		return grades


class ArticleByEar(_ArticleExercise):
	"""A German noun is played, it is typed with its article."""

	id = "articleByEar"

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: a German noun is played, it is typed with its article
		return _("Nouns with the article, by ear")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: a German noun is played and typed with its article
		return _("Dictation with the article")

	@override
	def isInPath(self, word: Word) -> bool:
		return hasArticleToLearn(word)

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		# Translators: The question of the exercise in which a German noun is only played
		return Message("", _("Listen and type the noun with its article."))

	@override
	def getSound(self, question: Question, puzzle: str) -> Pronunciation:
		return Pronunciation(question.word.de, RecordingKind.WORD)


class ArticleTranslation(_ArticleExercise):
	"""A Ukrainian word is spoken, its German translation is typed with the article."""

	id = "articleTranslation"
	isProgressShared = True
	isTranslation = True

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: a Ukrainian word is spoken, a German noun is typed with its article
		return _("Nouns with the article, from Ukrainian")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: the German translation is typed with its article
		return _("Into German with the article")

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		translation = askInUkrainian(question.word)
		return Message(translation, translation)


class Plural(_NounExercise):
	"""A German noun is played, its plural is typed."""

	id = "plural"
	skills = ("plural",)

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: a German noun is played, its plural is typed
		return _("Plural of nouns")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: the plural of a German noun is typed
		return _("Plural")

	@property
	@override
	def answerLabel(self) -> str:
		# Translators: The label of the field where the plural of a German noun is typed
		return _("&Answer in the plural:")

	@override
	def getWords(self, words: Iterable[Word]) -> list[Word]:
		"""Choose the nouns that have both numbers."""
		return [word for word in words if word.plural and not word.pluralOnly]

	@override
	def isInPath(self, word: Word) -> bool:
		return bool(self.getWords([word]))

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		translation = askInUkrainian(question.word)
		return Message(f"{translation}.", f"{translation}. {question.word.full}")

	@override
	def getSound(self, question: Question, puzzle: str) -> Pronunciation:
		return Pronunciation(question.word.full, RecordingKind.ARTICLE)

	@override
	def getAnswer(self, question: Question) -> str:
		return question.word.plural or ""

	@override
	def getFullAnswer(self, question: Question) -> str:
		return question.word.fullPlural

	@override
	def getAnswerSound(self, question: Question) -> Pronunciation:
		return Pronunciation(self.getFullAnswer(question), RecordingKind.PLURAL)

	@override
	def check(self, question: Question, answer: str) -> Check:
		return Check(*checkPlural(answer, question.word))
