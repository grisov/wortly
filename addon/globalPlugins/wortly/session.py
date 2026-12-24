# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The flow of a training session: questions, checking, repeated words. This module does not depend on NVDA."""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from enum import Enum

from .answers import ArticleMatch, Match, checkGerman, checkUkrainian, clean
from .repetition import Card, Progress, Skill
from .wordsets import Word

# A word with a mistake comes back after this number of other words
REPEAT_AFTER = 3


class Exercise(Enum):
	"""The exercises; the values are written to the history of answers."""

	UK_TO_DE = "uk2de"
	DE_TO_UK = "de2uk"
	ARTICLE_BY_EAR = "articleByEar"
	ARTICLE_TRANSLATION = "articleTranslation"

	@property
	def withArticle(self) -> bool:
		"""Whether the article is a part of the answer."""
		return self in (Exercise.ARTICLE_BY_EAR, Exercise.ARTICLE_TRANSLATION)

	@property
	def byEar(self) -> bool:
		"""Whether the question is a German word that is played."""
		return self in (Exercise.DE_TO_UK, Exercise.ARTICLE_BY_EAR)

	@property
	def skills(self) -> tuple[Skill, ...]:
		"""The skills trained by the exercise."""
		if self.withArticle:
			return Skill.ARTICLE, Skill.DICTATION
		return (Skill.UK_TO_DE,) if self is Exercise.UK_TO_DE else (Skill.DE_TO_UK,)

	def getWords(self, words: Iterable[Word]) -> list[Word]:
		"""Choose the words suitable for the exercise.

		:param words: the words of a set
		:return: all words, or only those with an article to learn: every noun used only in the plural has "die"
		"""
		return [word for word in words if not self.withArticle or (word.article and not word.pluralOnly)]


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

	word: Word
	answer: str
	match: Match
	article: ArticleMatch | None
	marks: tuple[Mark, ...]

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


class Session:
	"""A training session over the chosen words."""

	def __init__(
		self,
		setId: str,
		exercise: Exercise,
		words: Sequence[Word],
		progress: Progress,
		getToday: Callable[[], date] = date.today,
	) -> None:
		"""Start the session with the first word.

		:param setId: the word set
		:param exercise: the exercise
		:param words: the words to ask, at least one
		:param progress: the progress updated by the answers
		:param getToday: returns the current day
		"""
		super().__init__()
		self.setId = setId
		self.exercise = exercise
		self._progress = progress
		self._getToday = getToday
		self._queue = list(words)
		self.word: Word = self._queue.pop(0)
		self.outcome: Outcome | None = None
		self._hintSteps = 0
		self._rightIds: set[str] = set()
		# The words with mistakes and the number of the mistakes, by the ids of the words
		self._mistakes: dict[str, tuple[Word, int]] = {}

	@property
	def rightCount(self) -> int:
		"""The number of words answered without a single mistake."""
		return len(self._rightIds - self._mistakes.keys())

	@property
	def mistakeCount(self) -> int:
		"""The number of all mistaken answers."""
		return sum(count for _word, count in self._mistakes.values())

	@property
	def hardWords(self) -> list[tuple[Word, int]]:
		"""The words with mistakes and the number of the mistakes, the hardest first."""
		return sorted(self._mistakes.values(), key=lambda item: -item[1])

	@property
	def remaining(self) -> int:
		"""The number of words left, including the current one until it is answered."""
		return len(self._queue) + (self.outcome is None)

	@property
	def _totalHintSteps(self) -> int:
		"""The number of hints that reveal the whole answer: the letters of the word and the article."""
		answer = self.word.uk[0] if self.exercise is Exercise.DE_TO_UK else self.word.de
		return len(answer) + self.exercise.withArticle

	def hint(self) -> tuple[str, bool]:
		"""Reveal the next part of the answer: first the whole article if it is asked, then letter by letter.

		:return: the revealed part and whether it is the whole answer
		"""
		if self.exercise is Exercise.DE_TO_UK:
			article, answer = "", self.word.uk[0]
		else:
			article, answer = "", self.word.de
			if self.exercise.withArticle:
				article = " / ".join(self.word.article)
		total = self._totalHintSteps
		self._hintSteps = min(self._hintSteps + 1, total)
		letters = answer[: self._hintSteps - bool(article)]
		if letters.endswith(" "):
			# A space alone looks like the previous hint, so the next letter is revealed too
			self._hintSteps += 1
			letters = answer[: len(letters) + 1]
		return f"{article} {letters}".strip(), self._hintSteps == total

	def check(self, answer: str) -> Outcome:
		"""Check the answer, update the progress and return the word to the queue after a mistake.

		:param answer: the typed answer, empty if the user does not know it
		:return: the result
		"""
		word, exercise = self.word, self.exercise
		article: ArticleMatch | None = None
		isWholeRevealed = self._hintSteps == self._totalHintSteps
		if exercise is Exercise.DE_TO_UK:
			match = checkUkrainian(answer, word)
		else:
			# A synonym can't be the right answer for a word the user has just heard
			match, article = checkGerman(answer, word, synonyms=not exercise.byEar)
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
			marks = [self._mark(exercise.skills[0], match.right, self._hintSteps > 0, isWholeRevealed)]
		self.outcome = outcome = Outcome(word, answer, match, article, tuple(marks))
		if outcome.right:
			self._rightIds.add(word.id)
		else:
			_word, count = self._mistakes.get(word.id, (word, 0))
			self._mistakes[word.id] = word, count + 1
			self._queue.insert(REPEAT_AFTER, word)
		return outcome

	def _mark(self, skill: Skill, typedRight: bool, isHinted: bool, isRevealed: bool) -> Mark:
		"""Update the progress of a skill. An answer revealed by the hints counts as a mistake."""
		right = typedRight and not isRevealed
		card = self._progress.answer((self.setId, self.word.id, skill), right, isHinted, self._getToday())
		return Mark(skill, right, isHinted, card, revealed=typedRight and isRevealed)

	def next(self) -> bool:
		"""Go to the next word.

		:return: False if there are no more words
		"""
		if not self._queue:
			return False
		self.word = self._queue.pop(0)
		self.outcome = None
		self._hintSteps = 0
		return True
