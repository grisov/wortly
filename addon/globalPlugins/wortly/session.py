# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The flow of a training session: questions, checking, repeated words. This module does not depend on NVDA."""

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date

from .answers import (
	ArticleMatch,
	Match,
	PartMatch,
	checkConjugation,
	checkGerman,
	checkPlural,
	checkUkrainian,
	checkVerbForms,
	clean,
)
from .exercises import GAP, Exercise, Question, chooseGaps
from .ownanswers import OwnAnswers, OwnChange
from .repetition import Card, CardKey, Progress, Skill, spreadWords
from .wordsets import Word

# A question with a mistake comes back after this number of other ones
REPEAT_AFTER = 3


@dataclass(frozen=True)
class Mark:
	"""The result for one skill of the word."""

	skill: Skill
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
	def revealed(self) -> tuple[Skill, ...]:
		"""The skills in which the right answer counts as a mistake because of the hints."""
		return tuple(mark.skill for mark in self.marks if mark.revealed)


@dataclass(frozen=True)
class _State:
	"""What an answer changes, to be able to judge it again."""

	cards: dict[CardKey, Card | None]
	queue: list[Question]
	rightQuestions: set[Question]
	mistakes: Counter[Question]


def _isInUkrainian(question: Question) -> bool:
	"""Whether the answer is typed in Ukrainian."""
	return question.exercise is Exercise.DE_TO_UK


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
			the answers in Ukrainian are the last, so the keyboard layout is changed only once
		:param progress: the progress updated by the answers
		:param getToday: returns the current day
		:param own: the answers saved by the user as right
		"""
		super().__init__()
		self.own = own or OwnAnswers()
		self._progress = progress
		self._getToday = getToday
		self._queue = sorted(spreadWords(questions), key=_isInUkrainian)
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
		# The positions of the letters not shown in the question, the same while it is repeated
		self._gaps = chooseGaps(self.word.de) if self.exercise is Exercise.MISSING_LETTERS else ()
		self._hints = self._getHints()
		self._hintSteps = 0

	def _getHints(self) -> list[str]:
		"""Get what each hint reveals, the last one is the whole answer."""
		if self._gaps:
			return [self._fillGaps(count) for count in range(1, len(self._gaps) + 1)]
		answer = self.question.answer
		if self.exercise is Exercise.VERB_FORMS:
			# The whole forms one by one: otherwise the last of them would need too many hints
			forms = answer.split(", ")
			return [", ".join(forms[:count]) for count in range(1, len(forms) + 1)]
		# A space alone would look like the previous hint
		hints = [answer[:count] for count in range(1, len(answer) + 1) if answer[count - 1] != " "]
		if self.exercise.withArticle:
			article = " / ".join(self.word.article)
			return [article, *(f"{article} {hint}" for hint in hints)]
		return hints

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
	def wordWithGaps(self) -> str:
		"""The German word with gaps instead of some letters, for the exercise with missing letters."""
		return self._fillGaps(0)

	def _fillGaps(self, count: int) -> str:
		"""Get the word in which only the first gaps are filled."""
		gaps = self._gaps[count:]
		return "".join(GAP if index in gaps else char for index, char in enumerate(self.word.de))

	def hint(self) -> tuple[str, bool]:
		"""Reveal the next part of the answer: first the whole article if it is asked, then letter by letter.
		In a word with gaps the next gap is filled, of the three forms of a verb the next one is revealed.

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
		word = self.own.extend(self.word, exercise.withArticle)
		article: ArticleMatch | None = None
		verbParts: tuple[PartMatch, ...] = ()
		isWholeRevealed = self._hintSteps == len(self._hints)
		if exercise is Exercise.DE_TO_UK:
			match = checkUkrainian(answer, word)
		elif exercise is Exercise.PLURAL:
			match, article = checkPlural(answer, word)
		elif exercise is Exercise.VERB_FORMS:
			match, verbParts = checkVerbForms(answer, self.question.verbParts, self.question.answer)
		elif exercise.tense:
			match, verbParts = checkConjugation(
				answer,
				self.question.verbParts,
				self.question.person,
				self.question.answer,
			)
		else:
			match, article = checkGerman(answer, word, synonyms=exercise.withSynonyms)
		if exercise.withArticle:
			marks = [self._mark(Skill.DICTATION, match.right, self._hintSteps > 1, isWholeRevealed)]
			if article is not None:
				# The first hint is the whole article
				isArticleRevealed = self._hintSteps > 0
				marks.insert(
					0,
					self._mark(Skill.ARTICLE, article.right, isArticleRevealed, isArticleRevealed),
				)
		else:
			marks = [self._mark(self.question.skills[0], match.right, self._hintSteps > 0, isWholeRevealed)]
		self.outcome = outcome = Outcome(self.question, answer, match, article, verbParts, tuple(marks))
		if outcome.right:
			self._rightQuestions.add(self.question)
		else:
			self._mistakes[self.question] += 1
			# Not among the answers in the other language
			isInUkrainian = _isInUkrainian(self.question)
			sameLanguage = sum(_isInUkrainian(question) == isInUkrainian for question in self._queue)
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

	def _mark(self, skill: Skill, typedRight: bool, isHinted: bool, isRevealed: bool) -> Mark:
		"""Update the progress of a skill. An answer revealed by the hints counts as a mistake."""
		right = typedRight and not isRevealed
		card = self._progress.answer(
			(self.question.setId, self.word.id, skill),
			right,
			isHinted,
			self._getToday(),
		)
		return Mark(skill, right, isHinted, card, revealed=typedRight and isRevealed)

	def next(self) -> bool:
		"""Go to the next question.

		:return: False if there are no more questions
		"""
		if not self._queue:
			return False
		self._startQuestion()
		return True
