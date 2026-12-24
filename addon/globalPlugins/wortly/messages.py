# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The texts told to the user during the training."""

from collections.abc import Callable
from typing import NamedTuple

import addonHandler
from logHandler import log

from .answers import ArticleFlaw, ArticleMatch, Edit, Flaw
from .repetition import Skill
from .session import GAP, Exercise, Outcome, Session
from .wordsets import Word

try:
	addonHandler.initTranslation()
except addonHandler.AddonError:
	log.warning("Unable to init translations. This may be because the addon is running from NVDA scratchpad.")
_: Callable[[str], str]
ngettext: Callable[[str, str, int], str]


class Message(NamedTuple):
	"""A message to the user."""

	speech: str
	# Shows the letters themselves instead of their names
	braille: str


def getExerciseName(exercise: Exercise) -> str:
	"""Get the name of an exercise.

	:param exercise: the exercise
	:return: the translated name
	"""
	return {
		# Translators: The name of an exercise: a German word is played, its Ukrainian translation is typed
		Exercise.DE_TO_UK: _("From German into Ukrainian, by ear"),
		# Translators: The name of an exercise: a Ukrainian word and the German one with gaps instead of some letters
		Exercise.MISSING_LETTERS: _("Missing letters"),
		# Translators: The name of an exercise: a Ukrainian word is spoken, its German translation is typed
		Exercise.UK_TO_DE: _("From Ukrainian into German"),
		# Translators: The name of an exercise: a German word is played and typed
		Exercise.WORD_BY_EAR: _("Dictation, by ear"),
		# Translators: The name of an exercise: a German noun is played, it is typed with its article
		Exercise.ARTICLE_BY_EAR: _("Nouns with the article, by ear"),
		# Translators: The name of an exercise: a Ukrainian word is spoken, a German noun is typed with its article
		Exercise.ARTICLE_TRANSLATION: _("Nouns with the article, from Ukrainian"),
		# Translators: The name of an exercise: a German noun is played, its plural is typed
		Exercise.PLURAL: _("Plural of nouns"),
	}[exercise]


def getAnswerLabel(exercise: Exercise) -> str:
	"""Get the label of the answer field.

	:param exercise: the exercise
	:return: the translated label
	"""
	if exercise is Exercise.DE_TO_UK:
		# Translators: The label of the field where the Ukrainian translation of a German word is typed
		return _("&Answer in Ukrainian:")
	if exercise.withArticle:
		# Translators: The label of the field where a German noun is typed with its article
		return _("&Answer, article and noun:")
	if exercise is Exercise.MISSING_LETTERS:
		# Translators: The label of the field where a German word shown with gaps is typed
		return _("&Answer, the whole word:")
	if exercise is Exercise.PLURAL:
		# Translators: The label of the field where the plural of a German noun is typed
		return _("&Answer in the plural:")
	# Translators: The label of the field where a German word is typed
	return _("&Answer in German:")


def getIntroduction(exercise: Exercise, count: int) -> str:
	"""Get the message spoken once, when the training starts.

	:param exercise: the exercise
	:param count: the number of words in the session
	:return: the translated message
	"""
	# Translators: The number of words in the training, spoken when it starts
	words = ngettext("{count} word.", "{count} words.", count).format(count=count)
	# Translators: The main keys of the training window, spoken once when the training starts
	keys = _("Enter checks the answer, F2 repeats the question, F4 gives a hint, Escape closes the window.")
	return f"{words} {keys}"


def getQuestion(session: Session) -> Message:
	"""Get the current question, it never contains the answer.

	:param session: the training session
	:return: the text shown in the window and on a braille display, and what is spoken:
		without the German word that is played after it
	"""
	word, exercise = session.word, session.exercise
	if exercise is Exercise.DE_TO_UK:
		return Message("", word.de)
	if exercise is Exercise.WORD_BY_EAR:
		# Translators: The question of the exercise in which a German word is only played
		return Message("", _("Listen and type the word."))
	if exercise is Exercise.ARTICLE_BY_EAR:
		# Translators: The question of the exercise in which a German noun is only played
		return Message("", _("Listen and type the noun with its article."))
	translation = f"{word.uk[0]} ({word.hint})" if word.hint else word.uk[0]
	if exercise is Exercise.MISSING_LETTERS:
		spelled = spell(session.wordWithGaps)
		return Message(f"{translation}. {spelled.speech}", f"{translation}. {spelled.braille}")
	if exercise is Exercise.PLURAL:
		return Message(f"{translation}.", f"{translation}. {word.full}")
	return Message(translation, translation)


