# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The exercises with the example sentences of the words. This module does not depend on NVDA."""

import random
import re
from abc import abstractmethod
from collections.abc import Iterable
from dataclasses import replace
from typing import override

from ...translation import _, ngettext
from ..answers import checkGerman, checkSentence, splitSentence
from ..letters import GAP, Message
from ..pronunciation import Pronunciation, RecordingKind
from ..wordsets import Synonym, Word
from .base import Check, Exercise, Question

# A shorter sentence can be made of its words in one or two ways
MIN_WORDS = 4
# A German voice makes a pause instead of the missing word
SPOKEN_GAP = "..."


def getForm(word: Word) -> str:
	"""Get how a word is written in its example.

	:param word: the word
	:return: e.g. "Sprachen" for "Sprache", or two words for a separable verb: "fülle aus"
	"""
	return word.example.get("form", word.de)


def findForm(word: Word, form: str) -> tuple[int, ...]:
	"""Find a word or several ones in an example.

	:param word: the word with the example
	:param form: what to find, as it is written in the sentence
	:return: the numbers of its parts among the words of the sentence from 0,
		empty if there is no example or the place is not clear
	"""
	sentence = [item.lower() for item in splitSentence(word.example.get("de", ""))]
	parts = form.lower().split()
	starts = [index for index in range(len(sentence)) if sentence[index : index + len(parts)] == parts]
	if parts and len(starts) == 1:
		# The parts stand together, even if one of them is also elsewhere: "um die" in "Die Post ist um die Ecke."
		return tuple(range(starts[0], starts[0] + len(parts)))
	if any(sentence.count(part) != 1 for part in parts):
		return ()
	return tuple(sentence.index(part) for part in parts)


class _SentenceExercise(Exercise):
	"""An exercise only with the words that have an example."""

	@property
	@override
	def unsuitableTemplate(self) -> str:
		# Translators: Shown when no word of the word set has a suitable example sentence for the exercise
		return _(
			"The exercise “{exercise}” needs example sentences, but the word set “{wordSet}” has no suitable ones.",
		)

	@override
	def getAnswerSound(self, question: Question) -> Pronunciation:
		return Pronunciation(question.word.example["de"], RecordingKind.SENTENCE)


class _WholeSentence(_SentenceExercise):
	"""An exercise in which the whole sentence is typed."""

	@property
	@override
	def answerLabel(self) -> str:
		# Translators: The label of the field where a whole German sentence is typed
		return _("&Answer, the whole sentence:")

	@property
	@override
	def hintTemplate(self) -> str:
		# Translators: A hint, {text} is the next word of a German sentence
		return _("Next word: {text}")

	@property
	@override
	def lastHintTemplate(self) -> str:
		# Translators: The last hint, {text} is the last word of a German sentence
		return _("Last word: {text}")

	@override
	def getWords(self, words: Iterable[Word]) -> list[Word]:
		return [word for word in words if word.example]

	@override
	def getAnswer(self, question: Question) -> str:
		return " ".join(splitSentence(question.word.example["de"]))

	@override
	def getFullAnswer(self, question: Question) -> str:
		return question.word.example["de"]

	@override
	def getTitle(self, question: Question) -> str:
		return question.word.example["de"]

	@override
	def getHints(self, question: Question, puzzle: str) -> list[str]:
		"""Tell the words one by one: a hint is spelled, and a whole sentence would be too long for it."""
		return self.getAnswer(question).split()

	@override
	def check(self, question: Question, answer: str) -> Check:
		match, sentence = checkSentence(
			answer,
			question.word.example["de"],
			self._getOtherOrders(question.word),
		)
		return Check(match, sentence=sentence)

	def _getOtherOrders(self, word: Word) -> tuple[str, ...]:
		"""Get the sentences that are right too."""
		return ()


