# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Speaks the questions, checks the answers and plays the words; the training window only passes the actions."""

import random
from collections.abc import Callable
from typing import Protocol

import addonHandler
import braille
import core
import speech
import synthDriverHandler
from logHandler import log
from speech.commands import CallbackCommand, LangChangeCommand

from .audio import GermanAudio
from .configuration import ALTERNATE_VOICES, getOption, getRecordingsFolder
from .exercises import Exercise
from .messages import (
	Message,
	getFeedback,
	getHint,
	getIntroduction,
	getQuestion,
	getSessionProgress,
	spell,
)
from .recordings import RecordingKind, RecordingVoice, findRecordings
from .repetition import Progress
from .session import Session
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

	def showQuestion(self, question: str) -> None:
		"""Show a new question and clear the answer and the result."""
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


def _reportsReachedCallbacks() -> bool:
	"""Whether NVDA is speaking now and its synthesizer tells when a text is finished.
	E.g. the synthesizer "No speech" does not, and nothing is spoken in the speech mode "on-demand".
	"""
	synth = synthDriverHandler.getSynth()
	if synth is None or speech.getState().speechMode != speech.SpeechMode.talk:
		return False
	return synthDriverHandler.synthIndexReached in synth.supportedNotifications


class Trainer:
	"""Conducts a training session."""

	def __init__(
		self,
		session: Session,
		view: TrainingView,
		audio: GermanAudio,
		storage: Storage,
		progress: Progress,
		lastVoices: dict[tuple[str, str], RecordingVoice],
	) -> None:
		"""Prepare the session, nothing is spoken until start().

		:param session: the training session
		:param view: the training window
		:param audio: the player of German words
		:param storage: saves the progress
		:param progress: the progress updated by the session
		:param lastVoices: the voice that said each word last time, by the set and the word; updated by the trainer
		"""
		super().__init__()
		self._session = session
		self._view = view
		self._audio = audio
		self._storage = storage
		self._progress = progress
		self._isClosed = False
		# Whether the user may act: not while the trainer waits to speak after a change of the focus
		self.isReady = False
		self._isSaveFailureTold = False
		# The number of the last message: the audio waiting for the end of an older one is not played
		self._messageNumber = 0
		self._lastVoices = lastVoices
		# The voice of the current question when the voices take turns
		self._turn = random.choice(list(RecordingVoice))
		self._changeVoice()

	def start(self) -> None:
		"""Show the first question at once and ask it after NVDA has announced the window."""
		self._view.showQuestion(getQuestion(self._session).braille)
		self._callAfterFocus(
			lambda: self._ask(getIntroduction(self._session.exercise, self._session.remaining)),
		)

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

	def _interrupt(self) -> None:
		"""Stop the message being spoken together with the audio that is played or waits for its end."""
		self._messageNumber += 1
		self._audio.stop()
		speech.cancelSpeech()

	def close(self) -> None:
		"""Stop the audio, the window is closed."""
		self._isClosed = True
		self._audio.stop()

	def proceed(self, isFocusMoving: bool = False) -> None:
		"""Check the answer or go to the next question if it is already checked.

		:param isFocusMoving: whether the focus has just moved to the answer field, so NVDA is going to announce it.
			Its announcement would be spoken over the German audio, so the trainer speaks later.
		"""
		# Before the session changes: the audio waiting for the end of the old message would play the new word
		self._interrupt()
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
			self._view.showQuestion(getQuestion(self._session).braille)
			if isFocusMoving:
				self._callAfterFocus(self._askNext)
			else:
				self._askNext()

	def _changeVoice(self) -> None:
		"""Choose the voice of a new question: not the one that said this word last time,
		and for a word that was not asked yet not the one of the previous question.
		"""
		key = self._session.setId, self._session.word.id
		self._turn = self._lastVoices.get(key, self._turn).other
		self._lastVoices[key] = self._turn

	def _askNext(self) -> None:
		self._view.setChecked(False)
		self.repeatQuestion()

	def repeatQuestion(self) -> None:
		"""Ask the current question again."""
		self._interrupt()
		self._ask()

	def pronounce(self) -> None:
		"""Play the German word, unless it gives away the answer."""
		self._interrupt()
		if self._session.outcome is not None:
			self._playAnswer()
		elif self._session.exercise.byEar:
			self._playQuestion()
		else:
			# Translators: Spoken when the user asks to pronounce the German word too early
			self._say(_("The pronunciation is available after the answer is checked."))

	def hint(self) -> None:
		"""Reveal the next letter of the answer."""
		self._interrupt()
		if self._session.outcome is None:
			self._say(getHint(self._session.exercise, *self._session.hint()))
		else:
			# Translators: Spoken when the user asks for a hint after the answer is checked
			self._say(_("The answer is already checked."))

	def spellAnswer(self) -> None:
		"""Spell the right answer after it is checked."""
		self._interrupt()
		if self._session.outcome is None:
			# Translators: Spoken when the user asks to spell the right answer too early
			self._say(_("The right answer can be spelled after your answer is checked."))
			return
		question = self._session.question
		self._say(spell(question.answer if question.exercise is Exercise.DE_TO_UK else question.fullAnswer))

	def reportProgress(self) -> None:
		"""Tell how the session goes."""
		self._interrupt()
		self._say(getSessionProgress(self._session))

	def _check(self) -> None:
		self._interrupt()
		session = self._session
		outcome = session.check(self._view.getAnswer())
		isSaved = self._storage.save(self._progress)
		self._storage.addToHistory(session.setId, outcome)
		isAnswerPlayed = session.exercise is not Exercise.DE_TO_UK
		feedback = getFeedback(outcome, isAnswerPlayed)
		if not isSaved and not self._isSaveFailureTold:
			self._isSaveFailureTold = True
			# Translators: A warning spoken once before the result of an answer
			warning = _("Attention: the progress can't be saved.")
			feedback = Message(f"{warning} {feedback.speech}", f"{warning} {feedback.braille}")
		self._view.showResult(feedback.braille)
		self._view.setChecked(True)
		self._say(feedback, self._playAnswer if isAnswerPlayed else None)

	def _ask(self, introduction: str = "") -> None:
		"""Ask the current question.

		:param introduction: the text spoken before the question
		"""
		question = getQuestion(self._session)
		message = Message(*(f"{introduction} {text}".strip() for text in question))
		self._say(message, self._playQuestion if self._session.exercise.byEar else None)

	def _say(self, message: Message | str, then: Callable[[], None] | None = None) -> None:
		"""Present a message in speech and braille.

		:param message: the message, its speech may be empty
		:param then: called when the message is spoken to the end, not called if it is interrupted
		"""
		if isinstance(message, str):
			message = Message(message, message)
		self._audio.stop()
		self._messageNumber += 1
		number = self._messageNumber

		def onSpoken() -> None:
			if then is not None and number == self._messageNumber and not self._isClosed:
				then()

		if braille.handler is not None:
			braille.handler.message(message.braille)
		if then is None:
			speech.speak([message.speech])
		elif message.speech and _reportsReachedCallbacks():
			speech.speak([message.speech, CallbackCommand(onSpoken, name="wortly")])
		else:
			if message.speech:
				speech.speak([message.speech])
			onSpoken()

	def _playQuestion(self) -> None:
		"""Play the German word of the question, the article only if it is not a part of the answer."""
		word = self._session.word
		if self._session.exercise is Exercise.PLURAL:
			self._play(RecordingKind.ARTICLE, word.full)
		else:
			self._play(RecordingKind.WORD, word.de)

	def _playAnswer(self) -> None:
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
		self._play(kind, question.fullAnswer)

	def _play(self, kind: RecordingKind | None, text: str) -> None:
		"""Play a German text about the current word.

		:param kind: which recordings contain the text, None if it is never recorded
		:param text: the text for the German voice
		"""
		word = self._session.word
		chosen: str = getOption("recordingVoice")
		voice = self._turn if chosen == ALTERNATE_VOICES else RecordingVoice(chosen)
		try:
			folder = getRecordingsFolder()
			files = findRecordings(folder, self._session.setId, word.id, kind, voice) if kind else []
		except (OSError, ValueError):
			log.warning("The recordings are not used", exc_info=True)
			files = []

		def speakWithNvda() -> None:
			if not self._isClosed:
				speech.speak([LangChangeCommand("de"), text, LangChangeCommand(None)])

		self._audio.play(files, text, getOption("voice"), speakWithNvda)
