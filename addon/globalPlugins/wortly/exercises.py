# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The exercises and their questions. This module does not depend on NVDA."""

import random
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from .conjugation import PERSONS, Tense, VerbParts, conjugate, getPrincipalParts
from .repetition import Skill
from .wordsets import Word

# The part of the letters replaced with gaps
GAP_SHARE = 0.4
GAP = "_"


def chooseGaps(text: str) -> tuple[int, ...]:
	"""Choose the letters to replace with gaps, never the first letter of a word.

	:param text: a German word or a phrase
	:return: the positions of the letters in ascending order, at least one if the text has a suitable letter
	"""
	letters = [index for index, char in enumerate(text) if char.isalpha()]
	suitable = [index for index in letters if index and text[index - 1].isalpha()]
	count = min(max(1, round(len(letters) * GAP_SHARE)), len(suitable))
	return tuple(sorted(random.sample(suitable, count)))


class Exercise(Enum):
	"""The exercises from the easiest to the hardest; the values are written to the history of answers."""

	DE_TO_UK = "de2uk"
	MISSING_LETTERS = "missingLetters"
	UK_TO_DE = "uk2de"
	WORD_BY_EAR = "wordByEar"
	ARTICLE_BY_EAR = "articleByEar"
	ARTICLE_TRANSLATION = "articleTranslation"
	PLURAL = "plural"
	CONJUGATION_PRESENT = "conjugationPresent"
	CONJUGATION_FUTURE = "conjugationFuture"
	CONJUGATION_PERFECT = "conjugationPerfect"
	CONJUGATION_PRETERITE = "conjugationPreterite"
	VERB_FORMS = "verbForms"

	@property
	def withArticle(self) -> bool:
		"""Whether the article is a part of the answer."""
		return self in (Exercise.ARTICLE_BY_EAR, Exercise.ARTICLE_TRANSLATION)

	@property
	def byEar(self) -> bool:
		"""Whether a German word is played as the question or as a part of it."""
		return self.withVerbs or self in (
			Exercise.DE_TO_UK,
			Exercise.WORD_BY_EAR,
			Exercise.ARTICLE_BY_EAR,
			Exercise.PLURAL,
		)

	@property
	def withSynonyms(self) -> bool:
		"""Whether a German synonym is a right answer: the user does not see or hear the word itself."""
		return self in (Exercise.UK_TO_DE, Exercise.ARTICLE_TRANSLATION)

	@property
	def tense(self) -> Tense | None:
		"""The tense of an exercise with the conjugation of verbs."""
		return {
			Exercise.CONJUGATION_PRESENT: Tense.PRESENT,
			Exercise.CONJUGATION_FUTURE: Tense.FUTURE,
			Exercise.CONJUGATION_PERFECT: Tense.PERFECT,
			Exercise.CONJUGATION_PRETERITE: Tense.PRETERITE,
		}.get(self)

	@property
	def withVerbs(self) -> bool:
		"""Whether only verbs are asked."""
		return self is Exercise.VERB_FORMS or self.tense is not None

	def getWords(self, words: Iterable[Word]) -> list[Word]:
		"""Choose the words suitable for the exercise.

		:param words: the words of a set
		:return: all words; for articles only nouns, but not those used only in the plural: they all have "die";
			for the plural only nouns that have both numbers; for a conjugation not the impersonal verbs
		"""
		if self is Exercise.VERB_FORMS:
			return [word for word in words if word.forms]
		if self.tense:
			return [word for word in words if word.conjugation]
		if self is Exercise.PLURAL:
			return [word for word in words if word.plural and not word.pluralOnly]
		return [word for word in words if not self.withArticle or (word.article and not word.pluralOnly)]

	def ask(self, setId: str, words: Iterable[Word]) -> list["Question"]:
		"""Create the questions about words, those not suitable for the exercise are skipped.

		:param setId: the word set, the progress is kept for each set
		:param words: the words of the set
		:return: the questions in the order of the words, for a conjugation one for each person
		"""
		persons = range(len(PERSONS)) if self.tense else (0,)
		return [Question(self, word, person, setId) for word in self.getWords(words) for person in persons]


@dataclass(frozen=True)
class Question:
	"""What is asked at once."""

	exercise: Exercise
	word: Word
	# The number of the person in PERSONS for a conjugation, otherwise always 0
	person: int = 0
	# The word set, needed only for the progress and the recordings
	setId: str = ""

	@property
	def skills(self) -> tuple[Skill, ...]:
		"""The skills trained by the question."""
		if self.exercise.withArticle:
			return Skill.ARTICLE, Skill.DICTATION
		if self.exercise.tense:
			return (Skill(f"{self.exercise.tense.value}{self.person + 1}"),)
		return (
			{
				Exercise.DE_TO_UK: Skill.DE_TO_UK,
				Exercise.MISSING_LETTERS: Skill.MISSING_LETTERS,
				Exercise.UK_TO_DE: Skill.UK_TO_DE,
				Exercise.WORD_BY_EAR: Skill.WORD_BY_EAR,
				Exercise.PLURAL: Skill.PLURAL,
				Exercise.VERB_FORMS: Skill.VERB_FORMS,
			}[self.exercise],
		)

	@property
	def verbParts(self) -> VerbParts:
		"""The parts of the right answer about a verb, empty in the other exercises."""
		if self.exercise.tense:
			return conjugate(self.word, self.exercise.tense, self.person)
		return getPrincipalParts(self.word) if self.exercise is Exercise.VERB_FORMS else ()

	@property
	def answer(self) -> str:
		"""The main right answer without an article or a pronoun: hints reveal it and mistakes are explained by it."""
		if self.exercise is Exercise.DE_TO_UK:
			return self.word.uk[0]
		if self.exercise is Exercise.PLURAL:
			return self.word.plural or ""
		if self.verbParts:
			texts = [forms[0] for _part, forms in self.verbParts]
			if self.exercise is Exercise.VERB_FORMS:
				present, preterite, auxiliary, participle = texts
				return f"{present}, {preterite}, {auxiliary} {participle}"
			return " ".join(texts)
		return self.word.de

	@property
	def fullAnswer(self) -> str:
		"""The right German answer as it is told and played: with the article or the pronoun."""
		if self.exercise is Exercise.PLURAL:
			return self.word.fullPlural
		if self.exercise.tense:
			return f"{PERSONS[self.person].partition('/')[0]} {self.answer}"
		return self.answer if self.exercise is Exercise.VERB_FORMS else self.word.full
