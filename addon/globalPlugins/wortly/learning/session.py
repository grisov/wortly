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
from .exercises import Check, Exercise, Grade, Question
from .letters import Message
from .ownanswers import OwnAnswers, OwnChange
from .pronunciation import Pronunciation
from .repetition import Card, CardKey, Progress, spreadWords
from .wordsets import Word

# A question with mistakes comes back after these numbers of other ones: it is to be recalled as many times
# as there were mistakes, but not more often than this, and each time after a longer pause
REPEAT_AFTER = (3, 6, 10)
# After this number of mistakes in a session a question is put off until tomorrow: more attempts would not help today
POSTPONE_AFTER = 6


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
	recalls: dict[Question, int]


class Session:
	"""A training session over the chosen questions."""

	def __init__(
		self,
		questions: Sequence[Question],
		progress: Progress,
		getToday: Callable[[], date] = date.today,
		own: OwnAnswers | None = None,
		withCorrection: bool = False,
	) -> None:
		"""Start the session with the first question.

		:param questions: the questions to ask, at least one; neighbours about the same word are moved apart,
			the answers that are not in German are the last, so the keyboard layout is changed only once
		:param progress: the progress updated by the answers
		:param getToday: returns the current day
		:param own: the answers saved by the user as right
		:param withCorrection: whether the right answer is to be typed after a mistake
		"""
		super().__init__()
		self.own = own or OwnAnswers()
		self._progress = progress
		self._getToday = getToday
		self._withCorrection = withCorrection
		self._queue = sorted(
			spreadWords(questions),
			key=lambda question: not question.exercise.isAnswerInGerman,
		)
		self._startQuestion()
		self._rightQuestions: set[Question] = set()
		# The questions with mistakes and the number of the mistakes, also of those made in the corrections
		self._mistakes: Counter[Question] = Counter()
		# How many times the questions with mistakes are still to be recalled
		self._recalls: dict[Question, int] = {}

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
		self._isCorrected = False
		# Whether the question is to be recalled once more, because the right answer needed a hint
		self.isRecallHinted = False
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
		"""The number of all mistaken answers, also of those in the corrections."""
		return self._mistakes.total()

	@property
	def hardQuestions(self) -> list[tuple[Question, int]]:
		"""The questions with mistakes and the number of the mistakes, the hardest first."""
		return self._mistakes.most_common()

	@property
	def remaining(self) -> int:
		"""The number of questions left, including the current one until it is answered.
		A question to be recalled several times is counted as many times."""
		left = self._queue if self.outcome else [self.question, *self._queue]
		return sum(self._recalls.get(question, 1) for question in left)

	@property
	def isCorrecting(self) -> bool:
		"""Whether the right answer is to be typed now, because the answer was wrong."""
		return (
			self._withCorrection
			and self.outcome is not None
			and not self.outcome.typedRight
			and not self._isCorrected
		)

	@property
	def isPostponed(self) -> bool:
		"""Whether the current question is put off until tomorrow, because there were too many mistakes."""
		return self._mistakes[self.question] >= POSTPONE_AFTER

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
		self._isCorrected = False
		exercise = self.exercise
		check = self._examine(answer)
		isWholeRevealed = self._hintSteps == len(self._hints)
		grades = exercise.grade(self.question, check, self._hintSteps, isWholeRevealed)
		marks = tuple(self._mark(grade) for grade in grades)
		self.outcome = outcome = self._createOutcome(answer, check, marks)
		self.isRecallHinted = (
			outcome.right and self.question in self._recalls and any(mark.hinted for mark in marks)
		)
		if outcome.right:
			self._rightQuestions.add(self.question)
			left = self._recalls.pop(self.question, 1) - (not self.isRecallHinted)
			if left:
				self._recalls[self.question] = left
				self._repeat()
		else:
			self._countMistake()
			if not self.isPostponed:
				self._repeat()
		return outcome

	def correct(self, answer: str) -> Outcome:
		"""Check the right answer typed after a mistake. It is only copied, not remembered, so it does not count
		as a right one, but a wrong one is one more mistake. An empty one changes nothing.

		:param answer: the typed answer
		:return: the result, the outcome of the question itself stays the same
		"""
		check = self._examine(answer)
		# The hints do not matter any more: the whole answer is already told
		grades = self.exercise.grade(self.question, check, 0, False)
		if clean(answer):
			self._isCorrected = all(grade.right for grade in grades)
			for grade in grades:
				if not grade.right:
					self._progress.countMistake(self._getKey(grade.skill))
			if not self._isCorrected:
				self._countMistake()
		today = self._getToday()
		marks = tuple(
			Mark(
				grade.skill,
				grade.right,
				hinted=False,
				# There is no card if the first answer was too different to judge this skill
				card=self._progress.cards.get(self._getKey(grade.skill), Card(0, today, today)),
				revealed=False,
			)
			for grade in grades
		)
		return self._createOutcome(answer, check, marks)

	def _examine(self, answer: str) -> Check:
		"""Find what is right in an answer, the answers saved by the user are right too."""
		word = self.own.extend(self.word, self.exercise.withArticle)
		return self.exercise.check(replace(self.question, word=word), answer)

	def _createOutcome(self, answer: str, check: Check, marks: tuple[Mark, ...]) -> Outcome:
		return Outcome(
			self.question,
			answer,
			check.match,
			check.article,
			check.verbParts,
			check.sentence,
			marks,
		)

	def _countMistake(self) -> None:
		"""Count a mistake in the current question: it is to be recalled more often or put off."""
		question = self.question
		self._mistakes[question] += 1
		if not self.isPostponed:
			self._recalls[question] = min(self._mistakes[question], len(REPEAT_AFTER))
			return
		self._recalls.pop(question, None)
		# After a mistake in the correction the question already waits for its repetition
		self._queue = [item for item in self._queue if item != question]
		for skill in question.skills:
			self._progress.postpone(self._getKey(skill), self._getToday())

	def _repeat(self) -> None:
		"""Return the current question to the queue, the pause grows with every recall without a hint."""
		recalled = min(self._mistakes[self.question], len(REPEAT_AFTER)) - self._recalls[self.question]
		# Not among the answers in the other language
		sameLanguage = sum(
			question.exercise.isAnswerInGerman == self.exercise.isAnswerInGerman for question in self._queue
		)
		self._queue.insert(min(REPEAT_AFTER[recalled], sameLanguage), self.question)

	def _getKey(self, skill: str) -> CardKey:
		return self.question.setId, self.word.id, skill

	def _getState(self) -> _State:
		keys = [self._getKey(skill) for skill in self.question.skills]
		return _State(
			{key: self._progress.cards.get(key) for key in keys},
			list(self._queue),
			set(self._rightQuestions),
			Counter(self._mistakes),
			dict(self._recalls),
		)

	def changeOwnAnswer(self) -> OwnChange:
		"""Save the checked answer as a right one and judge it again, or take this back if it was saved before.
		The mistakes made in its correction are forgotten together with it.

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
			self._recalls = previous.recalls
			self.check(outcome.answer)
		return change

	def _mark(self, grade: Grade) -> Mark:
		"""Update the progress of a skill. An answer revealed by the hints counts as a mistake."""
		right = grade.right and not grade.isRevealed
		card = self._progress.answer(
			self._getKey(grade.skill),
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