class _Gap(_SentenceExercise):
	"""The translation of a sentence is spoken, the German one is played without some words, which are typed."""

	# Repeating all sentences every time would leave too little room for new words
	isOnce = True

	@abstractmethod
	def getForm(self, word: Word) -> str:
		"""Get what is missing in the example of a word, as it is written there; empty if it is not suitable."""

	@override
	def getWords(self, words: Iterable[Word]) -> list[Word]:
		return [word for word in words if self.isInPath(word)]

	@override
	def isInPath(self, word: Word) -> bool:
		return bool(findForm(word, self.getForm(word)))

	def _hideForm(self, word: Word, gap: str) -> str:
		"""Replace the missing words in the example."""
		sentence, places = word.example["de"], findForm(word, self.getForm(word))
		result, rest = "", sentence
		for index, item in enumerate(splitSentence(sentence)):
			before, _item, rest = rest.partition(item)
			result += before + (gap if index in places else item)
		return result + rest

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		"""Tell the translation and the place of the gap: a pause may not be heard, e.g. at the beginning."""
		word = question.word
		places, translation = findForm(word, self.getForm(word)), word.example["translation"]
		# Translators: Spoken in the question with a German sentence. {places} is the number of the missing word
		# in the sentence, or two numbers for a verb of two parts, {total} is the number of all words
		template = ngettext(
			"Word {places} of {total} is missing.",
			"Words {places} of {total} are missing.",
			len(places),
		)
		place = template.format(
			places=", ".join(str(index + 1) for index in places),
			total=len(splitSentence(word.example["de"])),
		)
		return Message(f"{translation} {place}", f"{translation} {self._hideForm(word, GAP * 3)}")

	@override
	def getSound(self, question: Question, puzzle: str) -> Pronunciation:
		return Pronunciation(self._hideForm(question.word, SPOKEN_GAP))

	@override
	def getAnswer(self, question: Question) -> str:
		return self.getForm(question.word)

	@override
	def getFullAnswer(self, question: Question) -> str:
		return self.getForm(question.word)

	@override
	def getRightAnswer(self, question: Question) -> str:
		return f"{self.getForm(question.word)}. {question.word.example['de']}"


class SentenceGap(_Gap):
	"""The word being learned is missing in its example."""

	id = "sentenceGap"
	skills = ("sentenceGap",)

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: a German sentence is played without one word, this word is typed
		return _("Missing word in a sentence")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: the word that is missing in a German sentence is typed
		return _("Missing word")

	@property
	@override
	def answerLabel(self) -> str:
		# Translators: The label of the field where the word that is missing in a German sentence is typed
		return _("&Answer, the missing word:")

	@property
	@override
	def correctionLabel(self) -> str:
		"""The whole sentence is played, but only the word is to be typed."""
		# Translators: The label of the answer field after a mistake in a missing word. It is also spoken,
		# then the whole sentence is played
		return _("Type the right &answer, the missing word:")

	@override
	def getForm(self, word: Word) -> str:
		return getForm(word)

	@override
	def check(self, question: Question, answer: str) -> Check:
		"""Check the form. An article typed with it is ignored: it may have another case than in the word set.
		A synonym is right only if it fits into the same sentence without a change: not a verb,
		because "Wir öffnen" has the form of the infinitive, but "Wir aufmachen" is wrong."""
		word, form = question.word, getForm(question.word)
		isUnchanged = form.lower() == word.de.lower()
		synonyms = tuple(
			replace(synonym, article=())
			for synonym in word.deAlso
			if isUnchanged
			and word.type != "verb"
			and (not word.article or set(word.article) & set(synonym.article))
		)
		others = tuple(Synonym(other, ()) for other in word.exampleAlso)
		word = replace(word, de=form, article=(), deAlso=synonyms + others)
		return Check(*checkGerman(answer.replace(",", " "), word))


