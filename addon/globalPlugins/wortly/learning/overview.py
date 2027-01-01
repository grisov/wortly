# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Counts the learned words and the recent answers for the statistics. This module does not depend on NVDA."""

import json
import os
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, NamedTuple, Self, cast

from .daily import isStarted
from .exercises import UK_TO_DE, Question, findExercise
from .repetition import Card, Progress
from .wordsets import WordSet

# A word is learned when its translation into German is in this box or a higher one
LEARNED_BOX = 4
(LEARNED_SKILL,) = UK_TO_DE.skills
WEEK_DAYS = 7
# The mistakes of this period make a word hard, the older ones may be overcome
HARD_WORDS_DAYS = 30
HARD_WORDS_LIMIT = 20
# The history is read from the end in blocks, never more than the largest size: it must not block NVDA
BLOCK_SIZE = 1 << 18
MAX_HISTORY_SIZE = 1 << 21


class Record(NamedTuple):
	"""A line of the history: the result for one skill."""

	time: str
	setId: str
	wordId: str
	exercise: str
	skill: str
	right: bool
	# Whether the user has changed what is right, so this record replaces the previous one of the same answer
	corrected: bool = False

	@property
	def day(self) -> str:
		"""The day in the time zone of the answer, e.g. "2026-12-24"."""
		return self.time[:10]


def parseRecord(line: bytes | str) -> Record | None:
	"""Read a line of the history.

	:param line: the line
	:return: the record, None if the line is damaged
	"""
	try:
		data = cast(dict[str, Any], json.loads(line))
		texts = [data[name] for name in ("time", "set", "word", "exercise", "skill")]
		right = data["right"]
		if not all(isinstance(text, str) for text in texts) or type(right) is not bool:
			return None
		date.fromisoformat(texts[0][:10])
	except (ValueError, KeyError, TypeError, RecursionError):
		return None
	return Record(*texts, right, data.get("corrected") is True)


def readHistory(file: Path, since: date) -> Iterator[Record]:
	"""Read the recent part of the history.

	:param file: the file with the history of answers, it may be missing, long or damaged
	:param since: the first day that is needed
	:return: the records from the newest one; damaged lines are skipped
	:raises OSError: if the file can't be read, except when it does not exist
	"""
	firstDay = since.isoformat()
	try:
		stream = file.open("rb")
	except FileNotFoundError:
		return
	with stream:
		position = stream.seek(0, os.SEEK_END)
		end = max(0, position - MAX_HISTORY_SIZE)
		# The beginning of a line whose end is already read
		rest = b""
		while position > end:
			size = min(BLOCK_SIZE, position - end)
			position -= size
			stream.seek(position)
			lines = (stream.read(size) + rest).split(b"\n")
			rest = lines.pop(0) if position else b""
			records = [record for line in reversed(lines) if line.strip() and (record := parseRecord(line))]
			recent = [record for record in records if record.day >= firstDay]
			yield from recent
			if records and not recent:
				return


@dataclass(frozen=True)
class Answers:
	"""The number of answers in a period."""

	total: int = 0
	right: int = 0

	@property
	def percentage(self) -> int:
		"""The share of right answers, there must be at least one answer."""
		return round(100 * self.right / self.total)


@dataclass(frozen=True)
class WordCount:
	"""How many words are learned. The started ones are not new any more for today's training."""

	total: int
	started: int
	learned: int


@dataclass(frozen=True)
class Overview:
	"""The statistics of learning."""

	# The same German word in several sets is counted once
	words: WordCount
	sets: tuple[tuple[WordSet, WordCount], ...]
	today: Answers
	week: Answers
	# The words with the largest number of mistakes: the question that was the hardest one and all mistakes in the word
	hardest: tuple[tuple[Question, int], ...]

	@classmethod
	def create(
		cls,
		progress: Progress,
		wordSets: Sequence[WordSet],
		history: Iterable[Record],
		today: date,
	) -> Self:
		"""Count everything.

		:param progress: the progress of all words
		:param wordSets: all word sets
		:param history: the records of the last HARD_WORDS_DAYS days, those of one answer next to each other
		:param today: the current day
		:return: the statistics
		"""
		cards: dict[tuple[str, str], dict[str, Card]] = {}
		for (setId, wordId, skill), card in progress.cards.items():
			cards.setdefault((setId, wordId), {})[skill] = card
		# The cards of the translation into German of each started word, None if it was not asked yet
		started: dict[str, list[Card | None]] = {}
		sets: list[tuple[WordSet, WordCount]] = []
		for wordSet in wordSets:
			own = [
				(word.full, found.get(LEARNED_SKILL))
				for word in wordSet.words
				if isStarted(found := cards.get((wordSet.id, word.id), {}))
			]
			for text, card in own:
				started.setdefault(text, []).append(card)
			learned = sum(_isLearned([card]) for _text, card in own)
			sets.append((wordSet, WordCount(len(wordSet.words), len(own), learned)))
		words = WordCount(
			len({word.full for wordSet in wordSets for word in wordSet.words}),
			len(started),
			sum(map(_isLearned, started.values())),
		)
		answers = list(_joinAnswers(history))
		week = (today - timedelta(days=WEEK_DAYS - 1)).isoformat()
		return cls(
			words,
			tuple(sets),
			_countAnswers(answers, today.isoformat(), today.isoformat()),
			_countAnswers(answers, week, today.isoformat()),
			_findHardest(answers, wordSets),
		)


def _isLearned(found: Iterable[Card | None]) -> bool:
	"""Whether a word is learned by the latest card of its translation into German."""
	latest = max((card for card in found if card), key=lambda card: card.last, default=None)
	return latest is not None and latest.box >= LEARNED_BOX


def _joinAnswers(history: Iterable[Record]) -> Iterator[list[Record]]:
	"""Join the records of one answer: a noun with its article has two of them.
	The history begins with the newest record, so a corrected answer comes before the one that it replaces.
	"""
	answer: list[Record] = []
	isReplaced = False
	for record in history:
		if answer and (
			record[:4] != answer[0][:4]
			or record.corrected != answer[0].corrected
			or record.skill in [previous.skill for previous in answer]
		):
			if not isReplaced:
				yield answer
			isReplaced = answer[0].corrected
			answer = []
		answer.append(record)
	if answer and not isReplaced:
		yield answer


def _isRight(answer: list[Record]) -> bool:
	return all(record.right for record in answer)


def _countAnswers(answers: Iterable[list[Record]], first: str, last: str) -> Answers:
	results = [_isRight(answer) for answer in answers if first <= answer[0].day <= last]
	return Answers(len(results), sum(results))


def _findHardest(
	answers: Iterable[list[Record]],
	wordSets: Iterable[WordSet],
) -> tuple[tuple[Question, int], ...]:
	"""Find the words with the largest number of mistakes. The same word in several sets is one word."""
	words = {(wordSet.id, word.id): word for wordSet in wordSets for word in wordSet.words}
	mistakes: dict[str, Counter[Question]] = {}
	for answer in answers:
		word = words.get((answer[0].setId, answer[0].wordId))
		if word is None or _isRight(answer):
			continue
		exercise = findExercise(answer[0].exercise)
		# None for an exercise of another version of the add-on
		questions = exercise.ask(answer[0].setId, [word]) if exercise else []
		question = next((item for item in questions if answer[0].skill in item.skills), None)
		if question:
			mistakes.setdefault(word.full, Counter())[question] += 1
	hardest = [(counter.most_common(1)[0][0], counter.total()) for counter in mistakes.values()]
	hardest.sort(key=lambda item: item[1], reverse=True)
	return tuple(hardest[:HARD_WORDS_LIMIT])
