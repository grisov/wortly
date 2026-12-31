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
# What is kept after a generated recording, its last sound may be much quieter than the vowels, in seconds
SENTENCE_END = 0.3
TARGET_RMS_DB = -20
PEAK = 0.89
PAUSE_DB = -43  # Relative to the loudest 10 ms
MIN_PAUSE = 0.2  # In seconds


def isComplete(samples: np.ndarray, rate: int) -> bool:
	"""Whether the word is spoken to the end: sometimes the synthesizer stops in the middle of the last sound."""
	samples = samples - samples.mean()
	frame = rate // 100
	count = len(samples) // frame
	levels = np.sqrt((samples[: count * frame].reshape(count, frame) ** 2).mean(axis=1))
	return bool(levels[-3:].max() <= levels.max() * 10 ** (COMPLETE_DB / 20))


def cutFollower(samples: np.ndarray, rate: int) -> np.ndarray | None:
	"""Cut off the last word, which was spoken only to keep the end of the text before it complete.

	:return: the text with a part of the pause after it, or None if there is no clear pause
	"""
	frame = rate // 100
	count = len(samples) // frame
	if not np.any(samples[: count * frame]):
		return None
	levels = np.sqrt((samples[: count * frame].reshape(count, frame) ** 2).mean(axis=1))
	quiet = levels < levels.max() * 10 ** (PAUSE_DB / 20)
	loud = np.flatnonzero(levels > levels.max() * 0.1)
	end = loud[-1]
	# The last long pause is the one before the follower, which takes less than 0.6 seconds
	while end > 0:
		while end > 0 and not quiet[end]:
			end -= 1
		start = end
		while start > 0 and quiet[start]:
			start -= 1
		if end - start >= MIN_PAUSE * 100:
			isFollower = 0.1 < (loud[-1] - end) / 100 < 0.6
			return samples[: (start + 1) * frame + int(0.12 * rate)] if isFollower and start > 0 else None
		end = start
	return None


def normalize(samples: np.ndarray, rate: int, end: float = MARGIN) -> np.ndarray:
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
	samples = samples[max(0, voiced[0] * frame - margin) : (voiced[-1] + 1) * frame + int(end * RATE)]
	loud = levels[levels > levels.max() * 0.1]
	gain = 10 ** (TARGET_RMS_DB / 20) / np.sqrt((loud**2).mean())
	samples = samples * min(gain, PEAK / np.abs(samples).max())
	fade = np.linspace(0, 1, RATE // 200)
	samples[: len(fade)] *= fade
	samples[-len(fade) :] *= fade[::-1]
	return np.concatenate((samples, np.zeros(int(TAIL * RATE))))
