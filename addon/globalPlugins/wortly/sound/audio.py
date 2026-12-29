# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Playback of German words in a separate thread: recordings first, then a German voice of Windows."""

import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from queue import SimpleQueue

import comtypes
import nvwave
import queueHandler
from logHandler import log
from speech.extensions import pre_speechCanceled

from ..configuration import getNvdaConfig
from .recordings import SAMPLE_WIDTH, Wave, readWave
from .tempo import slowDown
from .voice import VoiceRenderer

# The audio is sent to the device in parts of this duration, so it can be stopped at any time
CHUNK_SECONDS = 0.1
# How long to wait for the thread when the add-on is terminated, in seconds
STOP_TIMEOUT = 2


@dataclass(frozen=True)
class _Request:
	number: int
	files: Sequence[Path]
	text: str
	voiceId: str
	# The NVDA output device
	device: str
	isSlow: bool
	onUnavailable: Callable[[], None]


def _readRecording(file: Path) -> Wave:
	"""Read a recording in any supported format.

	:raises OSError: if the file can't be read
	:raises ValueError: if the format is not supported
	"""
	if file.suffix.lower() != ".mp3":
		return readWave(file)
	# Only here: it is not needed for WAV files and can't be imported without the real comtypes
	from .mp3 import readMp3

	return readMp3(file)


class GermanAudio:
	"""Plays German words. The public methods are called in the main thread and never wait for the playback.

	The playback stops when NVDA cancels speech, e.g. when a key is pressed.
	"""

	def __init__(self) -> None:
		"""Start the playback thread."""
		super().__init__()
		self._requests: SimpleQueue[_Request | None] = SimpleQueue()
		# The number of the last request, changed only in the main thread; older requests are stopped
		self._number = 0
		# Created and replaced in the playback thread
		self._player: nvwave.WavePlayer | None = None
		self._playerKey: tuple[int, int, str] | None = None
		self._thread = threading.Thread(target=self._run, name="wortly.audio", daemon=True)
		self._thread.start()
		# Unlike speechCanceled, it is notified even if NVDA itself is not speaking
		pre_speechCanceled.register(self.stop)

	def play(
		self,
		files: Sequence[Path],
		text: str,
		voiceId: str,
		isSlow: bool,
		onUnavailable: Callable[[], None],
	) -> None:
		"""Play a word instead of the previous one.

		:param files: the recordings, the first one that can be read is played
		:param text: the text for the German voice, if there is no suitable recording
		:param voiceId: the identifier of the preferred German voice
		:param isSlow: whether to play slowly
		:param onUnavailable: called in the main thread if neither a recording nor a voice can be used
		"""
		self.stop()
		device: str = getNvdaConfig("audio")["outputDevice"]
		self._requests.put(_Request(self._number, files, text, voiceId, device, isSlow, onUnavailable))

	def stop(self) -> None:
		"""Stop the playback."""
		self._number += 1
		player = self._player
		if player is not None:
			try:
				player.stop()
			except OSError as error:
				# E.g. the audio device is disconnected. The training goes on without the sound.
				log.warning(f"Unable to stop the audio: {error}")

	def terminate(self) -> None:
		"""Stop the playback and the thread."""
		pre_speechCanceled.unregister(self.stop)
		self.stop()
		self._requests.put(None)
		self._thread.join(STOP_TIMEOUT)
		if self._thread.is_alive():
			log.warning("The playback thread of Wortly is still running")

	def _run(self) -> None:
		"""Handle the requests until the add-on is terminated."""
		comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
		try:
			self._handleRequests()
		finally:
			self._player = None
			comtypes.CoUninitialize()

	def _handleRequests(self) -> None:
		# The renderer is released with this method, before COM is uninitialized
		renderer = VoiceRenderer()
		while (request := self._requests.get()) is not None:
			if request.number != self._number:
				continue
			try:
				audio = self._getAudio(request, renderer)
			except Exception:
				log.error(f"Unable to render {request.text!r} with a German voice", exc_info=True)
				audio = None
			if audio is None:
				queueHandler.queueFunction(queueHandler.eventQueue, self._reportUnavailable, request)
				continue
			if request.isSlow:
				try:
					audio = slowDown(audio)
				except Exception:
					# The library is a private part of NVDA. The usual tempo is better than silence.
					log.error("Unable to play slowly", exc_info=True)
			try:
				self._playWave(audio, request)
			except Exception:
				# Not an error: e.g. the audio device is disconnected
				log.warning(f"Unable to play {request.text!r}", exc_info=True)
				# The next word gets a new player
				self._player = None

	def _reportUnavailable(self, request: _Request) -> None:
		if request.number == self._number:
			request.onUnavailable()

	@staticmethod
	def _getAudio(request: _Request, renderer: VoiceRenderer) -> Wave | None:
		for file in request.files:
			try:
				return _readRecording(file)
			except (OSError, ValueError):
				log.warning(f"The recording {file} is skipped", exc_info=True)
		return renderer.render(request.text, request.voiceId)

	def _playWave(self, audio: Wave, request: _Request) -> None:
		key = audio.channels, audio.rate, request.device
		if self._player is None or self._playerKey != key:
			self._player = nvwave.WavePlayer(
				channels=audio.channels,
				samplesPerSec=audio.rate,
				bitsPerSample=SAMPLE_WIDTH * 8,
				outputDevice=request.device,
			)
			self._playerKey = key
		player = self._player
		frameSize = audio.channels * SAMPLE_WIDTH
		chunkSize = int(audio.rate * CHUNK_SECONDS) * frameSize
		for start in range(0, len(audio.data), chunkSize):
			if request.number != self._number:
				break
			player.feed(audio.data[start : start + chunkSize])
		if request.number != self._number:
			# A part may have been sent just after the playback was stopped in the main thread
			player.stop()
		else:
			player.idle()
