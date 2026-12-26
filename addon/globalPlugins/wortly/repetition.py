# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Spaced repetition with Leitner boxes. This module does not depend on NVDA."""

import random
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from typing import Any, Protocol, cast

from .conjugation import Tense
from .wordsets import PERSON_COUNT, Word

# Days until the next repetition for each box after a right answer. A mistake is due on the same day.
# In the first box a right answer stays only if a hint was used, and it was enough for today.
# The long ones keep the repetition of well-known words from taking the whole training away from the new words.
INTERVALS = (1, 1, 3, 7, 14, 30, 60, 120, 240)
# A mistake in a well-known word may be only a slip, so from this box a card goes down by several boxes
# instead of returning to the first one
WELL_KNOWN_BOX = 5
SLIP_BOXES = 3
# The largest number of questions in a session of extra practice, when nothing is due
EXTRA_LIMIT = 20


class Skill(StrEnum):
	"""What is learned about a word; the progress is separate for each skill. The values are saved."""

	# The variables of the loops below are not members
	_ignore_ = "tense person"
	DE_TO_UK = "de2uk"
	MISSING_LETTERS = "missingLetters"
	UK_TO_DE = "uk2de"
	# Any word typed as it is heard
	WORD_BY_EAR = "wordByEar"
	# The article of a noun and the noun typed together with it
	ARTICLE = "article"
	DICTATION = "dictation"
	PLURAL = "plural"
	VERB_FORMS = "verbForms"
	# Each person of each tense, e.g. PRETERITE_2 = "preterite2" for "du gingst"
	for tense in Tense:
		for person in range(1, PERSON_COUNT + 1):
			vars()[f"{tense.name}_{person}"] = f"{tense.value}{person}"


@dataclass(frozen=True)
class Card:
	"""The progress of one skill of one word."""

	box: int
	due: date
	# The day of the last answer
	last: date

	@property
	def isMistaken(self) -> bool:
		"""Whether the last answer was a mistake, not corrected yet: after a right one the card is due later.
		It is also true for a card without an answer."""
		return self.due <= self.last


type CardKey = tuple[str, str, Skill]


class Progress:
	"""The progress of all words. A card without an answer yet is not stored."""

	def __init__(self) -> None:
		"""Create an empty progress."""
		super().__init__()
		self.cards: dict[CardKey, Card] = {}

	def answer(self, key: CardKey, right: bool, hinted: bool, today: date) -> Card:
		"""Move the card after an answer.

		A mistake returns the card to the first box. A well-known card goes down only by several boxes,
		but the second mistake in succession returns it to the first box too.
		A right answer after a mistake makes the card due tomorrow, however high it is.
		Other right answers move the card one box up, but only if it is due: so extra practice does not raise it.
		A due card answered with a hint stays in its box.

		:param key: the set, the word and the skill
		:param right: whether the answer is right
		:param hinted: whether a hint was used
		:param today: the current day
		:return: the new state of the card
		"""
		card = self.cards.get(key, Card(0, today, today))
		box, due = card.box, card.due
		if not right:
			isSlip = box >= WELL_KNOWN_BOX and not card.isMistaken
			box, due = box - SLIP_BOXES if isSlip else 0, today
		elif card.isMistaken:
			if not hinted:
				box = max(box, 1)
			due = today + timedelta(days=1)
		elif due <= today:
			if not hinted:
				box = min(box + 1, len(INTERVALS) - 1)
			due = today + timedelta(days=INTERVALS[box])
		self.cards[key] = card = Card(box, due, today)
		return card

	def merge(self, other: "Progress") -> None:
		"""Take over the cards of another progress, they replace the own ones.

		:param other: a newer progress, maybe without some cards
		"""
		self.cards.update(other.cards)

	def toData(self) -> dict[str, dict[str, dict[str, dict[str, Any]]]]:
		"""Convert the progress for saving: sets, words, skills.

		:return: the data for JSON
		"""
		data: dict[str, dict[str, dict[str, dict[str, Any]]]] = {}
		for (setId, wordId, skill), card in self.cards.items():
			data.setdefault(setId, {}).setdefault(wordId, {})[skill.value] = {
				"box": card.box,
				"due": card.due.isoformat(),
				"last": card.last.isoformat(),
			}
		return data

	@classmethod
	def fromData(cls, data: object) -> tuple["Progress", bool]:
		"""Read the saved progress, damaged cards are skipped.

		:param data: the data of JSON
		:return: the progress and whether all data were valid
		"""
		progress = cls()
		valid = True

		def items(value: object) -> Iterable[tuple[str, object]]:
			nonlocal valid
			if isinstance(value, dict):
				return cast(dict[str, object], value).items()
			valid = False
			return ()

		for setId, words in items(data):
			for wordId, skills in items(words):
				for skill, saved in items(skills):
					try:
						card = cast(dict[str, Any], saved)
						box = card["box"]
						if type(box) is not int or not 0 <= box < len(INTERVALS):
							raise ValueError(f"wrong box {box!r}")
						progress.cards[setId, wordId, Skill(skill)] = Card(
							box,
							date.fromisoformat(card["due"]),
							date.fromisoformat(card["last"]),
						)
					except (KeyError, TypeError, ValueError):
						valid = False
		return progress, valid