class PrepositionGap(_Gap):
	"""A preposition is missing in the example, together with its article, whose case depends on it."""

	id = "preposition"
	skills = ("preposition",)

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: a German sentence is played without the preposition and its article
		return _("Preposition in a sentence")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: the preposition missing in a German sentence is typed
		return _("Preposition")

	@property
	@override
	def answerLabel(self) -> str:
		# Translators: The label of the field where the preposition missing in a German sentence is typed.
		# If its article is missing too, it is typed with it
		return _("&Answer, the preposition and its article:")

	@property
	@override
	def correctionLabel(self) -> str:
		"""The whole sentence is played, but only the preposition is to be typed."""
		# Translators: The label of the answer field after a mistake in a missing preposition. It is also spoken,
		# then the whole sentence is played
		return _("Type the right &answer, the missing preposition:")

	@property
	@override
	def unsuitableTemplate(self) -> str:
		# Translators: Shown when there are no sentences with a preposition to be learned in the word set
		return _(
			"The exercise “{exercise}” needs sentences with prepositions, but the word set “{wordSet}” has none.",
		)

	@override
	def getForm(self, word: Word) -> str:
		return word.example.get("preposition", "")

	@override
	def check(self, question: Question, answer: str) -> Check:
		"""Compare word by word: the article may be wrong although the preposition is right.
		The mistakes are told with the places of the words in the whole sentence, as the question does."""
		word, form = question.word, self.getForm(question.word)
		for variant in (form, *word.prepositionAlso):
			match, _sentence = checkSentence(answer, variant)
			if match.right:
				return Check(match)
		match, sentence = checkSentence(answer, form)
		places = (0, *(index + 1 for index in findForm(word, form)))
		mistakes = tuple(replace(item, number=places[item.number]) for item in sentence.mistakes)
		return Check(match, sentence=replace(sentence, mistakes=mistakes))


class SentenceByEar(_WholeSentence):
	"""A German sentence is played and typed."""

	id = "sentenceByEar"
	skills = ("sentenceByEar",)

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: a German sentence is played and typed
		return _("Dictation of sentences, by ear")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: a German sentence is played and typed
		return _("Dictation of a sentence")

	@override
	def getWords(self, words: Iterable[Word]) -> list[Word]:
		"""Leave out the sentences with digits: nobody knows whether to type them in digits or in words."""
		return [word for word in super().getWords(words) if not re.search(r"\d", word.example["de"])]

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		# Translators: The question of the exercise in which a German sentence is only played
		return Message("", _("Listen and type the sentence."))

	@override
	def getSound(self, question: Question, puzzle: str) -> Pronunciation:
		return Pronunciation(question.word.example["de"], RecordingKind.SENTENCE)


class SentenceFromWords(_WholeSentence):
	"""The words of a sentence are played in a random order after its translation, the sentence is typed."""

	id = "sentenceFromWords"
	skills = ("sentenceFromWords",)

	@property
	@override
	def name(self) -> str:
		# Translators: The name of an exercise: the words of a German sentence are played in a random order
		return _("Sentence from mixed words")

	@property
	@override
	def shortName(self) -> str:
		# Translators: The short name of an exercise: a German sentence is made of the played words
		return _("Sentence from words")

	@override
	def getWords(self, words: Iterable[Word]) -> list[Word]:
		return [word for word in words if len(splitSentence(word.example.get("de", ""))) >= MIN_WORDS]

	@override
	def _getOtherOrders(self, word: Word) -> tuple[str, ...]:
		return word.exampleOrders

	@override
	def makePuzzle(self, question: Question) -> str:
		"""Mix the words. The first one stays: "Heute koche ich" and "Ich koche heute" are both good sentences."""
		first, *others = splitSentence(question.word.example["de"])
		mixed = random.sample(others, len(others))
		if mixed == others:
			mixed = [*others[1:], others[0]]
		return ", ".join((first, *mixed))

	@override
	def getText(self, question: Question, puzzle: str) -> Message:
		translation = question.word.example["translation"]
		# Translators: Spoken before the words of a German sentence are played in a random order
		return Message(f"{translation} {_('The first word is in its place.')}", f"{translation} {puzzle}")

	@override
	def getSound(self, question: Question, puzzle: str) -> Pronunciation:
		return Pronunciation(puzzle)
