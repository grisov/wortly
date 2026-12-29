# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The texts told during the training. This module does not depend on NVDA."""

from collections.abc import Callable

from ..learning.answers import (
	ArticleFlaw,
	ArticleMatch,
	Edit,
	Flaw,
	PartMatch,
	SentenceMatch,
	WordMatch,
	clean,
)
from ..learning.conjugation import Part
from ..learning.exercises import Exercise, Question
from ..learning.letters import Message, getLetterName, showLetter, spell
from ..learning.ownanswers import OwnChange
from ..learning.session import Outcome, Session
from ..translation import _, ngettext

# If there are more wrong words in a sentence, only the right answer is told
MAX_WRONG_WORDS = 3


def getIntroduction(count: int) -> str:
	"""Get the message spoken once, when the training starts.

	:param count: the number of questions in the session
	:return: the translated message
	"""
	# Translators: The number of questions in the training, spoken when it starts
	questions = ngettext("{count} question.", "{count} questions.", count).format(count=count)
	# Translators: The main keys of the training window, spoken once when the training starts
	keys = _("Enter checks the answer, F2 repeats the question, F4 gives a hint, Escape closes the window.")
	return f"{questions} {keys}"


def getHint(exercise: Exercise, revealed: str, isWhole: bool) -> Message:
	"""Get the message with a hint.

	:param exercise: the exercise
	:param revealed: the revealed part of the answer
	:param isWhole: whether it is the whole answer
	:return: the message
	"""
	template = exercise.lastHintTemplate if isWhole else exercise.hintTemplate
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


def _explainArticle(article: ArticleMatch, noun: str) -> str:
	"""Explain a mistake in the article, together with its noun if it is not the one that is played."""
	right = f"{' / '.join(article.expected)} {noun}".strip()
	if article.flaw is ArticleFlaw.MISSING:
		# Translators: A mistake: the noun is typed without its article
		return _("The article is missing: {right}.").format(right=right)
	# Translators: A mistake: the noun is typed with a wrong article
	return _("Wrong article: {right} is needed instead of {typed}.").format(right=right, typed=article.typed)


def _getPartName(part: Part) -> str:
	return {
		# Translators: A part of the answer about a verb: "du" in "du gingst"
		Part.PRONOUN: _("Pronoun"),
		# Translators: A part of the answer about a verb: the form of the present, e.g. "geht"
		Part.PRESENT: _("Present"),
		# Translators: A part of the answer about a verb: the form of the preterite, e.g. "ging"
		Part.PRETERITE: _("Preterite"),
		# Translators: A part of the answer about a verb: "ist" in "ist gegangen"
		Part.AUXILIARY: _("Auxiliary verb"),
		# Translators: A part of the answer about a verb: "gegangen" in "ist gegangen"
		Part.PARTICIPLE: _("Participle"),
		# Translators: A part of the answer about a verb: "gehen" in "wird gehen"
		Part.INFINITIVE: _("Infinitive"),
	}[part]


def _explainPart(item: PartMatch, name: Callable[[str], str]) -> str:
	"""Explain what is wrong in one part of the answer about a verb."""
	if not item.typed:
		# Translators: A mistake in the answer about a verb: {part} is e.g. "Participle"
		return _("{part} is missing: {right}.").format(
			part=_getPartName(item.part),
			right=item.match.expected,
		)
	# Another auxiliary verb is a mistake in grammar, its letters do not matter
	if item.part is Part.AUXILIARY or not item.match.edits:
		# Translators: A mistake in the answer about a verb: {part} is e.g. "Auxiliary verb"
		return _("{part}: {right} is needed instead of {typed}.").format(
			part=_getPartName(item.part),
			right=item.match.expected,
			typed=item.typed,
		)
	explanation = " ".join(_explainEdit(edit, name) for edit in item.match.edits)
	return f"{_getPartName(item.part)}. {explanation}"


