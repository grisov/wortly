# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The Christmas greeting in German, a small surprise before the add-on is opened for the first time."""

import time
import wave
from collections.abc import Callable
from pathlib import Path
from typing import Any

import nvwave
import wx
from logHandler import log

from ..storage import TimeFile, canSaveFiles

# Not in every package of the add-on: without the file there is no greeting
GREETING_FILE = Path(__file__).parent / "greeting.wav"
# The time when the greeting was played, in the folder of the add-on
STATE_FILE = "greeting.json"
# The silence after the greeting, in milliseconds
PAUSE = 1000


class Greeting:
	"""Plays the greeting once and never again."""

	def __init__(self, folder: Path) -> None:
		"""Nothing is played yet.

		:param folder: the folder of the add-on in the user configuration of NVDA
		"""
		super().__init__()
		self._file = TimeFile(folder / STATE_FILE)
		# Also remembered here, because the file can't always be written
		self._isPlayed = False
		self._player: nvwave.WavePlayer | None = None
		# wx.CallLater, a generic class only in the newer wxPython
		self._timer: Any = None

	@property
	def isPlaying(self) -> bool:
		"""Whether the greeting is played or the pause after it lasts."""
		return self._timer is not None

	def play(self, onFinished: Callable[[], None]) -> bool:
		"""Play the greeting in the background if it has never been played.

		:param onFinished: called after the greeting and the pause, but not if the greeting is stopped
		:return: whether the greeting is played, otherwise onFinished is not called
		"""
		if self._isPlayed or self._file.read() is not None or not GREETING_FILE.is_file():
			return False
		try:
			with wave.open(str(GREETING_FILE), "rb") as reader:
				duration = reader.getnframes() * 1000 // reader.getframerate()
			nvwave.playWaveFile(str(GREETING_FILE))
		except (OSError, EOFError, wave.Error) as error:
			log.warning(f"Unable to play the greeting of Wortly: {error}")
			return False
		self._player = nvwave.fileWavePlayer
		if self._player is None:
			# NVDA or another add-on does not let sounds be played now
			return False
		self._isPlayed = True
		if canSaveFiles():
			self._file.write(time.time())

		def finish() -> None:
			self.stop()
			onFinished()

		self._timer = wx.CallLater(duration + PAUSE, finish)
		return True

	def stop(self) -> None:
		"""Stop the greeting: the user goes on. The other sounds of NVDA are not touched."""
		timer, self._timer = self._timer, None
		player, self._player = self._player, None
		if timer is not None:
			timer.Stop()
		if player is not None:
			try:
				player.stop()
			except OSError as error:
				# E.g. the audio device is disconnected
				log.warning(f"Unable to stop the greeting of Wortly: {error}")
