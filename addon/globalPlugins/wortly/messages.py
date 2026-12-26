# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The texts told to the user during the training and about the words."""

from collections.abc import Callable, Iterable
from datetime import date
from typing import NamedTuple

import addonHandler
from logHandler import log

from .answers import ArticleFlaw, ArticleMatch, Edit, Flaw, PartMatch, clean
from .conjugation import PERSONS, Part, Tense
from .exercises import GAP, Exercise, Question
from .ownanswers import OwnChange
from .overview import Answers, Overview, WordCount
from .repetition import INTERVALS, Progress, Skill
from .session import Outcome, Session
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
		# Translators: The name of an exercise: forms of German verbs in the present are typed
		Exercise.CONJUGATION_PRESENT: _("Conjugation of verbs, present (Präsens)"),
		# Translators: The name of an exercise: forms of German verbs in the future are typed
		Exercise.CONJUGATION_FUTURE: _("Conjugation of verbs, future (Futur I)"),
		# Translators: The name of an exercise: forms of German verbs in the perfect are typed
		Exercise.CONJUGATION_PERFECT: _("Conjugation of verbs, perfect (Perfekt)"),
		# Translators: The name of an exercise: forms of German verbs in the preterite are typed
		Exercise.CONJUGATION_PRETERITE: _("Conjugation of verbs, preterite (Präteritum)"),
		# Translators: The name of an exercise: three forms of a German verb are typed, e.g. "geht, ging, ist gegangen"
		Exercise.VERB_FORMS: _("Three forms of verbs"),
	}[exercise]


def getShortName(exercise: Exercise) -> str:
	"""Get the short name of an exercise, spoken in today's training when the exercise changes.

	:param exercise: the exercise
	:return: the translated name, it tells what to type
	"""
	if exercise.tense:
		# Translators: The short name of an exercise: a form of a German verb is typed
		return _("Conjugation")
	return {
		# Translators: The short name of an exercise: the Ukrainian translation is typed
		Exercise.DE_TO_UK: _("Into Ukrainian"),
		# Translators: The short name of an exercise: a German word shown with gaps is typed
		Exercise.MISSING_LETTERS: _("Missing letters"),
		# Translators: The short name of an exercise: the German translation is typed
		Exercise.UK_TO_DE: _("Into German"),
		# Translators: The short name of an exercise: a German word is played and typed
		Exercise.WORD_BY_EAR: _("Dictation"),
		# Translators: The short name of an exercise: a German noun is played and typed with its article
		Exercise.ARTICLE_BY_EAR: _("Dictation with the article"),
		# Translators: The short name of an exercise: the German translation is typed with its article
		Exercise.ARTICLE_TRANSLATION: _("Into German with the article"),
		# Translators: The short name of an exercise: the plural of a German noun is typed
		Exercise.PLURAL: _("Plural"),
		# Translators: The short name of an exercise: three forms of a German verb are typed
		Exercise.VERB_FORMS: _("Three forms"),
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
	if exercise is Exercise.VERB_FORMS:
		# Translators: The label of the field where the present, the preterite and the perfect of a verb are typed
		return _("&Answer, present, preterite and perfect:")
	if exercise.withVerbs:
		# Translators: The label of the field where a form of a German verb is typed
		return _("&Answer, the form of the verb:")
	# Translators: The label of the field where a German word is typed
	return _("&Answer in German:")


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
	if exercise is Exercise.VERB_FORMS:
		return Message(f"{translation}.", f"{translation}. {word.de}")
	if exercise.tense:
		return _askConjugation(translation, exercise.tense, session.question)
	return Message(translation, translation)


def _askConjugation(translation: str, tense: Tense, question: Question) -> Message:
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
	}[tense]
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
	)[question.person]
	shownPerson = PERSONS[question.person]
	return Message(
		f"{translation}. {spokenTense}, {spokenPerson}.",
		f"{translation}. {question.word.de}, {shownTense}, {shownPerson}",
	)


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


def getRightAnswer(question: Question) -> str:
	"""Get the right answer told to the user.

	:param question: the question
	:return: all main translations or the German answer with the article or the pronoun
	"""
	return ", ".join(question.word.uk) if question.exercise is Exercise.DE_TO_UK else question.fullAnswer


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


