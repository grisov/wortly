# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""What every exercise can do, and its questions. This module does not depend on NVDA."""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from typing import NamedTuple

from ...translation import _
from ..answers import ArticleMatch, Match, PartMatch, SentenceMatch, checkGerman
from ..letters import Message
from ..pronunciation import Pronunciation, RecordingKind
from ..wordsets import Word


class Check(NamedTuple):
	"""What is found in an answer."""

	match: Match
	# None if there is no article in the answer or in the exercise
	article: ArticleMatch | None = None
	# The parts of an answer about a verb, empty if the answer is not similar to the right one
	verbParts: tuple[PartMatch, ...] = ()
	# What is wrong in a whole sentence, None if the answer is not a sentence
	sentence: SentenceMatch | None = None


class Grade(NamedTuple):
	"""The result for one skill, before the progress is updated."""

	skill: str
	# Whether it is typed right, even if the hints revealed it
	right: bool
	isHinted: bool
	# Whether the hints told the whole of it
	isRevealed: bool


@dataclass(frozen=True)
class Question:
	"""What is asked at once. It is about a word, and the exercise knows what to ask about it."""

	exercise: "Exercise"
	word: Word
	# The number of the question if the exercise has several ones about a word, e.g. of the person in PERSONS
	variant: int = 0
	# The word set, needed only for the progress and the recordings
	setId: str = ""

	@property
	def skills(self) -> tuple[str, ...]:
		"""The skills trained by the question."""
		return self.exercise.getSkills(self)

	@property
	def answer(self) -> str:
		"""The main right answer without an article or a pronoun: hints reveal it and mistakes are explained by it."""
		return self.exercise.getAnswer(self)

	@property
	def fullAnswer(self) -> str:
		"""The right German answer as it is told and played: with the article or the pronoun."""
		return self.exercise.getFullAnswer(self)


