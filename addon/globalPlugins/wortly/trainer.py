# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Speaks the questions, checks the answers and plays the words; the training window only passes the actions."""

from collections.abc import Callable
from typing import Protocol

import addonHandler
import api
import core
from logHandler import log

from .configuration import ADDON_VERSION
from .exercises import Exercise
from .messages import (
	Message,
	getAnswerLabel,
	getFeedback,
	getHint,
	getIntroduction,
	getOwnChange,
	getQuestion,
	getReport,
	getSessionProgress,
	getShortName,
	spell,
)
from .ownanswers import OwnChange
from .recordings import RecordingKind
from .repetition import Progress
from .session import Outcome, Session
from .speaker import Speaker
from .storage import Storage

try:
	addonHandler.initTranslation()
except addonHandler.AddonError:
	log.warning("Unable to init translations. This may be because the addon is running from NVDA scratchpad.")
_: Callable[[str], str]

# The time for NVDA to announce the new window or the new focus before the trainer speaks, in milliseconds
FOCUS_DELAY = 500


class TrainingView(Protocol):
	"""The training window as the trainer sees it."""

	def showQuestion(self, question: str, answerLabel: str) -> None:
		"""Show a new question with the label of the answer field and clear the answer and the result."""
		...

	def setChecked(self, isChecked: bool) -> None:
		"""Show whether the next action is checking the answer or going to the next question."""
		...

	def showResult(self, result: str) -> None:
		"""Show the result of the checked answer."""
		...

	def getAnswer(self) -> str:
		"""Get the typed answer."""
		...

	def finish(self) -> None:
		"""Close the window: there are no more words."""
		...