class Trainable(Protocol):
	"""A question as it is seen by the selection."""

	@property
	def setId(self) -> str:
		"""The word set."""
		...

	@property
	def word(self) -> Word:
		"""The word in question."""
		...

	@property
	def skills(self) -> tuple[Skill, ...]:
		"""The skills trained by the question."""
		...


def _getCards(progress: Progress, question: Trainable) -> list[Card | None]:
	return [progress.cards.get((question.setId, question.word.id, skill)) for skill in question.skills]


def _getDueDate(progress: Progress, question: Trainable, today: date) -> date | None:
	"""Get the day when a question is to be repeated, None for a new one."""
	cards = _getCards(progress, question)
	if not any(cards):
		return None
	# A skill that was never judged is due together with the others
	return min(card.due if card else today for card in cards)


def countDueQuestions(progress: Progress, questions: Iterable[Trainable], today: date) -> int:
	"""Count the questions to be repeated today, without the new ones.

	:param progress: the progress of all words
	:param questions: the questions of an exercise
	:param today: the current day
	:return: the number of questions
	"""
	dates = (_getDueDate(progress, question, today) for question in questions)
	return sum(due is not None and due <= today for due in dates)


def selectQuestions[T: Trainable](
	progress: Progress,
	questions: Sequence[T],
	today: date,
	newLimit: int,
	shuffle: Callable[[list[Any]], None] = random.shuffle,
) -> list[T]:
	"""Choose the questions of a session: the due ones, the longest overdue first, then the new ones.

	If there are several questions about each word, e.g. the persons of a verb, the new ones are about different
	words as far as possible: after "ich ging" the answer "er ging" would be only copied, not remembered.

	:param progress: the progress of all words
	:param questions: the questions of an exercise in the order of the words
	:param today: the current day
	:param newLimit: the largest number of new questions
	:param shuffle: mixes the questions, so those due on the same day are not asked in the same order
	:return: the questions to ask, empty if nothing is due
	"""
	due: list[tuple[date, T]] = []
	new: list[T] = []
	# The number of questions already asked about each word
	asked: Counter[str] = Counter()
	for question in questions:
		dueDate = _getDueDate(progress, question, today)
		if dueDate is None:
			new.append(question)
			continue
		asked[question.word.id] += 1
		if dueDate <= today:
			due.append((dueDate, question))
	shuffle(due)
	due.sort(key=lambda item: item[0])
	shuffle(new)
	wordOrder = {question.word.id: number for number, question in reversed(list(enumerate(questions)))}
	ranked: list[tuple[int, int, T]] = []
	for question in new:
		wordId = question.word.id
		ranked.append((asked[wordId], wordOrder[wordId], question))
		asked[wordId] += 1
	ranked.sort(key=lambda item: item[:2])
	return [question for _due, question in due] + [question for *_rank, question in ranked[:newLimit]]


def selectExtraQuestions[T: Trainable](
	progress: Progress,
	questions: Sequence[T],
	shuffle: Callable[[list[Any]], None] = random.shuffle,
) -> list[T]:
	"""Choose the questions of an extra practice, when nothing is due: those due the soonest.

	:param progress: the progress of all words
	:param questions: the questions of an exercise
	:param shuffle: mixes the questions due on the same day
	:return: the questions to ask
	"""

	def due(question: T) -> date:
		return min((card.due for card in _getCards(progress, question) if card), default=date.min)

	result = list(questions)
	shuffle(result)
	result.sort(key=due)
	return result[:EXTRA_LIMIT]


def spreadWords[T: Trainable](questions: Iterable[T]) -> list[T]:
	"""Change the order so that neighbours are about different words where possible.
	Otherwise the persons of one verb would be only copied from each other.

	:param questions: the chosen questions, the first ones are the most important
	:return: the same questions, the order changes only as much as needed
	"""

	def identify(question: T) -> tuple[str, str]:
		return question.setId, question.word.id

	rest = list(questions)
	counts = Counter(map(identify, rest))
	result: list[T] = []

	def canFollow(word: tuple[str, str]) -> bool:
		"""Whether the others can be spread too if this word is the next."""
		left = len(rest) - 1
		return all(
			count - 1 <= left // 2 if other == word else count <= (left + 1) // 2
			for other, count in counts.items()
		)

	while rest:
		last = identify(result[-1]) if result else None
		others = [question for question in rest if identify(question) != last] or rest
		following = next((question for question in others if canFollow(identify(question))), None)
		if following is None:
			# Some neighbours will be about the most frequent word anyway
			following = max(others, key=lambda question: counts[identify(question)])
		rest.remove(following)
		counts[identify(following)] -= 1
		result.append(following)
	return result
