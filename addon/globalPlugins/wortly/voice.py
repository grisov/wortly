# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""German voices of Windows (SAPI) that render words in memory, apart from the synthesizer of NVDA."""

from collections.abc import Iterator
from typing import Any, NamedTuple, cast

import comtypes.client
from comtypes import COMError
from logHandler import log

from .recordings import Wave

# The voices of SAPI and the voices of the Windows settings, SAPI can use both
VOICE_CATEGORIES = (
	r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices",
	r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices",
)
# The language identifier of German (Germany)
GERMAN_VOICES = "Language=407"
# SpeechAudioFormatType.SAFT22kHz16BitMono
AUDIO_FORMAT = 22
SAMPLE_RATE = 22050
# SpeechVoiceSpeakFlags.SVSFIsNotXML
SPEAK_PLAIN_TEXT = 16


class Voice(NamedTuple):
	"""A voice installed in Windows."""

	id: str
	name: str


def _createObject(name: str) -> Any:
	# Late binding: the generated wrappers of SAPI are a private part of NVDA
	return cast(Any, comtypes.client).CreateObject(name, dynamic=True)


def _iterVoices() -> Iterator[tuple[Voice, Any]]:
	"""All German voices with their SAPI objects. A voice with damaged registry data is skipped."""
	for categoryId in VOICE_CATEGORIES:
		try:
			category = _createObject("SAPI.SpObjectTokenCategory")
			category.SetId(categoryId, False)
			tokens = category.EnumerateTokens(GERMAN_VOICES)
			count: int = tokens.Count
		except (COMError, OSError):
			log.debugWarning(f"Unable to list the voices of {categoryId}", exc_info=True)
			continue
		for index in range(count):
			try:
				token = tokens.Item(index)
				voice = Voice(token.Id, token.GetDescription())
			except (COMError, OSError):
				log.warning(f"A voice of {categoryId} is skipped", exc_info=True)
				continue
			yield voice, token


def getGermanVoices() -> list[Voice]:
	"""List the installed German voices.

	:return: the voices, empty if there are none
	"""
	return [voice for voice, _token in _iterVoices()]


class VoiceRenderer:
	"""Renders German texts. It must be created, used and released in the same thread with COM initialized."""

	def __init__(self) -> None:
		"""No voice is loaded until the first text."""
		super().__init__()
		self._voice: Any = None
		self._voiceId: str | None = None

	def render(self, text: str, voiceId: str) -> Wave | None:
		"""Speak a text into memory.

		:param text: the German text
		:param voiceId: the identifier of the preferred voice, the first German voice is used without it
		:return: the audio, None if there is no German voice
		:raises COMError: if the voice fails
		"""
		if self._voice is None or self._voiceId != voiceId:
			self._voice = None
			voices = list(_iterVoices())
			if not voices:
				return None
			token = next((token for item, token in voices if item.id == voiceId), voices[0][1])
			voice = _createObject("SAPI.SpVoice")
			voice.Voice = token
			self._voice, self._voiceId = voice, voiceId
		stream = _createObject("SAPI.SpMemoryStream")
		stream.Format.Type = AUDIO_FORMAT
		self._voice.AudioOutputStream = stream
		self._voice.Speak(text, SPEAK_PLAIN_TEXT)
		data = bytes(stream.GetData() or ())
		return Wave(data, channels=1, rate=SAMPLE_RATE) if data else None