def getFeedback(outcome: Outcome, isAnswerPlayed: bool) -> Message:
	"""Explain the result of an answer.

	:param outcome: the result
	:param isAnswerPlayed: whether the German answer is played after the message, so it is not spoken in it
	:return: the message
	"""
	word, match, article = outcome.word, outcome.match, outcome.article
	question, exercise = outcome.question, outcome.question.exercise
	rightAnswer = getRightAnswer(question)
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
		if match.edits and match.expected != question.answer:
			# Translators: Precedes the mistakes in one of several accepted words
			parts.append(_("It seems you mean {word}.").format(word=match.expected))
		if article is not None and not article.right and (exercise.withArticle or article.typed):
			parts.append(_explainArticle(article))
		parts += [_explainEdit(edit, name) for edit in match.edits]
		parts += [_explainPart(item, name) for item in outcome.verbParts if not item.match.right]
		# The answer is the last part: it may be played instead of being spoken
		if match.right and exercise.withSynonyms and match.expected != word.de:
			# Translators: A remark when a synonym of the word being learned is typed; the word itself follows
			parts += [_("It is a synonym, the word being learned:"), rightAnswer if withAnswer else ""]
		elif not outcome.typedRight:
			parts += [rightLabel, rightAnswer if withAnswer else ""]
		return " ".join(part for part in parts if part)

	return Message(build(getLetterName, not isAnswerPlayed), build(_showLetter, withAnswer=True))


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
		_("Exercise: {text}").format(text=getExerciseName(question.exercise)),
		# Translators: A line of the copied report about a mistake in a word
		_("Question: {text}").format(text=getQuestion(session).braille),
		# Translators: A line of the copied report about a mistake in a word
		_("Right answer: {text}").format(text=getRightAnswer(question)),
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


def getDailyLabel(dueCount: int, newCount: int) -> str:
	"""Get the label of the button that begins today's training.

	:param dueCount: the number of words to be repeated today
	:param newCount: the number of new words
	:return: the translated label
	"""
	# Translators: The button that begins today's training: {due} is the number of words to be repeated
	return _("&Today's training, to repeat: {due}, new words: {new}").format(due=dueCount, new=newCount)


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


def getHardWords(questions: Iterable[tuple[Question, int]]) -> list[str]:
	"""Describe the words with mistakes.

	:param questions: the questions and the numbers of mistakes, the hardest first
	:return: the hardest words first
	"""

	def describe(question: Question, count: int) -> str:
		# Translators: A word in the list of hard words, e.g. "der Arzt - doctor, 2 mistakes"
		text = ngettext("{german} - {word}, {count} mistake", "{german} - {word}, {count} mistakes", count)
		german = question.fullAnswer if question.exercise.withVerbs else question.word.full
		return text.format(german=german, word=question.word.uk[0], count=count)

	return [describe(question, count) for question, count in questions]


def getWordTitle(word: Word) -> str:
	"""Get the short description of a word for a list.

	:param word: the word
	:return: the German word with its article and its main translation
	"""
	return f"{word.full} - {word.uk[0]}"


def _describeForms(word: Word) -> str:
	"""Tell about the plural of a noun or the three forms of a verb, empty for the other words."""
	if word.forms:
		# Translators: A line about a German verb, {forms} is e.g. "geht, ging, ist gegangen"
		return _("Three forms: {forms}").format(forms=Question(Exercise.VERB_FORMS, word).answer)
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
	lines.append(_("Translation: {words}").format(words=", ".join(word.uk)))
	if word.ukAlso:
		# Translators: A line about a German word with its rarer translations
		lines.append(_("Also accepted: {words}").format(words=", ".join(word.ukAlso)))
	if word.hint:
		# Translators: A line about a German word with a clarification of its meaning
		lines.append(_("Note: {text}").format(text=word.hint))
	if word.deAlso:
		# Translators: A line about a German word with its German synonyms
		lines.append(_("Synonyms: {words}").format(words=", ".join(synonym.full for synonym in word.deAlso)))
	if word.example:
		# Translators: A line with a German sentence and its translation
		template = _("Example: {german} - {translation}")
		lines.append(template.format(german=word.example["de"], translation=word.example["uk"]))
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
	for exercise in Exercise:
		if exercise is Exercise.ARTICLE_TRANSLATION:
			# It shares the progress with the other exercise with articles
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
		# Translators: The name of the progress shared by the two exercises with nouns and articles
		name = _("Nouns with the article") if exercise.withArticle else getExerciseName(exercise)
		if exercise.tense:
			# Translators: Added to the name of the exercise with the conjugation of verbs,
			# {started} is the number of persons (I, you, he...) already asked
			name += ", " + _("persons {started} of {total}").format(started=len(cards), total=len(questions))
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
