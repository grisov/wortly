# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The exercises with any words: the translation and the spelling. This module does not depend on NVDA."""

import random
from typing import override

from ...translation import _
from ..answers import Match, checkTranslation
from ..letters import GAP, Message, spell
from ..numbers import isSameNumber
from ..pronunciation import Pronunciation, RecordingKind
from ..wordsets import Word
from .base import Check, Exercise, Question, getPrompt
from .nouns import hasArticleToLearn

# The part of the letters replaced with gaps
GAP_SHARE = 0.4


def chooseGaps(text: str) -> tuple[int, ...]:
	"""Choose the letters to replace with gaps, never the first letter of a word.

	:param text: a German word or a phrase
	:return: the positions of the letters in ascending order, at least one if the text has a suitable letter
	"""
	letters = [index for index, char in enumerate(text) if char.isalpha()]
	suitable = [index for index in letters if index and text[index - 1].isalpha()]
	count = min(max(1, round(len(letters) * GAP_SHARE)), len(suitable))
	return tuple(sorted(random.sample(suitable, count)))


class IntoGerman(Exercise):
	"""The translation of a word is spoken, the German word is typed."""

	id = "uk2de"
	skills = ("uk2de",)
	isTranslation = True

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: the translation of a word is spoken, the German word is typed
		return _("Translation into German")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: the German translation is typed
		return _("Into German")

	@override
	def isInPath(self, word: Word) -> bool:
		return True

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		translation = getPrompt(question.word)
		return Message(translation, translation)


class MissingLetters(Exercise):
	"""The translation of a word and the German word with gaps instead of some letters, the whole German word is typed."""

	id = "missingLetters"
	skills = ("missingLetters",)

	def __init__(self, harder: Exercise) -> None:
		"""Create the exercise.

		:param harder: the exercise that replaces this one when it is answered right
		"""
		super().__init__()
		self.harder = harder

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: the translation of a word and the German word with gaps
		return _("Missing letters")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: a German word shown with gaps is typed
		return _("Missing letters")

	@property
	@override
	def answerLabel(self) -> str:
		# Translators: The label of the field where a German word shown with gaps is typed
		return _("&Answer, the whole word:")

	@property
	@override
	def hintTemplate(self) -> str:
		# Translators: A hint, {text} is the German word in which one more gap is filled
		return _("One more gap is filled: {text}")

	@override
	def isInPath(self, word: Word) -> bool:
		return True

	@override
	def makePuzzle(self, question: Question) -> str:
		"""Replace some letters of the German word with gaps."""
		gaps = chooseGaps(question.word.de)
		return "".join(GAP if index in gaps else char for index, char in enumerate(question.word.de))

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		translation, spelled = getPrompt(question.word), spell(puzzle)
		return Message(f"{translation}. {spelled.speech}", f"{translation}. {spelled.braille}")

	@override
	def getHints(self, question: Question, puzzle: str) -> list[str]:
		"""Fill the gaps one by one."""
		gaps = [index for index, char in enumerate(puzzle) if char == GAP]
		word = question.word.de
		# A word may be too short for gaps
		return [word[: gap + 1] + puzzle[gap + 1 :] for gap in gaps] or super().getHints(question, puzzle)


class FromGerman(Exercise):
	"""A German word is played, its translation is typed."""

	id = "de2uk"
	skills = ("de2uk",)
	isAnswerInGerman = False
	isTranslation = True

	def __init__(self, harder: Exercise) -> None:
		"""Create the exercise.

		:param harder: the exercise that replaces this one when it is answered right
		"""
		super().__init__()
		self.harder = harder

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: a German word is played, its translation is typed
		return _("Translation from German, by ear")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: the translation of a German word is typed
		return _("From German")

	@property
	@override
	def answerLabel(self) -> str:
		# Translators: The label of the field where the translation of a German word is typed
		return _("&Answer, the translation:")

	@override
	def isInPath(self, word: Word) -> bool:
		"""A number is understood if it is typed in digits, that is another exercise."""
		return not word.number

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		return Message("", question.word.de)

	@override
	def getSound(self, question: Question, puzzle: str) -> Pronunciation:
		return Pronunciation(question.word.de, RecordingKind.WORD)

	@override
	def getAnswer(self, question: Question) -> str:
		return question.word.translations[0]

	@override
	def getRightAnswer(self, question: Question) -> str:
		"""Get all main translations, with the clarification: "знати" alone does not tell kennen from wissen."""
		return ", ".join([getPrompt(question.word), *question.word.translations[1:]])

	@override
	def check(self, question: Question, answer: str) -> Check:
		word = question.word
		if word.number and isSameNumber(answer, word.number):
			return Check(Match(right=True, expected=word.translations[0]))
		return Check(checkTranslation(answer, word))


class WordByEar(Exercise):
	"""A German word is played and typed."""

	id = "wordByEar"
	skills = ("wordByEar",)

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: a German word is played and typed
		return _("Dictation, by ear")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: a German word is played and typed
		return _("Dictation")

	@override
	def isInPath(self, word: Word) -> bool:
		"""The other words have a dictation with the article."""
		return not hasArticleToLearn(word)

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		# Translators: The question of the exercise in which a German word is only played
		return Message("", _("Listen and type the word."))

	@override
	def getSound(self, question: Question, puzzle: str) -> Pronunciation:
		return Pronunciation(question.word.de, RecordingKind.WORD)
