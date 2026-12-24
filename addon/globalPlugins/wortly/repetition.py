# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Spaced repetition with Leitner boxes. This module does not depend on NVDA."""

import random
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from typing import Any, cast

from .wordsets import Word

# Days until the next repetition for each box
INTERVALS = (0, 1, 3, 7, 14, 30)
# The largest number of words in a session of extra practice, when nothing is due
EXTRA_LIMIT = 20


class Skill(StrEnum):
	"""What is learned about a word; the progress is separate for each skill. The values are saved."""

	DE_TO_UK = "de2uk"
	MISSING_LETTERS = "missingLetters"
	UK_TO_DE = "uk2de"
	# Any word typed as it is heard
	WORD_BY_EAR = "wordByEar"
	# The article of a noun and the noun typed together with it
	ARTICLE = "article"
	DICTATION = "dictation"
	PLURAL = "plural"


@dataclass(frozen=True)
class Card:
	"""The progress of one skill of one word."""

	box: int
	due: date
	# The day of the last answer
	last: date


type CardKey = tuple[str, str, Skill]


class Progress:
	"""The progress of all words. A card without an answer yet is not stored."""

	def __init__(self) -> None:
		"""Create an empty progress."""
		super().__init__()
		self.cards: dict[CardKey, Card] = {}

	def answer(self, key: CardKey, right: bool, hinted: bool, today: date) -> Card:
		"""Move the card after an answer.

		A mistake returns the card to the first box. A right answer moves the card one box up, but only
		if the card is due: so neither extra practice nor answers after a mistake of the same day raise it.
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
			box, due = 0, today
		elif due <= today:
			if not hinted:
				box = min(box + 1, len(INTERVALS) - 1)
			due = today + timedelta(days=INTERVALS[box])
		self.cards[key] = card = Card(box, due, today)
		return card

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


def _getDueDate(
	progress: Progress,
	setId: str,
	word: Word,
	skills: Sequence[Skill],
	today: date,
) -> date | None:
	"""Get the day when a word is to be repeated, None for a new word."""
	cards = [progress.cards.get((setId, word.id, skill)) for skill in skills]
	if not any(cards):
		return None
	# A skill that was never judged is due together with the others
	return min(card.due if card else today for card in cards)


def countDueWords(
	progress: Progress,
	setId: str,
	words: Iterable[Word],
	skills: Sequence[Skill],
	today: date,
) -> int:
	"""Count the words to be repeated today, without the new ones.

	:param progress: the progress of all words
	:param setId: the word set
	:param words: the words suitable for the exercise
	:param skills: the skills trained by the exercise
	:param today: the current day
	:return: the number of words
	"""
	dates = (_getDueDate(progress, setId, word, skills, today) for word in words)
	return sum(due is not None and due <= today for due in dates)


def selectWords(
	progress: Progress,
	setId: str,
	words: Sequence[Word],
	skills: Sequence[Skill],
	today: date,
	newLimit: int,
	shuffle: Callable[[list[Word]], None] = random.shuffle,
) -> list[Word]:
	"""Choose the words of a session: the due ones, the longest overdue first, then the new ones.

	:param progress: the progress of all words
	:param setId: the word set
	:param words: the words suitable for the exercise
	:param skills: the skills trained by the exercise
	:param today: the current day
	:param newLimit: the largest number of new words
	:param shuffle: mixes the words, so those due on the same day are not asked in the same order
	:return: the words to ask, empty if nothing is due
	"""
	due: list[Word] = []
	new: list[Word] = []
	dates: dict[str, date] = {}
	for word in words:
		dueDate = _getDueDate(progress, setId, word, skills, today)
		if dueDate is None:
			new.append(word)
		elif dueDate <= today:
			dates[word.id] = dueDate
			due.append(word)
	shuffle(due)
	due.sort(key=lambda word: dates[word.id])
	return due + new[:newLimit]


def selectExtraWords(
	progress: Progress,
	setId: str,
	words: Sequence[Word],
	skills: Sequence[Skill],
	shuffle: Callable[[list[Word]], None] = random.shuffle,
) -> list[Word]:
	"""Choose the words of an extra practice, when nothing is due: those due the soonest.

	:param progress: the progress of all words
	:param setId: the word set
	:param words: the words suitable for the exercise
	:param skills: the skills trained by the exercise
	:param shuffle: mixes the words due on the same day
	:return: the words to ask
	"""

	def due(word: Word) -> date:
		cards = [progress.cards.get((setId, word.id, skill)) for skill in skills]
		return min((card.due for card in cards if card), default=date.min)

	result = list(words)
	shuffle(result)
	result.sort(key=due)
	return result[:EXTRA_LIMIT]
