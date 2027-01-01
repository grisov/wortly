# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Chooses the questions of today's training from all word sets. This module does not depend on NVDA."""

import random
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Self

from .exercises import EXERCISES, Exercise, Question
from .repetition import Card, Progress
from .wordsets import Word, WordSet

# The conjugation has 24 cards for each verb: without their own limit such exercises would crowd out the other ones,
# and so would the exercises that are asked once, when an update adds one for all the words learned before
SIDELINE_SHARE = 0.25


def getPath(word: Word) -> tuple[Exercise, ...]:
	"""Get the exercises through which a new word goes, from the easiest.

	:param word: the word
	:return: the exercises, each following one begins after the previous one is answered right
	"""
	return tuple(exercise for exercise in EXERCISES if exercise.isInPath(word))


def isStarted(skills: Iterable[str]) -> bool:
	"""Whether a word is not new any more. The sidelines do not matter, e.g. the forms of a verb
	may be typed before its meaning is learned.

	:param skills: the skills in which the word was asked
	:return: False if the word is still to be learned from the beginning
	"""
	sidelines = {skill for exercise in EXERCISES if exercise.isSideline for skill in exercise.skills}
	return any(skill not in sidelines for skill in skills)


@dataclass(frozen=True)
class _Entry:
	"""A word in one of the sets."""

	setId: str
	word: Word


class _Learned:
	"""What is known about a German word in all sets that contain it: the latest card of each skill."""

	def __init__(
		self,
		entries: Sequence[_Entry],
		cards: Mapping[tuple[str, str], Mapping[str, Card]],
	) -> None:
		"""Join the progress of the entries.

		:param entries: the same German word in different sets
		:param cards: the cards of each word by the set and the word
		"""
		super().__init__()
		self._entries = entries
		self._cards: dict[str, tuple[Card, _Entry]] = {}
		for entry in entries:
			for skill, card in cards.get((entry.setId, entry.word.id), {}).items():
				if skill not in self._cards or card.last > self._cards[skill][0].last:
					self._cards[skill] = card, entry

	def _getStarted(self, exercise: Exercise) -> Iterator[tuple[Question, list[Card]]]:
		"""Get the questions of an exercise that were already asked, with their cards."""
		if not self._cards:
			return
		for entry in self._entries:
			for question in exercise.ask(entry.setId, [entry.word]):
				found = [self._cards[skill] for skill in question.skills if skill in self._cards]
				# Of several sets the one in which the word was asked last
				if found and found[0][1] == entry:
					yield question, [card for card, _entry in found]

	def _isStarted(self, exercise: Exercise) -> bool:
		return any(True for _found in self._getStarted(exercise))

	def _isPassed(self, exercise: Exercise) -> bool:
		"""Whether the next exercise of the path may begin."""
		# An exercise that is not repeated later is asked again until all its mistakes are overcome. The other ones
		# are repeated anyway, and one of their two cards may have a mistake, but be due only in several months
		isLeft = exercise.harder or exercise.isOnce
		if any(
			all(card.box and not (isLeft and card.mistakes) for card in cards)
			for _question, cards in self._getStarted(exercise)
		):
			return True
		harder = exercise.harder
		while harder:
			if self._isStarted(harder):
				return True
			harder = harder.harder
		return False

	def isNew(self) -> bool:
		"""Whether the word was asked in no set, or only in the sidelines."""
		return not isStarted(self._cards)

	def isAsked(self, today: date) -> bool:
		"""Whether the word was asked today in any exercise in any set."""
		return any(card.last >= today for card, _entry in self._cards.values())

	def getDue(self, today: date) -> tuple[date, Question] | None:
		"""Choose what to ask about the word today. It is asked once a day: the other exercises wait.

		:param today: the current day
		:return: the question with the day since which it is due, None if there is nothing to ask
		"""
		isAsked = self.isAsked(today)
		due: list[tuple[date, Question]] = []
		sidelines: list[tuple[date, Question]] = []
		once: list[tuple[date, Question]] = []
		for exercise in EXERCISES:
			if exercise.isProgressShared or (
				(exercise.harder or exercise.isOnce) and self._isPassed(exercise)
			):
				continue
			for question, found in self._getStarted(exercise):
				dueCard = min(found, key=lambda card: card.due)
				# After a mistake that was not corrected the question is due again on the same day
				if dueCard.due <= today and (not isAsked or dueCard.last >= today):
					target = sidelines if exercise.isSideline else once if exercise.isOnce else due
					target.append((dueCard.due, question))
		if not due and not isAsked and not self.isNew():
			# Nothing is to be repeated, so the word goes on along its path
			last, entry = max(self._cards.values(), key=lambda found: found[0].last)
			path = getPath(entry.word)
			following = next((exercise for exercise in path if not self._isPassed(exercise)), None)
			if following and not self._isStarted(following):
				question = following.ask(entry.setId, [entry.word])[0]
				(once if following.isOnce else due).append((last.last + timedelta(days=1), question))
		# The sidelines wait for the exercises about the word itself, and what is asked once waits for all repetitions
		return min(due or sidelines or once, key=lambda item: item[0], default=None)


