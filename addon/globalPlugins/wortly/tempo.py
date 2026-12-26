# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Slow playback without a change of the pitch, by the library Sonic that NVDA uses for its synthesizers."""

import ctypes
import importlib
from typing import Any

from .recordings import SAMPLE_WIDTH, Wave

# The tempo of the slow pronunciation, 1 is the usual one
SLOW_TEMPO = 0.65


def slowDown(audio: Wave) -> Wave:
	"""Make the audio slower.

	:param audio: the audio
	:return: the longer audio of the same format
	:raises Exception: if this version of NVDA has no suitable library
	"""
	sonic: Any = importlib.import_module("synthDrivers._sonic")
	sonic.initialize()
	stream = sonic.SonicStream(audio.rate, audio.channels)
	stream.speed = SLOW_TEMPO
	count = len(audio.data) // SAMPLE_WIDTH
	samples = (ctypes.c_short * count).from_buffer_copy(audio.data)
	stream.writeShort(samples, count // audio.channels)
	stream.flush()
	return Wave(bytes(stream.readShort()), audio.channels, audio.rate)
