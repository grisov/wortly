# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The flow of a training session: questions, checking, repeated words. This module does not depend on NVDA."""

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date

from .answers import ArticleMatch, Match, PartMatch, SentenceMatch, clean
from .exercises import Exercise, Grade, Question
from .letters import Message
from .ownanswers import OwnAnswers, OwnChange
from .pronunciation import Pronunciation
from .repetition import Card, CardKey, Progress, spreadWords
from .wordsets import Word

# A question with a mistake comes back after this number of other ones
REPEAT_AFTER = 3


@dataclass(frozen=True)
class Mark:
	"""The result for one skill of the word."""

	skill: str
	# Also False if the answer is typed right, but the hints revealed it
	right: bool
	hinted: bool
	card: Card
	# Whether the right answer counts as a mistake, because the hints revealed the whole of it
	revealed: bool


@dataclass(frozen=True)
class Outcome:
	"""The result of an answer."""

	question: Question
	answer: str
	match: Match
	article: ArticleMatch | None
	# The parts of an answer about a verb, empty if the answer is not similar to the right one
	verbParts: tuple[PartMatch, ...]
	# What is wrong in a whole sentence, None if the answer is not a sentence
	sentence: SentenceMatch | None
	marks: tuple[Mark, ...]

	@property
	def word(self) -> Word:
		"""The word in question."""
		return self.question.word

	@property
	def isEmpty(self) -> bool:
		"""Whether the user did not know the answer and typed nothing."""
		return not clean(self.answer)

	@property
	def right(self) -> bool:
		"""Whether everything judged by the exercise is right and not revealed by the hints."""
		return all(mark.right for mark in self.marks)

	@property
	def typedRight(self) -> bool:
		"""Whether everything judged by the exercise is typed right, even if the hints revealed it."""
		return all(mark.right or mark.revealed for mark in self.marks)

	@property
	def revealed(self) -> tuple[str, ...]:
		"""The skills in which the right answer counts as a mistake because of the hints."""
		return tuple(mark.skill for mark in self.marks if mark.revealed)


@dataclass(frozen=True)
class _State:
	"""What an answer changes, to be able to judge it again."""

	cards: dict[CardKey, Card | None]
	queue: list[Question]
	rightQuestions: set[Question]
	mistakes: Counter[Question]


