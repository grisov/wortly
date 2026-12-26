# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The saved progress and the history of answers."""

import json
import os
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol, Self, cast

from logHandler import log
from NVDAState import shouldWriteToDisk

from .ownanswers import OwnAnswers
from .repetition import Progress
from .session import Outcome

# The version of the format of the files
FORMAT = 1
PROGRESS_FILE = "progress.json"
ANSWERS_FILE = "answers.json"
HISTORY_FILE = "history.jsonl"


class _Savable(Protocol):
	"""What is kept in a file."""

	def toData(self) -> dict[str, Any]:
		"""Convert to the data for JSON."""
		...

	@classmethod
	def fromData(cls, data: object) -> tuple[Self, bool]:
		"""Read the data of JSON, also tell whether all of them were valid."""
		...


class Storage:
	"""Reads and writes the progress and the answers of the user in the folder of the add-on."""

	def __init__(self, folder: Path) -> None:
		"""Remember the folder, nothing is read or created yet.

		:param folder: the folder of the add-on in the user configuration of NVDA
		"""
		super().__init__()
		self._folder = folder
		# The existing files that must not be overwritten, because they could not be read or put aside
		self._blocked: set[str] = set()

	def load(self) -> Progress:
		"""Read the saved progress. A damaged file is kept under another name,
		and the cards that can be read from it are still used.

		:return: the progress, empty if there is none
		"""
		return self._load(PROGRESS_FILE, "cards", Progress)

	def save(self, progress: Progress) -> bool:
		"""Write the progress so that a failure never damages the previous file.

		:param progress: the progress of all words
		:return: False if the progress could not be saved
		"""
		return self._save(PROGRESS_FILE, "cards", progress)

	def loadOwnAnswers(self) -> OwnAnswers:
		"""Read the answers saved by the user as right, a damaged file is treated like that of the progress.

		:return: the answers, empty if there are none
		"""
		return self._load(ANSWERS_FILE, "answers", OwnAnswers)

	def saveOwnAnswers(self, own: OwnAnswers) -> bool:
		"""Write the answers saved by the user as right.

		:param own: the answers
		:return: False if they could not be saved
		"""
		return self._save(ANSWERS_FILE, "answers", own)

	def _load[T: _Savable](self, name: str, key: str, kind: type[T]) -> T:
		"""Read a file.

		:param name: the name of the file
		:param key: the name of the data in the file
		:param kind: the class of the data
		:return: the data, empty if there are none
		"""
		self._blocked.discard(name)
		file = self._folder / name
		empty = kind()
		try:
			text = file.read_bytes()
		except FileNotFoundError:
			return empty
		except OSError:
			log.error(f"Unable to read {file}, it will not be overwritten", exc_info=True)
			self._blocked.add(name)
			return empty
		saved = self._parse(text)
		loaded, valid = kind.fromData(saved.get(key)) if saved else (empty, False)
		if not valid:
			self._putAside(file)
			if loaded.toData():
				self._save(name, key, loaded)
		return loaded

	@staticmethod
	def _parse(text: bytes) -> dict[str, Any] | None:
		"""Decode a file, None if it is damaged or has an unknown format."""
		try:
			data = json.loads(text.decode("utf-8"))
		except (ValueError, RecursionError):
			return None
		if not isinstance(data, dict):
			return None
		saved = cast(dict[str, Any], data)
		return saved if saved.get("format") == FORMAT else None

	def _putAside(self, file: Path) -> None:
		"""Rename a damaged file, so it is not overwritten."""
		if not shouldWriteToDisk():
			return
		stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
		copy = file.with_name(f"{file.stem}.damaged-{stamp}.json")
		try:
			file.replace(copy)
		except OSError:
			log.error(f"Unable to rename the damaged {file}, it will not be overwritten", exc_info=True)
			self._blocked.add(file.name)
		else:
			log.error(f"The file {file.name} is damaged or has an unknown format, it is kept as {copy}")

	def _save(self, name: str, key: str, data: _Savable) -> bool:
		if not shouldWriteToDisk():
			return True
		if name in self._blocked:
			return False
		file = self._folder / name
		temporary = file.with_name(f"{name}.tmp")
		try:
			self._folder.mkdir(parents=True, exist_ok=True)
			with temporary.open("w", encoding="utf-8", newline="\n") as stream:
				json.dump({"format": FORMAT, key: data.toData()}, stream, indent="\t", ensure_ascii=False)
				stream.flush()
				os.fsync(stream.fileno())
			temporary.replace(file)
		except (OSError, ValueError):
			# ValueError: an answer has a character that can't be encoded
			log.error(f"Unable to save {file}", exc_info=True)
			return False
		return True

	@property
	def historyFile(self) -> Path:
		"""The file with the history of answers, it may not exist yet."""
		return self._folder / HISTORY_FILE

	def addToHistory(self, outcome: Outcome, isCorrected: bool = False) -> None:
		"""Append an answer to the history, one line for each skill.

		:param outcome: the result of the answer
		:param isCorrected: whether the same answer is judged again, so this result replaces the previous one
		"""
		if not shouldWriteToDisk():
			return
		time = datetime.now().astimezone().isoformat(timespec="seconds")
		records: list[Mapping[str, Any]] = [
			{
				"time": time,
				"set": outcome.question.setId,
				"word": outcome.word.id,
				"skill": mark.skill.value,
				"exercise": outcome.question.exercise.value,
				"right": mark.right,
				"hinted": mark.hinted,
				"box": mark.card.box,
				"answer": outcome.answer,
				**({"corrected": True} if isCorrected else {}),
			}
			for mark in outcome.marks
		]
		try:
			self._folder.mkdir(parents=True, exist_ok=True)
			with self.historyFile.open("a", encoding="utf-8", newline="\n") as file:
				file.writelines(json.dumps(record, ensure_ascii=False) + "\n" for record in records)
		except (OSError, ValueError):
			# ValueError: the answer has a character that can't be encoded
			log.error("Unable to write the history of answers", exc_info=True)
