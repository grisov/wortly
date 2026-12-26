# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Common parts of the tools: the format of the recordings and their loudness."""

from math import gcd
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

# The recordings are kept in a separate folder next to the repository
ROOT = Path(__file__).resolve().parents[3] / "wortly-words"
RATE = 22050
MARGIN = 0.08  # What is kept around the word, in seconds
TAIL = 0.25  # Silence added after the word, so its quiet end is not lost, in seconds
# A complete word fades out before the end of the take, relative to the loudest 10 ms
COMPLETE_DB = -35
THRESHOLD_DB = -38  # Relative to the loudest 10 ms of the recording
TARGET_RMS_DB = -20
PEAK = 0.89


def isComplete(samples: np.ndarray, rate: int) -> bool:
	"""Whether the word is spoken to the end: sometimes the synthesizer stops in the middle of the last sound."""
	samples = samples - samples.mean()
	frame = rate // 100
	count = len(samples) // frame
	levels = np.sqrt((samples[: count * frame].reshape(count, frame) ** 2).mean(axis=1))
	return bool(levels[-3:].max() <= levels.max() * 10 ** (COMPLETE_DB / 20))


def normalize(samples: np.ndarray, rate: int) -> np.ndarray:
	"""Make mono 22050 Hz, trim the silence, level the loudness and add a short silence after the word."""
	if samples.ndim > 1:
		samples = samples.mean(axis=1)
	if rate != RATE:
		divisor = gcd(rate, RATE)
		samples = resample_poly(samples, RATE // divisor, rate // divisor)
	samples = samples - samples.mean()
	frame = RATE // 100
	count = len(samples) // frame
	levels = np.sqrt((samples[: count * frame].reshape(count, frame) ** 2).mean(axis=1))
	voiced = np.flatnonzero(levels > levels.max() * 10 ** (THRESHOLD_DB / 20))
	margin = int(MARGIN * RATE)
	samples = samples[max(0, voiced[0] * frame - margin) : (voiced[-1] + 1) * frame + margin]
	loud = levels[levels > levels.max() * 0.1]
	gain = 10 ** (TARGET_RMS_DB / 20) / np.sqrt((loud**2).mean())
	samples = samples * min(gain, PEAK / np.abs(samples).max())
	fade = np.linspace(0, 1, RATE // 200)
	samples[: len(fade)] *= fade
	samples[-len(fade) :] *= fade[::-1]
	return np.concatenate((samples, np.zeros(int(TAIL * RATE))))