class Session:
	"""A training session over the chosen questions."""

	def __init__(
		self,
		questions: Sequence[Question],
		progress: Progress,
		getToday: Callable[[], date] = date.today,
		own: OwnAnswers | None = None,
	) -> None:
		"""Start the session with the first question.

		:param questions: the questions to ask, at least one; neighbours about the same word are moved apart,
			the answers that are not in German are the last, so the keyboard layout is changed only once
		:param progress: the progress updated by the answers
		:param getToday: returns the current day
		:param own: the answers saved by the user as right
		"""
		super().__init__()
		self.own = own or OwnAnswers()
		self._progress = progress
		self._getToday = getToday
		self._queue = sorted(
			spreadWords(questions),
			key=lambda question: not question.exercise.isAnswerInGerman,
		)
		self._startQuestion()
		self._rightQuestions: set[Question] = set()
		# The questions with mistakes and the number of the mistakes
		self._mistakes: Counter[Question] = Counter()

	@property
	def word(self) -> Word:
		"""The word in question."""
		return self.question.word

	@property
	def exercise(self) -> Exercise:
		"""The exercise of the current question."""
		return self.question.exercise

	def _startQuestion(self) -> None:
		"""Take the next question from the queue."""
		self.question: Question = self._queue.pop(0)
		self.outcome: Outcome | None = None
		# What is random in the question, the same while it is repeated
		self._puzzle = self.exercise.makePuzzle(self.question)
		# What each hint reveals, the last one is the whole answer
		self._hints = self.exercise.getHints(self.question, self._puzzle)
		self._hintSteps = 0

	@property
	def rightCount(self) -> int:
		"""The number of questions answered without a single mistake."""
		return len(self._rightQuestions - self._mistakes.keys())

	@property
	def mistakeCount(self) -> int:
		"""The number of all mistaken answers."""
		return self._mistakes.total()

	@property
	def hardQuestions(self) -> list[tuple[Question, int]]:
		"""The questions with mistakes and the number of the mistakes, the hardest first."""
		return self._mistakes.most_common()

	@property
	def remaining(self) -> int:
		"""The number of questions left, including the current one until it is answered."""
		return len(self._queue) + (self.outcome is None)

	@property
	def text(self) -> Message:
		"""The text of the current question, it never contains the answer."""
		return self.exercise.getText(self.question, self._puzzle)

	@property
	def sound(self) -> Pronunciation | None:
		"""What is played after the text of the current question."""
		return self.exercise.getSound(self.question, self._puzzle)

	def hint(self) -> tuple[str, bool]:
		"""Reveal the next part of the answer.

		:return: the revealed part and whether it is the whole answer
		"""
		self._hintSteps = min(self._hintSteps + 1, len(self._hints))
		return self._hints[self._hintSteps - 1], self._hintSteps == len(self._hints)

	def check(self, answer: str) -> Outcome:
		"""Check the answer, update the progress and return the question to the queue after a mistake.

		:param answer: the typed answer, empty if the user does not know it
		:return: the result
		"""
		self._previous = self._getState()
		exercise = self.exercise
		# The answers saved by the user are right too
		word = self.own.extend(self.word, exercise.withArticle)
		check = exercise.check(replace(self.question, word=word), answer)
		isWholeRevealed = self._hintSteps == len(self._hints)
		grades = exercise.grade(self.question, check, self._hintSteps, isWholeRevealed)
		marks = tuple(self._mark(grade) for grade in grades)
		self.outcome = outcome = Outcome(
			self.question,
			answer,
			check.match,
			check.article,
			check.verbParts,
			check.sentence,
			marks,
		)
		if outcome.right:
			self._rightQuestions.add(self.question)
		else:
			self._mistakes[self.question] += 1
			# Not among the answers in the other language
			sameLanguage = sum(
				question.exercise.isAnswerInGerman == exercise.isAnswerInGerman for question in self._queue
			)
			self._queue.insert(min(REPEAT_AFTER, sameLanguage), self.question)
		return outcome

	def _getState(self) -> _State:
		keys = [(self.question.setId, self.word.id, skill) for skill in self.question.skills]
		return _State(
			{key: self._progress.cards.get(key) for key in keys},
			list(self._queue),
			set(self._rightQuestions),
			Counter(self._mistakes),
		)

	def changeOwnAnswer(self) -> OwnChange:
		"""Save the checked answer as a right one and judge it again, or take this back if it was saved before.

		:return: what is done; if the answer is saved or forgotten, the outcome is a new one
		"""
		outcome = self.outcome
		if outcome is None:
			return OwnChange.NOT_CHECKED
		change = self.own.change(self.question, outcome.answer, outcome.match.right, outcome.typedRight)
		if change in (OwnChange.ADDED, OwnChange.REMOVED):
			previous = self._previous
			for key, card in previous.cards.items():
				if card is None:
					self._progress.cards.pop(key, None)
				else:
					self._progress.cards[key] = card
			self._queue = previous.queue
			self._rightQuestions = previous.rightQuestions
			self._mistakes = previous.mistakes
			self.check(outcome.answer)
		return change

	def _mark(self, grade: Grade) -> Mark:
		"""Update the progress of a skill. An answer revealed by the hints counts as a mistake."""
		right = grade.right and not grade.isRevealed
		card = self._progress.answer(
			(self.question.setId, self.word.id, grade.skill),
			right,
			grade.isHinted,
			self._getToday(),
		)
		return Mark(grade.skill, right, grade.isHinted, card, revealed=grade.right and grade.isRevealed)

	def next(self) -> bool:
		"""Go to the next question.

		:return: False if there are no more questions
		"""
		if not self._queue:
			return False
		self._startQuestion()
		return True
