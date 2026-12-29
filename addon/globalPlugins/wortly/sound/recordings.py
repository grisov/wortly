# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The folder with recordings of German words. This module does not depend on NVDA."""

import json
import wave
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, cast

from ..learning.pronunciation import RecordingKind

# The version of the format of the description file
FORMAT = 1
DESCRIPTION_FILE = "audio.json"
SAMPLE_WIDTH = 2
# Longer recordings are cut, so a wrong file can't fill the memory
MAX_SECONDS = 30


class RecordingVoice(StrEnum):
	"""Whose voice is recorded, the values are used in the description file."""

	FEMALE = "female"
	MALE = "male"

	@property
	def other(self) -> "RecordingVoice":
		"""The voice that takes turns with this one."""
		return RecordingVoice.MALE if self is RecordingVoice.FEMALE else RecordingVoice.FEMALE


@dataclass(frozen=True)
class Wave:
	"""PCM 16-bit audio in memory."""

	data: bytes
	channels: int
	rate: int


def readWave(file: Path) -> Wave:
	"""Read a WAV file.

	:param file: the path to the file
	:return: the audio
	:raises OSError: if the file can't be read
	:raises ValueError: if it is not a supported WAV file
	"""
	try:
		with wave.open(str(file), "rb") as reader:
			channels, rate = reader.getnchannels(), reader.getframerate()
			if reader.getsampwidth() != SAMPLE_WIDTH or channels not in (1, 2) or rate <= 0:
				raise ValueError(f"{file}: unsupported format")
			data = reader.readframes(rate * MAX_SECONDS)
	except (wave.Error, EOFError) as error:
		raise ValueError(f"{file}: {error}") from error
	if not data:
		raise ValueError(f"{file}: no audio")
	return Wave(data, channels, rate)


def isPlainName(name: object) -> bool:
	"""Whether it is only a file name: a path could lead outside the folder of the set."""
	return (
		isinstance(name, str) and name.strip(". ") != "" and not any(char in name for char in '/\\:*?"<>|\0')
	)


def findRecordings(
	folder: Path,
	setId: str,
	wordId: str,
	kind: RecordingKind,
	voice: RecordingVoice,
	text: str,
) -> list[Path]:
	"""Find the recordings of a word.

	:param folder: the folder with recordings of all sets
	:param setId: the word set
	:param wordId: the word
	:param kind: what is to be played
	:param voice: the preferred voice; the other recordings follow in the order of the description,
		because another voice is better than none, even if only one kind of the recordings lacks the preferred one
	:param text: the text to be played. A recording described with another one is skipped: the example sentence
		of the word was changed after it was recorded
	:return: the files that may be played, the best one first; some of them may be missing or broken
	:raises OSError: if the description can't be read, except when it does not exist
	:raises ValueError: if the description is not valid
	"""
	setFolder = folder / setId
	try:
		description = (setFolder / DESCRIPTION_FILE).read_text(encoding="utf-8")
	except (FileNotFoundError, NotADirectoryError):
		return []
	try:
		data = cast(dict[str, Any], json.loads(description))
		if data["format"] != FORMAT or data["set"] != setId:
			raise ValueError("another format or set")
		candidates = data["files"].get(wordId, {}).get(kind.value, [])
		candidates = [candidate for candidate in candidates if candidate.get("text", text) == text]
		# The sorting is stable: the order of the description is kept within each group
		candidates = sorted(candidates, key=lambda candidate: candidate.get("voice") != voice.value)
		names: list[object] = [candidate["file"] for candidate in candidates]
	except (KeyError, TypeError, AttributeError, ValueError) as error:
		raise ValueError(f"{setFolder / DESCRIPTION_FILE} is not valid: {error!r}") from error
	return [setFolder / str(name) for name in names if isPlainName(name)]
