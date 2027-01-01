# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The exercise with numbers, times and prices. This module does not depend on NVDA."""

from collections.abc import Iterable
from typing import override

from ...translation import _
from ..answers import Match
from ..letters import Message
from ..numbers import isSameNumber
from ..pronunciation import Pronunciation, RecordingKind
from ..wordsets import Word
from .base import Check, Exercise, Question


class NumberByEar(Exercise):
	"""A German number, time or price is played and typed in digits."""

	id = "numberByEar"
	skills = ("numberByEar",)
	isAnswerInGerman = False

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: a German number, time or price is played and typed in digits
		return _("Numbers, times and prices, by ear")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: a German number, time or price is played and typed in digits
		return _("In digits")

	@property
	@override
	def answerLabel(self) -> str:
		# Translators: The label of the field where a number, a time or a price is typed in digits
		return _("&Answer in digits:")

	@property
	@override
	def unsuitableTemplate(self) -> str:
		# Translators: Shown when there are no numbers, times or prices in the word set
		return _("The exercise “{exercise}” needs numbers, but the word set “{wordSet}” has none.")

	@override
	def getWords(self, words: Iterable[Word]) -> list[Word]:
		return [word for word in words if word.number]

	@override
	def isInPath(self, word: Word) -> bool:
		"""It takes the place of the translation from German."""
		return bool(word.number)

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		# Translators: The question of the exercise in which a German number, time or price is only played
		return Message("", _("Listen and type it in digits."))

	@override
	def getSound(self, question: Question, puzzle: str) -> Pronunciation:
		return Pronunciation(question.word.de, RecordingKind.WORD)

	@override
	def getAnswer(self, question: Question) -> str:
		return question.word.number

	@override
	def getRightAnswer(self, question: Question) -> str:
		return question.word.number

	@override
	def check(self, question: Question, answer: str) -> Check:
		number = question.word.number
		return Check(Match(isSameNumber(answer, number), number))
