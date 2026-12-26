# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Presents messages in speech and braille and plays German words, one at a time."""

import random
from collections.abc import Callable

import api
import braille
import speech
import synthDriverHandler
from logHandler import log
from speech.commands import CallbackCommand, LangChangeCommand, RateCommand, SpeechCommand

from .audio import GermanAudio
from .configuration import ALTERNATE_VOICES, getOption, getRecordingsFolder
from .messages import Message
from .recordings import RecordingKind, RecordingVoice, findRecordings
from .tempo import SLOW_TEMPO


def _reportsReachedCallbacks() -> bool:
	"""Whether NVDA is speaking now and its synthesizer tells when a text is finished.
	E.g. the synthesizer "No speech" does not, and nothing is spoken in the speech mode "on-demand".
	"""
	synth = synthDriverHandler.getSynth()
	if synth is None or speech.getState().speechMode != speech.SpeechMode.talk:
		return False
	return synthDriverHandler.synthIndexReached in synth.supportedNotifications


class Speaker:
	"""Speaks and plays for one window. A new message stops the audio of the previous one."""

	def __init__(self, audio: GermanAudio, lastVoices: dict[tuple[str, str], RecordingVoice]) -> None:
		"""Prepare the speaker, nothing is spoken.

		:param audio: the player of German words
		:param lastVoices: the voice that said each word last time, by the set and the word; updated by the speaker
		"""
		super().__init__()
		self._audio = audio
		self._isClosed = False
		# The number of the last message: the audio waiting for the end of an older one is not played
		self._messageNumber = 0
		self._lastVoices = lastVoices
		# The current voice when the voices take turns
		self._turn = random.choice(list(RecordingVoice))
		# The text played last at the usual tempo by pronounce(), if nothing else was spoken or played after it
		self._pronounced: tuple[str, str, str] | None = None

	def interrupt(self) -> None:
		"""Stop the message being spoken together with the audio that is played or waits for its end."""
		self.stopAudio()
		speech.cancelSpeech()

	def stopAudio(self) -> None:
		"""Stop the audio that is played or waits for the end of a message, but not the speech."""
		self._messageNumber += 1
		self._pronounced = None
		self._audio.stop()

	def close(self) -> None:
		"""Stop the audio, the window is closed."""
		self._isClosed = True
		self._audio.stop()

	def changeVoice(self, setId: str, wordId: str) -> None:
		"""Choose the voice for a word: not the one that said this word last time,
		and for a word that was not played yet not the one of the previous word.

		:param setId: the word set
		:param wordId: the word
		"""
		key = setId, wordId
		self._turn = self._lastVoices.get(key, self._turn).other
		self._lastVoices[key] = self._turn

	def refreshBraille(self) -> None:
		"""Show the new label of the focused field on a braille display. NVDA does not notice that it has changed."""
		focus = api.getFocusObject()
		if braille.handler is not None and focus is not None:
			focus.invalidateCache()
			braille.handler.handleGainFocus(focus)

	def say(self, message: Message | str, then: Callable[[], None] | None = None) -> None:
		"""Present a message in speech and braille.

		:param message: the message, its speech may be empty
		:param then: called when the message is spoken to the end, not called if it is interrupted
		"""
		if isinstance(message, str):
			message = Message(message, message)
		self.stopAudio()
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

	def pronounce(
		self,
		setId: str,
		wordId: str,
		kind: RecordingKind | None,
		text: str,
		isVoiceChanging: bool = False,
	) -> None:
		"""Play a German text because the user asks for it: when asked again, slowly, and then as usual again.

		:param setId: the word set
		:param wordId: the word
		:param kind: which recordings contain the text, None if it is never recorded
		:param text: the text for the German voice
		:param isVoiceChanging: whether to change the voice first; the slow pronunciation has the same voice
		"""
		key = setId, wordId, text
		isSlow = self._pronounced == key
		self.interrupt()
		if isVoiceChanging and not isSlow:
			self.changeVoice(setId, wordId)
		self.play(setId, wordId, kind, text, isSlow)
		if not isSlow:
			self._pronounced = key

	def play(
		self,
		setId: str,
		wordId: str,
		kind: RecordingKind | None,
		text: str,
		isSlow: bool = False,
	) -> None:
		"""Play a German text about a word.

		:param setId: the word set
		:param wordId: the word
		:param kind: which recordings contain the text, None if it is never recorded
		:param text: the text for the German voice
		:param isSlow: whether to play slowly
		"""
		chosen: str = getOption("recordingVoice")
		voice = self._turn if chosen == ALTERNATE_VOICES else RecordingVoice(chosen)
		try:
			folder = getRecordingsFolder()
			files = findRecordings(folder, setId, wordId, kind, voice) if kind else []
		except (OSError, ValueError):
			log.warning("The recordings are not used", exc_info=True)
			files = []

		def speakWithNvda() -> None:
			if self._isClosed:
				return
			sequence: list[SpeechCommand | str] = [LangChangeCommand("de"), text, LangChangeCommand(None)]
			if isSlow:
				sequence = [RateCommand(multiplier=SLOW_TEMPO), *sequence, RateCommand()]
			speech.speak(sequence)

		self._audio.play(files, text, getOption("voice"), isSlow, speakWithNvda)