class Trainer:
	"""Conducts a training session."""

	def __init__(
		self,
		session: Session,
		view: TrainingView,
		speaker: Speaker,
		storage: Storage,
		progress: Progress,
		toldExercise: Exercise | None,
	) -> None:
		"""Prepare the session, nothing is spoken until start().

		:param session: the training session
		:param view: the training window
		:param speaker: speaks the messages and plays German words
		:param storage: saves the progress
		:param progress: the progress updated by the session
		:param toldExercise: the exercise named by the title of the window, None if it changes during the session
		"""
		super().__init__()
		self._session = session
		self._view = view
		self._speaker = speaker
		self._storage = storage
		self._progress = progress
		self._isClosed = False
		# Whether the user may act: not while the trainer waits to speak after a change of the focus
		self.isReady = False
		self._isSaveFailureTold = False
		# The exercise is named when it changes and when the question is repeated
		self._isExerciseChanging = toldExercise is None
		self._toldExercise = toldExercise
		self._changeVoice()

	def start(self) -> None:
		"""Show the first question at once and ask it after NVDA has announced the window."""
		self._showQuestion()
		self._callAfterFocus(lambda: self._ask(getIntroduction(self._session.remaining)))

	def _callAfterFocus(self, action: Callable[[], None]) -> None:
		"""Speak after NVDA has announced the new focus. Until then the actions of the user are ignored,
		e.g. a key pressed twice does not check the answer to a question that is not asked yet.

		:param action: the action that speaks
		"""
		self.isReady = False

		def run() -> None:
			if not self._isClosed:
				self.isReady = True
				action()

		core.callLater(FOCUS_DELAY, run)

	def close(self) -> None:
		"""Stop the audio and keep a copy of the progress, the window is closed."""
		self._isClosed = True
		self._speaker.close()
		self._storage.backUp()

	def proceed(self, isFocusMoving: bool = False) -> None:
		"""Check the answer or go to the next question if it is already checked.

		:param isFocusMoving: whether the focus has just moved to the answer field, so NVDA is going to announce it.
			Its announcement would be spoken over the German audio, so the trainer speaks later.
		"""
		# Before the session changes: the audio waiting for the end of the old message would play the new word
		self._speaker.interrupt()
		if self._session.outcome is None:
			if isFocusMoving:
				self._callAfterFocus(self._check)
			else:
				self._check()
		elif not self._session.next():
			self._view.finish()
		else:
			self._changeVoice()
			# At once, so the text typed while NVDA is announcing the focus is not erased
			self._showQuestion()
			if isFocusMoving:
				self._callAfterFocus(self._askNext)
			else:
				if self._session.exercise is not self._toldExercise:
					self._speaker.refreshBraille()
				self._askNext()

	def _changeVoice(self) -> None:
		self._speaker.changeVoice(self._session.question.setId, self._session.word.id)

	def _showQuestion(self) -> None:
		self._view.showQuestion(getQuestion(self._session).braille, getAnswerLabel(self._session.exercise))

	def _askNext(self) -> None:
		self._view.setChecked(False)
		self._speaker.interrupt()
		self._ask()

	def repeatQuestion(self) -> None:
		"""Ask the current question again, with the exercise if the title of the window does not tell it."""
		self._speaker.interrupt()
		if self._isExerciseChanging:
			self._toldExercise = None
		self._ask()

	def pronounce(self) -> None:
		"""Play the German word, unless it gives away the answer. When asked again, it is played slowly."""
		if self._session.outcome is not None:
			self._playAnswer(isAsked=True)
		elif self._session.exercise.byEar:
			self._playQuestion(isAsked=True)
		else:
			self._speaker.interrupt()
			# Translators: Spoken when the user asks to pronounce the German word too early
			self._speaker.say(_("The pronunciation is available after the answer is checked."))

	def hint(self) -> None:
		"""Reveal the next letter of the answer."""
		self._speaker.interrupt()
		if self._session.outcome is None:
			self._speaker.say(getHint(self._session.exercise, *self._session.hint()))
		else:
			# Translators: Spoken when the user asks for a hint after the answer is checked
			self._speaker.say(_("The answer is already checked."))

	def spellAnswer(self) -> None:
		"""Spell the right answer after it is checked."""
		self._speaker.interrupt()
		if self._session.outcome is None:
			# Translators: Spoken when the user asks to spell the right answer too early
			self._speaker.say(_("The right answer can be spelled after your answer is checked."))
			return
		question = self._session.question
		self._speaker.say(
			spell(question.answer if question.exercise is Exercise.DE_TO_UK else question.fullAnswer),
		)

	def reportProgress(self) -> None:
		"""Tell how the session goes."""
		self._speaker.interrupt()
		self._speaker.say(getSessionProgress(self._session))

	def _check(self) -> None:
		self._speaker.interrupt()
		session = self._session
		outcome = session.check(self._view.getAnswer())
		isSaved = self._storage.save(self._progress)
		self._storage.addToHistory(outcome)
		self._tellResult(outcome, isSaved)

	def changeOwnAnswer(self) -> None:
		"""Save the answer as a right translation, or take this back."""
		self._speaker.interrupt()
		session = self._session
		change = session.changeOwnAnswer()
		outcome = session.outcome
		text = getOwnChange(change, outcome.answer if outcome else "")
		if outcome is None or change not in (OwnChange.ADDED, OwnChange.REMOVED):
			self._speaker.say(text)
			return
		isSaved = self._storage.saveOwnAnswers(session.own)
		isSaved = self._storage.save(self._progress) and isSaved
		self._storage.addToHistory(outcome, isCorrected=True)
		self._tellResult(outcome, isSaved, text)

	def copyReport(self) -> None:
		"""Copy the word and the answer, so the user can tell the author about a mistake."""
		self._speaker.interrupt()
		outcome = self._session.outcome
		if outcome is None:
			# Translators: Spoken when the user wants to copy the word and the answer too early
			text = _("The word can be copied after the answer is checked.")
		elif api.copyToClip(getReport(self._session, outcome, ADDON_VERSION)):
			# Translators: Spoken when the word and the answer are copied to the clipboard
			text = _("The word and your answer are copied. Paste them into a letter and tell what is wrong.")
		else:
			# Translators: An error message
			text = _("The word could not be copied.")
		self._speaker.say(text)

	def _tellResult(self, outcome: Outcome, isSaved: bool, introduction: str = "") -> None:
		"""Show and speak the result of the answer.

		:param outcome: the result
		:param isSaved: whether the progress is saved
		:param introduction: the text before the result
		"""
		isAnswerPlayed = outcome.question.exercise is not Exercise.DE_TO_UK
		feedback = Message(
			*(f"{introduction} {text}".strip() for text in getFeedback(outcome, isAnswerPlayed)),
		)
		if not isSaved and not self._isSaveFailureTold:
			self._isSaveFailureTold = True
			# Translators: A warning spoken once before the result of an answer
			warning = _("Attention: the progress can't be saved.")
			feedback = Message(f"{warning} {feedback.speech}", f"{warning} {feedback.braille}")
		self._view.showResult(feedback.braille)
		self._view.setChecked(True)
		self._speaker.say(feedback, self._playAnswer if isAnswerPlayed else None)

	def _ask(self, introduction: str = "") -> None:
		"""Ask the current question.

		:param introduction: the text spoken before the question
		"""
		exercise = self._session.exercise
		if exercise is not self._toldExercise:
			self._toldExercise = exercise
			introduction = f"{introduction} {getShortName(exercise)}."
		question = getQuestion(self._session)
		message = Message(*(f"{introduction} {text}".strip() for text in question))
		self._speaker.say(message, self._playQuestion if self._session.exercise.byEar else None)

	def _playQuestion(self, isAsked: bool = False) -> None:
		"""Play the German word of the question, the article only if it is not a part of the answer."""
		word = self._session.word
		if self._session.exercise is Exercise.PLURAL:
			self._play(RecordingKind.ARTICLE, word.full, isAsked)
		else:
			self._play(RecordingKind.WORD, word.de, isAsked)

	def _playAnswer(self, isAsked: bool = False) -> None:
		"""Play the right German answer after the answer is checked."""
		question = self._session.question
		if question.exercise.tense:
			kind = None
		elif question.exercise is Exercise.VERB_FORMS:
			kind = RecordingKind.FORMS
		elif question.exercise is Exercise.PLURAL:
			kind = RecordingKind.PLURAL
		else:
			kind = RecordingKind.ARTICLE if question.word.article else RecordingKind.WORD
		self._play(kind, question.fullAnswer, isAsked)

	def _play(self, kind: RecordingKind | None, text: str, isAsked: bool) -> None:
		"""Play a German text, isAsked is whether the user asks for the pronunciation."""
		play = self._speaker.pronounce if isAsked else self._speaker.play
		play(self._session.question.setId, self._session.word.id, kind, text)
