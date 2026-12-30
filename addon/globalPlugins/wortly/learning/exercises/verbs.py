# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The exercises about the forms of verbs. This module does not depend on NVDA."""

from collections.abc import Iterable
from typing import override

from ...translation import _
from ..answers import checkConjugation, checkVerbForms
from ..conjugation import PERSONS, Tense, conjugate, getPrincipalParts, joinPrincipalParts
from ..letters import Message
from ..pronunciation import Pronunciation, RecordingKind
from ..wordsets import Word
from .base import Check, Exercise, Question, getPrompt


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


class _VerbExercise(Exercise):
	"""An exercise only with verbs. The infinitive is played, its form is typed."""

	@property
	@override
	def unsuitableTemplate(self) -> str:
		# Translators: Shown when the word set has no suitable verbs for the exercise
		return _("The exercise “{exercise}” needs verbs, but the word set “{wordSet}” has none.")

	@override
	def getSound(self, question: Question, puzzle: str) -> Pronunciation:
		return Pronunciation(question.word.de, RecordingKind.WORD)

	@override
	def getTitle(self, question: Question) -> str:
		return self.getFullAnswer(question)


class Conjugation(_VerbExercise):
	"""The forms of verbs in one tense, one question about each person."""

	isSideline = True

	def __init__(self, tense: Tense) -> None:
		"""Create the exercise.

		:param tense: the tense
		"""
		super().__init__()
		self.tense = tense
		self.id = f"conjugation{tense.value.capitalize()}"
		# E.g. "preterite2" for "du gingst"
		self.skills = tuple(f"{tense.value}{number}" for number in range(1, len(PERSONS) + 1))

	@property
	@override
	def name(self) -> str:
		return {
			# Translators: The name of an exercise: forms of German verbs in the present are typed
			Tense.PRESENT: _("Conjugation of verbs, present (Präsens)"),
			# Translators: The name of an exercise: forms of German verbs in the future are typed
			Tense.FUTURE: _("Conjugation of verbs, future (Futur I)"),
			# Translators: The name of an exercise: forms of German verbs in the perfect are typed
			Tense.PERFECT: _("Conjugation of verbs, perfect (Perfekt)"),
			# Translators: The name of an exercise: forms of German verbs in the preterite are typed
			Tense.PRETERITE: _("Conjugation of verbs, preterite (Präteritum)"),
		}[self.tense]

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: a form of a German verb is typed
		return _("Conjugation")

	@property
	@override
	def answerLabel(self) -> str:
		# Translators: The label of the field where a form of a German verb is typed
		return _("&Answer, the form of the verb:")

	@override
	def describeStarted(self, started: int, total: int) -> str:
		# Translators: Added to the name of the exercise with the conjugation of verbs,
		# {started} is the number of persons (I, you, he...) already asked
		return _("persons {started} of {total}").format(started=started, total=total)

	@override
	def getWords(self, words: Iterable[Word]) -> list[Word]:
		"""Choose the verbs, but not the impersonal ones."""
		return [word for word in words if word.conjugation]

	@override
	def ask(self, setId: str, words: Iterable[Word]) -> list[Question]:
		persons = range(len(PERSONS))
		return [Question(self, word, person, setId) for word in self.getWords(words) for person in persons]

	@override
	def getSkills(self, question: Question) -> tuple[str, ...]:
		return (self.skills[question.variant],)

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		"""Ask for a form of a verb. The tense and the pronoun are shown in German, but spoken in the language of NVDA:
		a voice of another language would make e.g. "ihr" and "er" hard to understand.
		"""
		spokenTense, shownTense = {
			# Translators: A German tense, spoken in a question about a verb
			Tense.PRESENT: (_("present"), "Präsens"),
			# Translators: A German tense, spoken in a question about a verb
			Tense.FUTURE: (_("future"), "Futur I"),
			# Translators: A German tense, spoken in a question about a verb
			Tense.PERFECT: (_("perfect"), "Perfekt"),
			# Translators: A German tense, spoken in a question about a verb
			Tense.PRETERITE: (_("preterite"), "Präteritum"),
		}[self.tense]
		spokenPerson = (
			# Translators: The German pronoun "ich", spoken in a question about a verb
			_("I"),
			# Translators: The German pronoun "du", spoken in a question about a verb
			_("you, one person"),
			# Translators: The German pronouns "er, sie, es", spoken in a question about a verb
			_("he, she, it"),
			# Translators: The German pronoun "wir", spoken in a question about a verb
			_("we"),
			# Translators: The German pronoun "ihr", spoken in a question about a verb
			_("you, several people"),
			# Translators: The German pronouns "sie, Sie", spoken in a question about a verb
			_("they or polite you"),
		)[question.variant]
		translation, shownPerson = getPrompt(question.word), PERSONS[question.variant]
		return Message(
			f"{translation}. {spokenTense}, {spokenPerson}.",
			f"{translation}. {question.word.de}, {shownTense}, {shownPerson}",
		)

	@override
	def getAnswer(self, question: Question) -> str:
		parts = conjugate(question.word, self.tense, question.variant)
		return " ".join(forms[0] for _part, forms in parts)

	@override
	def getFullAnswer(self, question: Question) -> str:
		return f"{PERSONS[question.variant].partition('/')[0]} {self.getAnswer(question)}"

	@override
	def getAnswerSound(self, question: Question) -> Pronunciation:
		"""The future and the perfect are not recorded, so nothing is found for them."""
		return Pronunciation(self.getFullAnswer(question), RecordingKind.CONJUGATION)

	@override
	def check(self, question: Question, answer: str) -> Check:
		parts = conjugate(question.word, self.tense, question.variant)
		match, verbParts = checkConjugation(answer, parts, question.variant, self.getAnswer(question))
		return Check(match, verbParts=verbParts)


class VerbForms(_VerbExercise):
	"""The three forms of a verb, e.g. "geht, ging, ist gegangen"."""

	id = "verbForms"
	skills = ("verbForms",)

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: three forms of a German verb are typed, e.g. "geht, ging, ist gegangen"
		return _("Three forms of verbs")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: three forms of a German verb are typed
		return _("Three forms")

	@property
	@override
	def answerLabel(self) -> str:
		# Translators: The label of the field where the present, the preterite and the perfect of a verb are typed
		return _("&Answer, present, preterite and perfect:")

	@override
	def getWords(self, words: Iterable[Word]) -> list[Word]:
		return [word for word in words if word.forms]

	@override
	def isInPath(self, word: Word) -> bool:
		return bool(word.forms) and isIrregular(word)

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		translation = getPrompt(question.word)
		return Message(f"{translation}.", f"{translation}. {question.word.de}")

	@override
	def getAnswer(self, question: Question) -> str:
		return joinPrincipalParts(question.word)

	@override
	def getFullAnswer(self, question: Question) -> str:
		return self.getAnswer(question)

	@override
	def getAnswerSound(self, question: Question) -> Pronunciation:
		return Pronunciation(self.getFullAnswer(question), RecordingKind.FORMS)

	@override
	def getHints(self, question: Question, puzzle: str) -> list[str]:
		"""Tell the whole forms one by one: otherwise the last of them would need too many hints."""
		forms = self.getAnswer(question).split(", ")
		return [", ".join(forms[:count]) for count in range(1, len(forms) + 1)]

	@override
	def check(self, question: Question, answer: str) -> Check:
		parts = getPrincipalParts(question.word)
		match, verbParts = checkVerbForms(answer, parts, self.getAnswer(question))
		return Check(match, verbParts=verbParts)
