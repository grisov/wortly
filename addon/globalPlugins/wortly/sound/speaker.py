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

from ..configuration import ALTERNATE_VOICES, getOption, getRecordingsFolder
from ..learning.letters import Message, splitByAlphabet
from ..learning.pronunciation import Pronunciation
from .audio import GermanAudio
from .recordings import RecordingVoice, findRecordings
from .tempo import SLOW_TEMPO


def _reportsReachedCallbacks() -> bool:
	"""Whether NVDA is speaking now and its synthesizer tells when a text is finished.
	E.g. the synthesizer "No speech" does not, and nothing is spoken in the speech mode "on-demand".
	"""
	synth = synthDriverHandler.getSynth()
	if synth is None or speech.getState().speechMode != speech.SpeechMode.talk:
		return False
	return synthDriverHandler.synthIndexReached in synth.supportedNotifications


def _canSpeak(language: str) -> bool:
	"""Whether the synthesizer of NVDA has a voice in a language."""
	synth = synthDriverHandler.getSynth()
	try:
		return synth is not None and synth.languageIsSupported(language)
	except NotImplementedError:
		# The driver does not tell its voices
		return False


def _tellLanguage(text: str, language: str) -> list[SpeechCommand | str]:
	"""Tell NVDA in which language the Cyrillic parts of a text are, if its voice is in another one.

	The texts of the add-on may be e.g. in English and the translations in Ukrainian. Where both are Cyrillic,
	they are always in the same language, so the alphabet is enough to recognize the translations.
	The voice does not change if the automatic language switching of NVDA is off. If the synthesizer does not know
	the language, it is not told: NVDA would say before the translations that it is not supported.

	:param text: the text
	:param language: the language of the translations
	:return: what is spoken
	"""
	parts = splitByAlphabet(text)
	hasTranslation = any(isCyrillic for _part, isCyrillic in parts)
	isVoiceSuitable = speech.getCurrentLanguage().split("_")[0] == language
	if not hasTranslation or isVoiceSuitable or not _canSpeak(language):
		return [text]
	sequence: list[SpeechCommand | str] = []
	for part, isCyrillic in parts:
		sequence += [LangChangeCommand(language if isCyrillic else None), part]
	return [*sequence, LangChangeCommand(None)]


class Speaker:
	"""Speaks and plays for one window. A new message stops the audio of the previous one."""

	def __init__(
		self,
		audio: GermanAudio,
		lastVoices: dict[tuple[str, str], RecordingVoice],
		translationLanguage: str,
	) -> None:
		"""Prepare the speaker, nothing is spoken.

		:param audio: the player of German words
		:param lastVoices: the voice that said each word last time, by the set and the word; updated by the speaker
		:param translationLanguage: the language into which the words are translated
		"""
		super().__init__()
		self._audio = audio
		self._isClosed = False
		# The number of the last message: the audio waiting for the end of an older one is not played
		self._messageNumber = 0
		self._lastVoices = lastVoices
		self._translationLanguage = translationLanguage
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
		sequence = _tellLanguage(message.speech, self._translationLanguage)
		if then is None:
			speech.speak(sequence)
		elif message.speech and _reportsReachedCallbacks():
			speech.speak([*sequence, CallbackCommand(onSpoken, name="wortly")])
		else:
			if message.speech:
				speech.speak(sequence)
			onSpoken()

	def pronounce(
		self,
		setId: str,
		wordId: str,
		sound: Pronunciation,
		isVoiceChanging: bool = False,
	) -> None:
		"""Play a German text because the user asks for it: when asked again, slowly, and then as usual again.

		:param setId: the word set
		:param wordId: the word
		:param sound: what is played
		:param isVoiceChanging: whether to change the voice first; the slow pronunciation has the same voice
		"""
		key = setId, wordId, sound.text
		isSlow = self._pronounced == key
		self.interrupt()
		if isVoiceChanging and not isSlow:
			self.changeVoice(setId, wordId)
		self.play(setId, wordId, sound, isSlow)
		if not isSlow:
			self._pronounced = key

	def play(
		self,
		setId: str,
		wordId: str,
		sound: Pronunciation,
		isSlow: bool = False,
	) -> None:
		"""Play a German text about a word.

		:param setId: the word set
		:param wordId: the word
		:param sound: what is played
		:param isSlow: whether to play slowly
		"""
		chosen: str = getOption("recordingVoice")
		voice = self._turn if chosen == ALTERNATE_VOICES else RecordingVoice(chosen)
		try:
			folder = getRecordingsFolder()
			files = findRecordings(folder, setId, wordId, sound.kind, voice, sound.text) if sound.kind else []
		except (OSError, ValueError):
			log.warning("The recordings are not used", exc_info=True)
			files = []

		def speakWithNvda() -> None:
			if self._isClosed:
				return
			sequence: list[SpeechCommand | str] = [
				LangChangeCommand("de"),
				sound.text,
				LangChangeCommand(None),
			]
			if isSlow:
				sequence = [RateCommand(multiplier=SLOW_TEMPO), *sequence, RateCommand()]
			speech.speak(sequence)

		self._audio.play(files, sound.text, getOption("voice"), isSlow, speakWithNvda)
