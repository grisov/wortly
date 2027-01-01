# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""All exercises. The other modules use the list and do not depend on what is in it.
Only the statistics name an exercise: a word is learned when it is translated into German.
"""

from ..conjugation import Tense
from .base import Check, Exercise, Grade, Question, getPrompt
from .nouns import ArticleByEar, ArticleTranslation, Plural
from .numbers import NumberByEar
from .sentences import PrepositionGap, SentenceByEar, SentenceFromWords, SentenceGap
from .verbs import Conjugation, VerbForms
from .words import IntoGerman, FromGerman, MissingLetters, WordByEar

UK_TO_DE = IntoGerman()
MISSING_LETTERS = MissingLetters(harder=UK_TO_DE)
DE_TO_UK = FromGerman(harder=MISSING_LETTERS)
WORD_BY_EAR = WordByEar()
NUMBER_BY_EAR = NumberByEar()
ARTICLE_BY_EAR = ArticleByEar()
ARTICLE_TRANSLATION = ArticleTranslation()
PLURAL = Plural()
CONJUGATION_PRESENT = Conjugation(Tense.PRESENT)
CONJUGATION_FUTURE = Conjugation(Tense.FUTURE)
CONJUGATION_PERFECT = Conjugation(Tense.PERFECT)
CONJUGATION_PRETERITE = Conjugation(Tense.PRETERITE)
VERB_FORMS = VerbForms()
SENTENCE_FROM_WORDS = SentenceFromWords()
SENTENCE_BY_EAR = SentenceByEar()
SENTENCE_GAP = SentenceGap()
PREPOSITION = PrepositionGap()

# From the easiest to the hardest: the order in the window and in the path of a new word in today's training
EXERCISES: list[Exercise] = [
	DE_TO_UK,
	NUMBER_BY_EAR,
	MISSING_LETTERS,
	UK_TO_DE,
	WORD_BY_EAR,
	ARTICLE_BY_EAR,
	ARTICLE_TRANSLATION,
	PLURAL,
	CONJUGATION_PRESENT,
	CONJUGATION_FUTURE,
	CONJUGATION_PERFECT,
	CONJUGATION_PRETERITE,
	VERB_FORMS,
	SENTENCE_GAP,
	PREPOSITION,
	SENTENCE_FROM_WORDS,
	SENTENCE_BY_EAR,
]


def findExercise(exerciseId: str) -> Exercise | None:
	"""Find an exercise by its saved name.

	:param exerciseId: the id of the exercise
	:return: the exercise, None if this version of the add-on does not have it
	"""
	return next((exercise for exercise in EXERCISES if exercise.id == exerciseId), None)


__all__ = ["EXERCISES", "UK_TO_DE", "Check", "Exercise", "Grade", "Question", "findExercise", "getPrompt"]