def _explainWord(item: WordMatch, name: Callable[[str], str]) -> str:
	"""Explain a mistake in one word of a sentence."""
	if not item.expected:
		# Translators: A mistake in a German sentence: a word that is not needed is typed
		return _("Extra word: {typed}.").format(typed=item.typed)
	if not item.typed:
		# Translators: A mistake in a German sentence: a word is not typed, {number} is its place
		return _("Word {number} is missing: {right}.").format(number=item.number, right=item.expected)
	if not item.edits:
		# Translators: A mistake in a German sentence: another word is typed, {number} is its place
		return _("Word {number}: {right} is needed instead of {typed}.").format(
			number=item.number,
			right=item.expected,
			typed=item.typed,
		)
	explanation = " ".join(_explainEdit(edit, name) for edit in item.edits)
	# Translators: Precedes the mistakes in the letters of a word in a German sentence, {number} is its place
	return f"{_('Word {number}, {right}.').format(number=item.number, right=item.expected)} {explanation}"


def _explainSentence(sentence: SentenceMatch, name: Callable[[str], str]) -> list[str]:
	if sentence.isOrderWrong:
		# Translators: A mistake in a German sentence
		return [_("All words are right, but their order is different in this sentence.")]
	if len(sentence.mistakes) > MAX_WRONG_WORDS:
		return []
	return [_explainWord(item, name) for item in sentence.mistakes]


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
	# The last mark is about the word itself
	if exercise.withArticle and not outcome.marks[-1].revealed:
		# Translators: Told when the noun is typed with its article after a hint with the article
		return _("But the hint told the article, so the word will come back.")
	# Translators: Told after a right answer when the user has revealed all its letters with hints
	return _("But the hints told the whole answer, so the word will come back.")


def getRightAnswer(question: Question, isAnswerPlayed: bool, isCorrecting: bool) -> Message:
	"""Tell the right answer after a mistake.

	:param question: the question
	:param isAnswerPlayed: whether the German answer is played after the message, so it is not spoken in it
	:param isCorrecting: whether the user is to type it now
	:return: the message
	"""
	if isCorrecting:
		label = question.exercise.correctionLabel.replace("&", "")
	else:
		# Translators: The right answer after a mistake; the answer itself follows
		label = _("The right answer:")
	text = f"{label} {question.exercise.getRightAnswer(question)}"
	return Message(label if isAnswerPlayed else text, text)


def getFeedback(
	outcome: Outcome,
	isAnswerPlayed: bool,
	isCorrecting: bool = False,
	isPostponed: bool = False,
	isRecallHinted: bool = False,
) -> Message:
	"""Explain the result of an answer.

	:param outcome: the result
	:param isAnswerPlayed: whether the German answer is played after the message, so it is not spoken in it
	:param isCorrecting: whether the user is to type the right answer now
	:param isPostponed: whether to tell that the question is put off until tomorrow
	:param isRecallHinted: whether to tell that the question is to be recalled once more without a hint
	:return: the message
	"""
	word, match, article = outcome.word, outcome.match, outcome.article
	question, exercise = outcome.question, outcome.question.exercise
	rightAnswer = exercise.getRightAnswer(question)
	rightMessage = getRightAnswer(question, isAnswerPlayed, isCorrecting)
	# Translators: Told after many mistakes in one question
	postponed = _("Enough for today: this question will come back tomorrow.") if isPostponed else ""
	if outcome.isEmpty:
		return Message(*(f"{postponed} {text}".strip() for text in rightMessage))

	isSynonym = exercise.isTranslation and exercise.isAnswerInGerman and match.expected != word.de

	def build(name: Callable[[str], str], withAnswer: bool) -> str:
		parts = [_getVerdict(outcome), postponed]
		if outcome.revealed and not isPostponed:
			parts.append(_explainRevealed(exercise, outcome))
		if isRecallHinted:
			# Translators: Told after a right answer with a hint, when the word is to be remembered after a mistake
			parts.append(_("But with a hint, so the word will come back."))
		if match.capitalMissing:
			# Translators: A remark to a right answer typed without the capital letter
			parts.append(_("But German nouns begin with a capital letter."))
		if match.edits and match.expected != question.answer:
			# Translators: Precedes the mistakes in one of several accepted words
			parts.append(_("It seems you mean {word}.").format(word=match.expected))
		if article is not None and not article.right and (exercise.withArticle or article.typed):
			parts.append(_explainArticle(article, match.expected if match.right and isSynonym else ""))
		parts += [_explainEdit(edit, name) for edit in match.edits]
		parts += [_explainPart(item, name) for item in outcome.verbParts if not item.match.right]
		if outcome.sentence is not None:
			parts += _explainSentence(outcome.sentence, name)
		# The answer is the last part: it may be played instead of being spoken
		if match.right and isSynonym and not isCorrecting:
			# Translators: A remark when a synonym of the word being learned is typed; the word itself follows
			parts += [_("It is a synonym, the word being learned:"), rightAnswer if withAnswer else ""]
		elif not outcome.typedRight:
			parts.append(rightMessage.braille if withAnswer else rightMessage.speech)
		return " ".join(part for part in parts if part)

	return Message(build(getLetterName, not isAnswerPlayed), build(showLetter, withAnswer=True))