def getLetterName(letter: str) -> str:
	"""Name a letter that a Ukrainian voice may skip or read as another one.

	:param letter: a letter
	:return: its translated name or the letter itself
	"""
	names = {
		# Translators: The name of the German letter ä
		"ä": _("a umlaut"),
		# Translators: The name of the German letter ö
		"ö": _("o umlaut"),
		# Translators: The name of the German letter ü
		"ü": _("u umlaut"),
		# Translators: The name of the German letter ß
		"ß": _("eszett"),
		# Translators: A letter that is not shown in a German word, spoken when the word is spelled
		GAP: _("gap"),
		# Translators: The name of the space character in the explanation of a mistake
		" ": _("space"),
		# Translators: The name of the hyphen character in the explanation of a mistake
		"-": _("hyphen"),
		# Translators: The name of the apostrophe character in the explanation of a mistake
		"’": _("apostrophe"),
	}
	return names.get(letter, letter)


def _showLetter(letter: str) -> str:
	return letter if letter.strip() else getLetterName(letter)


def spell(text: str) -> Message:
	"""Spell a text.

	:param text: the text
	:return: the names of its letters for speech, the text itself for braille
	"""
	names: list[str] = []
	for letter in text:
		name = getLetterName(letter.lower())
		# Translators: A capital letter in a spelled word
		names.append(_("capital {letter}").format(letter=name) if letter.isupper() else name)
	return Message(", ".join(names), text)


def getHint(exercise: Exercise, revealed: str, isWhole: bool) -> Message:
	"""Get the message with a hint.

	:param exercise: the exercise
	:param revealed: the revealed beginning of the answer
	:param isWhole: whether it is the whole answer
	:return: the message
	"""
	if isWhole:
		# Translators: A hint that reveals the whole answer
		template = _("The whole answer: {text}")
	elif exercise is Exercise.MISSING_LETTERS:
		# Translators: A hint, {text} is the German word in which one more gap is filled
		template = _("One more gap is filled: {text}")
	else:
		# Translators: A hint, {text} is the beginning of the answer
		template = _("Begins with: {text}")
	return Message(template.format(text=spell(revealed).speech), template.format(text=revealed))


def _explainEdit(edit: Edit, name: Callable[[str], str]) -> str:
	if edit.flaw is Flaw.SWAPPED:
		# Translators: A mistake in a word: two letters are typed in the wrong order. {first} and {second}
		# are the letters in the right order, {position} is the number of the first one in the word
		return _("Swapped letters: {first}, {second} are needed from letter {position}.").format(
			first=name(edit.expected[0]),
			second=name(edit.expected[1]),
			position=edit.position,
		)
	template = {
		# Translators: A mistake in a word: an ordinary letter is typed instead of a letter with an umlaut
		Flaw.UMLAUT: _("Forgotten umlaut: {expected} instead of {typed}, letter {position}."),
		# Translators: A mistake in a word: a letter is not typed
		Flaw.MISSING: _("Missing letter: {expected}, letter {position}."),
		# Translators: A mistake in a word: an unneeded letter is typed
		Flaw.EXTRA: _("Extra letter: {typed}, letter {position}."),
		# Translators: A mistake in a word: another letter is typed
		Flaw.DIFFERENT: _("Wrong letter: {expected} is needed instead of {typed}, letter {position}."),
		# Translators: A mistake in a Ukrainian word: a Latin letter is typed, it may look the same, e.g. i
		Flaw.LATIN: _("Latin keyboard layout: letter {position} must be the Ukrainian {expected}."),
		# Translators: A mistake in a German word: a Cyrillic letter is typed, it may look the same, e.g. a
		Flaw.CYRILLIC: _("Cyrillic keyboard layout: letter {position} must be the German {expected}."),
		# Translators: A mistake: the article and the noun are typed as one word, e.g. "derArzt"
		Flaw.SPACE: _("The space between the article and the noun is missing."),
	}[edit.flaw]
	return template.format(expected=name(edit.expected), typed=name(edit.typed), position=edit.position)


def _explainArticle(article: ArticleMatch) -> str:
	right = " / ".join(article.expected)
	if article.flaw is ArticleFlaw.MISSING:
		# Translators: A mistake: the noun is typed without its article
		return _("The article is missing: {right}.").format(right=right)
	# Translators: A mistake: the noun is typed with a wrong article
	return _("Wrong article: {right} is needed instead of {typed}.").format(right=right, typed=article.typed)


