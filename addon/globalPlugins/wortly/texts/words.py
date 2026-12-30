# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The texts about words: what they mean, how well they are learned, the statistics.
This module does not depend on NVDA."""

from collections.abc import Iterable
from datetime import date

from ..learning.conjugation import joinPrincipalParts
from ..learning.exercises import EXERCISES, Question, getPrompt
from ..learning.overview import Answers, Overview, WordCount
from ..learning.repetition import INTERVALS, Progress
from ..learning.wordsets import Word
from ..translation import _, ngettext


def getDailyLabel(dueCount: int, newCount: int) -> str:
	"""Get the label of the button that begins today's training.

	:param dueCount: the number of words to be repeated today
	:param newCount: the number of new words
	:return: the translated label
	"""
	# Translators: The button that begins today's training: {due} is the number of words to be repeated
	return _("&Today's training, to repeat: {due}, new words: {new}").format(due=dueCount, new=newCount)


def getHardWords(questions: Iterable[tuple[Question, int]]) -> list[str]:
	"""Describe the words with mistakes.

	:param questions: the questions and the numbers of mistakes, the hardest first
	:return: the hardest words first
	"""

	def describe(question: Question, count: int) -> str:
		# Translators: A word in the list of hard words, e.g. "der Arzt - doctor, 2 mistakes"
		text = ngettext("{german} - {word}, {count} mistake", "{german} - {word}, {count} mistakes", count)
		german = question.exercise.getTitle(question)
		return text.format(german=german, word=getPrompt(question.word), count=count)

	return [describe(question, count) for question, count in questions]


def getWordTitle(word: Word) -> str:
	"""Get the short description of a word for a list.

	:param word: the word
	:return: the German word with its article and its main translation, with a clarification if there is one
	"""
	return f"{word.full} - {getPrompt(word)}"


def _describeForms(word: Word) -> str:
	"""Tell about the plural of a noun or the three forms of a verb, empty for the other words."""
	if word.forms:
		# Translators: A line about a German verb, {forms} is e.g. "geht, ging, ist gegangen"
		return _("Three forms: {forms}").format(forms=joinPrincipalParts(word))
	if word.pluralOnly:
		# Translators: A line about a German noun such as "Eltern"
		return _("Used only in the plural")
	if word.plural:
		forms = " / ".join([word.fullPlural, *(f"die {form}" for form in word.pluralAlso)])
		# Translators: A line about a German noun, {forms} is e.g. "die Ärzte"
		return _("Plural: {forms}").format(forms=forms)
	# Translators: A line about a German noun such as "Milch"
	return _("No plural") if word.isNoun else ""


def describeWord(word: Word) -> str:
	"""Tell everything about a word except the progress.

	:param word: the word
	:return: the translated text, each fact on its own line
	"""

	lines = [word.full, _describeForms(word)]
	# Translators: A line about a German word with all its main translations
	lines.append(_("Translation: {words}").format(words=", ".join(word.translations)))
	if word.translationsAlso:
		# Translators: A line about a German word with its rarer translations
		lines.append(_("Also accepted: {words}").format(words=", ".join(word.translationsAlso)))
	if word.hint:
		# Translators: A line about a German word with a clarification of its meaning
		lines.append(_("Note: {text}").format(text=word.hint))
	if word.deAlso:
		# Translators: A line about a German word with its German synonyms
		lines.append(_("Synonyms: {words}").format(words=", ".join(synonym.full for synonym in word.deAlso)))
	if word.example:
		# Translators: A line with a German sentence and its translation
		template = _("Example: {german} - {translation}")
		lines.append(template.format(german=word.example["de"], translation=word.example["translation"]))
	return "\n".join(line for line in lines if line)


def describeProgress(progress: Progress, setId: str, word: Word, today: date) -> str:
	"""Tell how well a word is learned in each exercise.

	:param progress: the progress of all words
	:param setId: the word set
	:param word: the word
	:param today: the current day
	:return: the translated text, each exercise that is already started on its own line
	"""
	lines: list[str] = []
	for exercise in EXERCISES:
		if exercise.isProgressShared:
			continue
		questions = exercise.ask(setId, [word])
		cards = [
			card
			for question in questions
			for skill in question.skills
			if (card := progress.cards.get((setId, word.id, skill)))
		]
		if not cards:
			continue
		started = exercise.describeStarted(len(cards), len(questions))
		name = f"{exercise.progressName}, {started}" if started else exercise.progressName
		days = (min(card.due for card in cards) - today).days
		if days > 0:
			# Translators: When a word is to be repeated
			when = ngettext("repeat in {count} day", "repeat in {count} days", days).format(count=days)
		else:
			# Translators: When a word is to be repeated
			when = _("repeat today")
		# Translators: The progress of a word in an exercise, {when} is e.g. "repeat in 3 days"
		template = _("{exercise}: level {level} of {highest}, {when}")
		level, highest = min(card.box for card in cards), len(INTERVALS) - 1
		lines.append(template.format(exercise=name, level=level, highest=highest, when=when))
	if not lines:
		# Translators: The progress of a word that was not asked yet
		return _("Progress: not started yet")
	# Translators: Precedes the lines with the progress of a word in each exercise
	return "\n".join([_("Progress:"), *lines])


def getOverview(overview: Overview) -> str:
	"""Summarize the statistics in a few short sentences.

	:param overview: the statistics
	:return: the translated text, each fact on its own line
	"""
	words = overview.words
	# Translators: The first line of the statistics
	template = _("Words started: {started} of {total}. Learned: {learned}.")
	return "\n".join(
		[
			template.format(started=words.started, total=words.total, learned=words.learned),
			# Translators: The period in the statistics of answers
			_describeAnswers(_("Today"), overview.today),
			# Translators: The period in the statistics of answers
			_describeAnswers(_("Last 7 days"), overview.week),
		],
	)


def _describeAnswers(period: str, answers: Answers) -> str:
	if not answers.total:
		# Translators: A line of the statistics, {period} is e.g. "Today"
		return _("{period}: no answers.").format(period=period)
	template = ngettext(
		# Translators: A line of the statistics, {period} is e.g. "Today"
		"{period}: {count} answer, {percentage}% right.",
		"{period}: {count} answers, {percentage}% right.",
		answers.total,
	)
	return template.format(period=period, count=answers.total, percentage=answers.percentage)


def getSetStatistics(title: str, count: WordCount) -> str:
	"""Tell how many words of a set are learned.

	:param title: the title of the word set
	:param count: the numbers of words
	:return: the translated text for a list
	"""
	if not count.started:
		# Translators: A word set in the statistics
		return _("{title}: not started, {total} words").format(title=title, total=count.total)
	# Translators: A word set in the statistics
	template = _("{title}: started {started} of {total}, learned {learned}")
	return template.format(title=title, started=count.started, total=count.total, learned=count.learned)
