# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The forms of German verbs. This module does not depend on NVDA."""

from enum import Enum, StrEnum, auto

from .wordsets import Word

# As they are shown in a question; the first pronoun is used in the right answer
PERSONS = ("ich", "du", "er/sie/es", "wir", "ihr", "sie/Sie")
AUXILIARIES = {
	"haben": ("habe", "hast", "hat", "haben", "habt", "haben"),
	"sein": ("bin", "bist", "ist", "sind", "seid", "sind"),
	"werden": ("werde", "wirst", "wird", "werden", "werdet", "werden"),
}
# The number of the person of the three principal forms: er/sie/es
THIRD_PERSON = 2


class Tense(StrEnum):
	"""The learned tenses, the values are used in the data of words and in the saved progress."""

	PRESENT = "present"
	PRETERITE = "preterite"
	PERFECT = "perfect"
	FUTURE = "future"


class Part(Enum):
	"""A part of the answer about a verb."""

	PRONOUN = auto()
	PRESENT = auto()
	PRETERITE = auto()
	AUXILIARY = auto()
	PARTICIPLE = auto()
	INFINITIVE = auto()


# The parts of an answer in their order with the accepted forms, the main one is the first
type VerbParts = tuple[tuple[Part, tuple[str, ...]], ...]


def getPrincipalParts(word: Word) -> VerbParts:
	"""Get the three forms of a verb, e.g. geht, ging, ist gegangen.

	:param word: a verb
	:return: the present, the preterite, the auxiliary verb and the participle
	"""

	def getForms(name: str, tense: Tense) -> tuple[str, ...]:
		others = word.conjugation[tense.value][THIRD_PERSON] if word.conjugation else ()
		return tuple(dict.fromkeys((word.forms[name], *others)))

	return (
		(Part.PRESENT, getForms("present3", Tense.PRESENT)),
		(Part.PRETERITE, getForms("preterite", Tense.PRETERITE)),
		(Part.AUXILIARY, (AUXILIARIES[word.forms["auxiliary"]][THIRD_PERSON],)),
		(Part.PARTICIPLE, (word.forms["participle"],)),
	)


def joinPrincipalParts(word: Word) -> str:
	"""Get the three forms of a verb as they are told.

	:param word: a verb
	:return: the main forms, e.g. "geht, ging, ist gegangen"
	"""
	present, preterite, auxiliary, participle = (forms[0] for _part, forms in getPrincipalParts(word))
	return f"{present}, {preterite}, {auxiliary} {participle}"


def conjugate(word: Word, tense: Tense, person: int) -> VerbParts:
	"""Get a form of a verb.

	:param word: a verb with a conjugation
	:param tense: the tense
	:param person: the number of the person in PERSONS
	:return: one part for a simple tense, the auxiliary verb and the main one for a compound tense
	"""
	if tense is Tense.PRESENT:
		return ((Part.PRESENT, word.conjugation[tense.value][person]),)
	if tense is Tense.PRETERITE:
		return ((Part.PRETERITE, word.conjugation[tense.value][person]),)
	if tense is Tense.PERFECT:
		auxiliary = AUXILIARIES[word.forms["auxiliary"]][person]
		return (Part.AUXILIARY, (auxiliary,)), (Part.PARTICIPLE, (word.forms["participle"],))
	return (Part.AUXILIARY, (AUXILIARIES["werden"][person],)), (Part.INFINITIVE, (word.de,))