def getRightAnswer(exercise: Exercise, word: Word) -> str:
	"""Get the right answer told to the user.

	:param exercise: the exercise
	:param word: the word in question
	:return: all main translations or the German word with its article
	"""
	if exercise is Exercise.DE_TO_UK:
		return ", ".join(word.uk)
	return word.fullPlural if exercise is Exercise.PLURAL else word.full


def _getVerdict(outcome: Outcome) -> str:
	if outcome.typedRight:
		# Translators: The answer is right
		return _("Right.")
	if len(outcome.marks) > 1 and not outcome.isEmpty:
		if outcome.match.right:
			# Translators: The result when a noun is typed with its article
			return _("The word is right, the article is not.")
		if outcome.article is not None and outcome.article.right:
			# Translators: The result when a noun is typed with its article
			return _("The article is right, the word is not.")
	# Translators: The answer is wrong
	return _("Wrong.")


def _explainRevealed(exercise: Exercise, outcome: Outcome) -> str:
	if exercise.withArticle and Skill.DICTATION not in outcome.revealed:
		# Translators: Told when the noun is typed with its article after a hint with the article
		return _("But the hint told the article, so the word will come back once more.")
	# Translators: Told after a right answer when the user has revealed all its letters with hints
	return _("But the hints told the whole answer, so the word will come back once more.")


def getFeedback(exercise: Exercise, outcome: Outcome, isAnswerPlayed: bool) -> Message:
	"""Explain the result of an answer.

	:param exercise: the exercise
	:param outcome: the result
	:param isAnswerPlayed: whether the German answer is played after the message, so it is not spoken in it
	:return: the message
	"""
	word, match, article = outcome.word, outcome.match, outcome.article
	rightAnswer = getRightAnswer(exercise, word)
	# Translators: The right answer after a mistake; the answer itself follows
	rightLabel = _("The right answer:")
	if outcome.isEmpty:
		speech = rightLabel if isAnswerPlayed else f"{rightLabel} {rightAnswer}"
		return Message(speech, f"{rightLabel} {rightAnswer}")

	def build(name: Callable[[str], str], withAnswer: bool) -> str:
		parts = [_getVerdict(outcome)]
		if outcome.revealed:
			parts.append(_explainRevealed(exercise, outcome))
		if match.capitalMissing:
			# Translators: A remark to a right answer typed without the capital letter
			parts.append(_("But German nouns begin with a capital letter."))
		if match.edits and match.expected != exercise.getAnswer(word):
			# Translators: Precedes the mistakes in one of several accepted words
			parts.append(_("It seems you mean {word}.").format(word=match.expected))
		if article is not None and not article.right and (exercise.withArticle or article.typed):
			parts.append(_explainArticle(article))
		parts += [_explainEdit(edit, name) for edit in match.edits]
		# The answer is the last part: it may be played instead of being spoken
		if match.right and exercise.withSynonyms and match.expected != word.de:
			# Translators: A remark when a synonym of the word being learned is typed; the word itself follows
			parts += [_("It is a synonym, the word being learned:"), rightAnswer if withAnswer else ""]
		elif not outcome.typedRight:
			parts += [rightLabel, rightAnswer if withAnswer else ""]
		return " ".join(part for part in parts if part)

	return Message(build(getLetterName, not isAnswerPlayed), build(_showLetter, withAnswer=True))


def getSessionProgress(session: Session) -> str:
	"""Tell how the session goes.

	:param session: the training session
	:return: the translated message
	"""
	# Translators: The progress of the training
	return _("Words left: {remaining}. Right: {right}. Mistakes: {mistakes}.").format(
		remaining=session.remaining,
		right=session.rightCount,
		mistakes=session.mistakeCount,
	)


def getSummary(session: Session) -> str:
	"""Summarize the finished session.

	:param session: the training session
	:return: the translated text
	"""
	# Translators: The result of the finished training
	return _("The training is finished. Right at once: {right}. Mistakes: {mistakes}.").format(
		right=session.rightCount,
		mistakes=session.mistakeCount,
	)


def getHardWords(session: Session) -> list[str]:
	"""Describe the words with mistakes.

	:param session: the training session
	:return: the hardest words first
	"""

	def describe(word: Word, count: int) -> str:
		# Translators: A word in the list of hard words, e.g. "der Arzt - doctor, 2 mistakes"
		text = ngettext("{german} - {word}, {count} mistake", "{german} - {word}, {count} mistakes", count)
		return text.format(german=word.full, word=word.uk[0], count=count)

	return [describe(word, count) for word, count in session.hardWords]