@dataclass(frozen=True)
class DailyPlan:
	"""What may be asked today."""

	# What is to be repeated, the longest overdue first. A new word may be here too, e.g. a verb that was only conjugated.
	due: tuple[Question, ...]
	# The first questions about the new words of each set
	new: dict[str, tuple[Question, ...]]
	# The sets with new words that wait until tomorrow, because they were already asked today in another exercise
	postponed: frozenset[str]

	@classmethod
	def create(
		cls,
		progress: Progress,
		wordSets: Iterable[WordSet],
		today: date,
		shuffle: Callable[[list[Any]], None] = random.shuffle,
	) -> Self:
		"""Look through all words. The same German word in several sets is asked once
		and is not new if it is started in one of them.

		:param progress: the progress of all words
		:param wordSets: all word sets
		:param today: the current day
		:param shuffle: mixes the questions due since the same day
		:return: the plan
		"""
		entries: dict[str, list[_Entry]] = {}
		for wordSet in wordSets:
			for word in wordSet.words:
				entries.setdefault(word.full, []).append(_Entry(wordSet.id, word))
		cards: dict[tuple[str, str], dict[str, Card]] = {}
		for (setId, wordId, skill), card in progress.cards.items():
			cards.setdefault((setId, wordId), {})[skill] = card
		due: list[tuple[date, Question]] = []
		new: dict[str, list[Question]] = {}
		postponed: set[str] = set()
		for same in entries.values():
			learned = _Learned(same, cards)
			question = learned.getDue(today)
			if question:
				due.append(question)
			if not learned.isNew():
				continue
			if learned.isAsked(today):
				postponed.update(entry.setId for entry in same)
			else:
				for entry in same:
					first, *_others = getPath(entry.word)
					new.setdefault(entry.setId, []).extend(first.ask(entry.setId, [entry.word]))
		shuffle(due)
		due.sort(key=lambda item: item[0])
		questions = tuple(question for _date, question in due)
		return cls(questions, {setId: tuple(items) for setId, items in new.items()}, frozenset(postponed))

	def choose(self, setId: str, limit: int, newLimit: int) -> list[Question]:
		"""Choose the questions of one session.

		:param setId: the word set from which the new words are taken
		:param limit: the largest number of questions, so a long pause does not make the session endless
		:param newLimit: the largest number of new words
		:return: the longest overdue questions, then the new words if there is room for them
		"""

		def isLimited(question: Question) -> bool:
			return question.exercise.isSideline or question.exercise.isOnce

		# The exercises that are asked once wait for the repetitions
		sidelines = sorted(filter(isLimited, self.due), key=lambda question: question.exercise.isOnce)
		sidelines = sidelines[: int(limit * SIDELINE_SHARE)]
		others = [question for question in self.due if not isLimited(question)]
		chosen = {*others[: limit - len(sidelines)], *sidelines}
		due = [question for question in self.due if question in chosen]
		room = min(newLimit, limit - len(due))
		new = self.new.get(setId, ())[:room]
		# A word is asked once a day, a new one from the beginning of its path
		newWords = {question.word.full for question in new}
		return [question for question in due if question.word.full not in newWords] + list(new)
