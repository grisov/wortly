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

from .conjugation import Tense
from .exercises import Exercise, Question
from .repetition import Card, Progress, Skill
from .wordsets import PERSON_COUNT, Word, WordSet

# The conjugation has 24 cards for each verb: without its own limit it would crowd out the other exercises
CONJUGATION_SHARE = 0.25
CONJUGATION_SKILLS = frozenset(
	Skill(f"{tense}{person}") for tense in Tense for person in range(1, PERSON_COUNT + 1)
)
# The first exercises only prepare for the translation into German. When an exercise is answered right,
# a harder one follows on another day instead of its repetition.
PREPARATION = (Exercise.DE_TO_UK, Exercise.MISSING_LETTERS, Exercise.UK_TO_DE)


def isIrregular(verb: Word) -> bool:
	"""Whether the three forms of a verb must be learned by heart.

	:param verb: a verb with its forms
	:return: False if the forms follow the rule, e.g. "wohnt, wohnte, hat gewohnt"
	"""
	present, _space, prefix = verb.forms["present3"].partition(" ")
	preterite = verb.forms["preterite"].partition(" ")[0]
	stem = verb.de.removeprefix(prefix).removesuffix("n").removesuffix("e")
	return (
		present not in (f"{stem}t", f"{stem}et")
		or preterite not in (f"{stem}te", f"{stem}ete")
		or not verb.forms["participle"].endswith("t")
	)


def getPath(word: Word) -> tuple[Exercise, ...]:
	"""Get the exercises through which a new word goes, from the easiest.

	:param word: the word
	:return: the exercises, each following one begins after the previous one is answered right
	"""
	path = [*PREPARATION]
	if Exercise.ARTICLE_BY_EAR.getWords([word]):
		# It is a dictation too
		path.append(Exercise.ARTICLE_BY_EAR)
	else:
		path.append(Exercise.WORD_BY_EAR)
	if Exercise.PLURAL.getWords([word]):
		path.append(Exercise.PLURAL)
	if word.forms and isIrregular(word):
		path.append(Exercise.VERB_FORMS)
	return tuple(path)


def isStarted(skills: Iterable[Skill]) -> bool:
	"""Whether a word is not new any more. The conjugation does not matter: the forms may be typed
	before the meaning of the verb is learned.

	:param skills: the skills in which the word was asked
	:return: False if the word is still to be learned from the beginning
	"""
	return any(skill not in CONJUGATION_SKILLS for skill in skills)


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
		cards: Mapping[tuple[str, str], Mapping[Skill, Card]],
	) -> None:
		"""Join the progress of the entries.

		:param entries: the same German word in different sets
		:param cards: the cards of each word by the set and the word
		"""
		super().__init__()
		self._entries = entries
		self._cards: dict[Skill, tuple[Card, _Entry]] = {}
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

	def _isPassed(self, exercise: Exercise) -> bool:
		"""Whether the next exercise of the path may begin."""
		if any(all(card.box for card in cards) for _question, cards in self._getStarted(exercise)):
			return True
		return exercise in PREPARATION and any(
			True
			for harder in PREPARATION[PREPARATION.index(exercise) + 1 :]
			for _ in self._getStarted(harder)
		)

	def isNew(self) -> bool:
		"""Whether the word was asked in no set, or only in the conjugation."""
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
		conjugation: list[tuple[date, Question]] = []
		for exercise in Exercise:
			if exercise is Exercise.ARTICLE_TRANSLATION:
				# It shares the progress with the other exercise with articles
				continue
			if exercise in PREPARATION[:-1] and self._isPassed(exercise):
				continue
			for question, found in self._getStarted(exercise):
				dueCard = min(found, key=lambda card: card.due)
				# After a mistake that was not corrected the question is due again on the same day
				if dueCard.due <= today and (not isAsked or dueCard.last >= today):
					(conjugation if exercise.tense else due).append((dueCard.due, question))
		if not due and not isAsked and not self.isNew():
			# Nothing is to be repeated, so the word goes on along its path
			last, entry = max(self._cards.values(), key=lambda found: found[0].last)
			path = getPath(entry.word)
			following = next((exercise for exercise in path if not self._isPassed(exercise)), None)
			if following and not any(True for _ in self._getStarted(following)):
				question = following.ask(entry.setId, [entry.word])[0]
				due.append((last.last + timedelta(days=1), question))
		# The conjugation waits for the exercises about the word itself
		return min(due or conjugation, key=lambda item: item[0], default=None)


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
		cards: dict[tuple[str, str], dict[Skill, Card]] = {}
		for (setId, wordId, skill), card in progress.cards.items():
			cards.setdefault((setId, wordId), {})[skill] = card
		due: list[tuple[date, Question]] = []
		new: dict[str, tuple[Question, ...]] = {}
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
					new[entry.setId] = *new.get(entry.setId, ()), *first.ask(entry.setId, [entry.word])
		shuffle(due)
		due.sort(key=lambda item: item[0])
		return cls(tuple(question for _date, question in due), new, frozenset(postponed))

	def choose(self, setId: str, limit: int, newLimit: int) -> list[Question]:
		"""Choose the questions of one session.

		:param setId: the word set from which the new words are taken
		:param limit: the largest number of questions, so a long pause does not make the session endless
		:param newLimit: the largest number of new words
		:return: the longest overdue questions, then the new words if there is room for them
		"""
		conjugation = [question for question in self.due if question.exercise.tense]
		conjugation = conjugation[: int(limit * CONJUGATION_SHARE)]
		others = [question for question in self.due if not question.exercise.tense]
		chosen = {*others[: limit - len(conjugation)], *conjugation}
		due = [question for question in self.due if question in chosen]
		room = min(newLimit, limit - len(due))
		new = self.new.get(setId, ())[:room]
		# A word is asked once a day, a new one from the beginning of its path
		newWords = {question.word.full for question in new}
		return [question for question in due if question.word.full not in newWords] + list(new)
