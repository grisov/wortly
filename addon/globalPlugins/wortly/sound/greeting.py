# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The Christmas greeting in German, a small surprise when the add-on is opened for the first times."""

import wave
from pathlib import Path

import nvwave
from logHandler import log

from ..configuration import getAddonConfig, getOption

# Not in every package of the add-on: without the file there is no greeting
GREETING_FILE = Path(__file__).parent / "greeting.wav"
GREETING_COUNT = 3


class Greeting:
	"""Plays the greeting a few times and never again."""

	def __init__(self) -> None:
		"""Nothing is played yet."""
		super().__init__()
		self._player: nvwave.WavePlayer | None = None

	def play(self) -> None:
		"""Play the greeting in the background if it has not been played often enough."""
		count: int = getOption("greetingCount")
		if count >= GREETING_COUNT or not GREETING_FILE.is_file():
			return
		try:
			nvwave.playWaveFile(str(GREETING_FILE))
		except (OSError, EOFError, wave.Error) as error:
			log.warning(f"Unable to play the greeting of Wortly: {error}")
			return
		getAddonConfig()["greetingCount"] = count + 1
		self._player = nvwave.fileWavePlayer

	def stop(self) -> None:
		"""Stop the greeting: the user goes on. The other sounds of NVDA are not touched."""
		if self._player is not None:
			self._player.stop()
			self._player = None