def getOwnChange(change: OwnChange, answer: str) -> str:
	"""Tell what has happened when the user wanted the answer to be right.

	:param change: what is done
	:param answer: the typed answer
	:return: the translated message
	"""
	return {
		# Translators: Spoken when the user has marked the own translation as right, the new result follows
		OwnChange.ADDED: _("Saved as a right answer: {text}."),
		# Translators: Spoken when the user has taken back the own translation, the new result follows
		OwnChange.REMOVED: _("Not a right answer any more: {text}."),
		# Translators: Spoken when the user wants to mark the answer as right too early
		OwnChange.NOT_CHECKED: _("First check your answer."),
		# Translators: Spoken when the user wants to mark a right answer as right
		OwnChange.ALREADY_RIGHT: _("This answer is already right."),
		# Translators: Spoken when the user wants to mark a German noun without its article as right
		OwnChange.ARTICLE_MISSING: _("In this exercise only a noun with its article can be saved."),
		# Translators: Spoken when the answer can't be marked as right, F8 is a key
		OwnChange.UNSUITABLE: _(
			"Only another translation can be saved as a right answer. "
			"To report a mistake, copy the word and your answer with F8.",
		),
	}[change].format(text=clean(answer))


def getReport(session: Session, outcome: Outcome, version: str) -> str:
	"""Describe a word and the answer for a letter to the author of the add-on.

	:param session: the training session
	:param outcome: the result of the answer
	:param version: the version of the add-on
	:return: the lines of the text
	"""
	question = outcome.question
	lines = [
		f"Wortly {version}, {question.setId}, {question.word.id}",
		# Translators: A line of the copied report about a mistake in a word
		_("Word: {text}").format(text=question.word.full),
		# Translators: A line of the copied report about a mistake in a word
		_("Exercise: {text}").format(text=question.exercise.name),
		# Translators: A line of the copied report about a mistake in a word
		_("Question: {text}").format(text=session.text.braille),
		# Translators: A line of the copied report about a mistake in a word
		_("Right answer: {text}").format(text=question.exercise.getRightAnswer(question)),
		# Translators: A line of the copied report about a mistake in a word
		_("My answer: {text}").format(text=clean(outcome.answer) or "-"),
		# Translators: The last line of the copied report about a mistake in a word, the user continues it
		_("What is wrong:") + " ",
	]
	return "\r\n".join(lines)


def getSessionProgress(session: Session) -> str:
	"""Tell how the session goes.

	:param session: the training session
	:return: the translated message
	"""
	# Translators: The progress of the training
	return _("Questions left: {remaining}. Right: {right}. Mistakes: {mistakes}.").format(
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


def getLeftCount(count: int) -> str:
	"""Tell how many words wait for the next training because the length of a session is limited.

	:param count: the number of words
	:return: the translated text, empty if there are none
	"""
	if not count:
		return ""
	# Translators: Told after today's training
	template = _(
		"Words left to repeat: {count}. You can continue now or tomorrow, the longest overdue come first.",
	)
	return template.format(count=count)