class Exercise(ABC):
	"""An exercise: which words it is about, what is asked, how the answer is checked, and all its texts.

	A new exercise is a subclass added to the list EXERCISES of this package, the other modules do not have
	to be changed. By default a German word is typed: the simplest exercise only asks and has names.

	The questions are only about the words of the sets: the progress, the repetition and the statistics find a word
	by its set and id, so a word made up by an exercise would be asked, but never repeated. Numbers or times
	are learned with a word set that contains them.
	"""

	# Written to the history of answers and to the options, never changed after a release
	id: str
	# What is learned about a word, the progress is separate for each skill. The names are written to the file
	# with the progress, so they are never changed after a release too
	skills: tuple[str, ...]
	# Whether another exercise, which comes before this one in the list, trains the same skills
	isProgressShared = False
	# The harder exercise that replaces this one on another day when it is answered right, None if it is repeated
	harder: "Exercise | None" = None
	# Whether today's training asks about a word only until the first right answer. Such questions wait for
	# the repetitions and take a small part of the training: after an update that adds an exercise
	# it begins for all the words learned before at once
	isOnce = False
	# Whether the exercise only accompanies the learning of a word: there are many questions about each word, so they
	# take a small part of today's training, wait for the other exercises, and the word is still new after them
	isSideline = False
	# Whether the answer is typed in German. If not, i.e. it is in Ukrainian or in digits:
	# - these questions are the last in a session, so the keyboard layout is changed only once;
	# - the right answer is spoken with the result instead of being played in German;
	# - F5 spells getAnswer() instead of getFullAnswer(), which is always German and is played with F3;
	# - if isTranslation is set too, the own right answer of the user is saved as a Ukrainian translation.
	# Override answerLabel, getAnswer(), getRightAnswer() and check() too: by default they are about a German answer
	isAnswerInGerman = True
	# Whether another translation may be right: a synonym or an answer that the user saves as a right one.
	# It may not if the user sees or hears the word itself
	isTranslation = False
	# Whether the article is a part of the answer
	withArticle = False

	# The texts. They are properties: a text translated in a class attribute stays in English, because the class
	# is created before the translations are loaded

	@property
	@abstractmethod
	def name(self) -> str:
		"""The translated name."""

	@property
	@abstractmethod
	def shortName(self) -> str:
		"""The translated short name, spoken in today's training when the exercise changes: it tells what to type."""

	@property
	def progressName(self) -> str:
		"""The translated name in the progress of a word."""
		return self.name

	@property
	def answerLabel(self) -> str:
		"""The translated label of the answer field."""
		# Translators: The label of the field where a German word is typed
		return _("&Answer in German:")

	@property
	def correctionLabel(self) -> str:
		"""The translated label of the answer field after a mistake, while the right answer is to be typed.
		Without its access key it is also told before the right answer."""
		# Translators: The label of the answer field after a mistake. It is also spoken, then the right answer follows
		return _("Type the right &answer:")

	@property
	def hintTemplate(self) -> str:
		"""The translated message with a hint that does not tell the whole answer yet, {text} is what it tells."""
		# Translators: A hint, {text} is the beginning of the answer
		return _("Begins with: {text}")

	@property
	def lastHintTemplate(self) -> str:
		"""The translated message with the last hint, after it the whole answer is known."""
		# Translators: A hint that reveals the whole answer
		return _("The whole answer: {text}")

	@property
	def unsuitableTemplate(self) -> str:
		"""The translated explanation why the exercise {exercise} can't be done with the word set {wordSet}.
		Empty if it can be done with any words."""
		return ""

	def describeStarted(self, started: int, total: int) -> str:
		"""Tell how many questions about a word were already asked, if there are several ones.

		:param started: the number of questions with progress
		:param total: the number of all questions about the word
		:return: the translated text added to the name, empty if there is nothing to tell
		"""
		return ""

	# The words

	def getWords(self, words: Iterable[Word]) -> list[Word]:
		"""Choose the words suitable for the exercise.

		:param words: the words of a set
		:return: the suitable ones of these words, by default all of them
		"""
		return list(words)

	def ask(self, setId: str, words: Iterable[Word]) -> list[Question]:
		"""Create the questions about words, those not suitable for the exercise are skipped.

		:param setId: the word set, the progress is kept for each set
		:param words: the words of the set
		:return: the questions in the order of the words, by default one about each word
		"""
		return [Question(self, word, setId=setId) for word in self.getWords(words)]

	def isInPath(self, word: Word) -> bool:
		"""Whether a new word goes through the exercise in today's training. The order is that of the list EXERCISES.

		:param word: the word
		:return: by default False: the exercise is only chosen by the user, and then today's training repeats it
		"""
		return False

	def getSkills(self, question: Question) -> tuple[str, ...]:
		"""Get the skills trained by a question.

		:param question: the question
		:return: some of the skills of the exercise, by default all of them
		"""
		return self.skills

	# The question

	def makePuzzle(self, question: Question) -> str:
		"""Make what is chosen anew each time when the question is asked, e.g. the word with random gaps.
		It stays the same while the question is repeated or the hints are given.

		:param question: the question
		:return: the text passed to getText(), getSound() and getHints(), empty if nothing is random
		"""
		return ""

	@abstractmethod
	def getText(self, question: Question, puzzle: str) -> Message:
		"""Get the text of a question, it never contains the answer.

		:param question: the question
		:param puzzle: the result of makePuzzle()
		:return: the text shown in the window and on a braille display, and what is spoken:
			without the German word that is played after it
		"""

	def getSound(self, question: Question, puzzle: str) -> Pronunciation | None:
		"""Get what is played after the text of a question.

		:param question: the question
		:param puzzle: the result of makePuzzle()
		:return: a German text that does not give away the answer, None if nothing is played
		"""
		return None

	# The answer

	def getAnswer(self, question: Question) -> str:
		"""Get the main right answer without an article or a pronoun.

		:param question: the question
		:return: the text revealed by the hints and used to explain the mistakes
		"""
		return question.word.de

	def getFullAnswer(self, question: Question) -> str:
		"""Get the right German answer as it is told and played.

		:param question: the question
		:return: the answer with the article or the pronoun
		"""
		return question.word.full

	def getRightAnswer(self, question: Question) -> str:
		"""Get the right answer told to the user after a mistake.

		:param question: the question
		:return: the text, by default the full German answer
		"""
		return self.getFullAnswer(question)

	def getAnswerSound(self, question: Question) -> Pronunciation:
		"""Get what is played after the answer is checked.

		:param question: the question
		:return: the full German answer
		"""
		kind = RecordingKind.ARTICLE if question.word.article else RecordingKind.WORD
		return Pronunciation(self.getFullAnswer(question), kind)

	def getTitle(self, question: Question) -> str:
		"""Get what stands for a question in the list of hard words.

		:param question: the question
		:return: a German text, by default the word with its article
		"""
		return question.word.full

	def getHints(self, question: Question, puzzle: str) -> list[str]:
		"""Get what each hint tells.

		:param question: the question
		:param puzzle: the result of makePuzzle()
		:return: the texts, the last one is the whole answer; by default the answer letter by letter
		"""
		answer = self.getAnswer(question)
		# A space alone would look like the previous hint
		return [answer[:count] for count in range(1, len(answer) + 1) if answer[count - 1] != " "]

	def check(self, question: Question, answer: str) -> Check:
		"""Check an answer.

		:param question: the question, its word also has the answers saved by the user as right
		:param answer: the typed answer
		:return: what is found in the answer
		"""
		return Check(*checkGerman(answer, question.word, synonyms=self.isTranslation))

	def grade(self, question: Question, check: Check, hintCount: int, isRevealed: bool) -> list[Grade]:
		"""Judge each skill of a question.

		:param question: the question
		:param check: what is found in the answer
		:param hintCount: the number of the used hints
		:param isRevealed: whether they told the whole answer
		:return: the results, for one skill by default; if there are several ones, the last is about the word itself
		"""
		(skill,) = self.getSkills(question)
		return [Grade(skill, check.match.right, hintCount > 0, isRevealed)]


def askInUkrainian(word: Word) -> str:
	"""Get the Ukrainian text of a question about a German word.

	:param word: the word
	:return: the main translation, with a clarification if there is one
	"""
	return f"{word.uk[0]} ({word.hint})" if word.hint else word.uk[0]
