# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The files in the folder of the add-on: the progress, the answers, their history and the times of events."""

import json
import os
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any, Protocol, Self, cast

from logHandler import log
from NVDAState import shouldWriteToDisk

from .configuration import isAddonPendingRemove
from .learning.ownanswers import OwnAnswers
from .learning.repetition import Progress
from .learning.session import Outcome

# The version of the format of the files
FORMAT = 1
PROGRESS_FILE = "progress.json"
ANSWERS_FILE = "answers.json"
HISTORY_FILE = "history.jsonl"
# The copies of the files, one for each day of training
BACKUP_FOLDER = "backups"
BACKUP_COUNT = 7


def canSaveFiles() -> bool:
	"""Whether this copy of NVDA may write files and the add-on stays installed."""
	return bool(shouldWriteToDisk()) and not isAddonPendingRemove()


class TimeFile:
	"""Keeps the time of an event in a file."""

	def __init__(self, file: Path) -> None:
		"""Remember the file.

		:param file: the file, it may not exist yet
		"""
		super().__init__()
		self._file = file

	def read(self) -> float | None:
		"""Get the saved time.

		:return: the time by time.time(), None if there is none or the file is damaged
		"""
		try:
			return float(json.loads(self._file.read_bytes())["lastCheck"])
		except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
			return None

	def write(self, value: float) -> bool:
		"""Save the time.

		:param value: the time by time.time()
		:return: whether it is saved
		"""
		try:
			self._file.parent.mkdir(parents=True, exist_ok=True)
			self._file.write_text(json.dumps({"lastCheck": value}), encoding="utf-8")
		except OSError as error:
			log.warning(f"Unable to save {self._file}: {error}")
			return False
		return True

	def delete(self) -> None:
		"""Forget the time."""
		try:
			self._file.unlink(missing_ok=True)
		except OSError as error:
			log.warning(f"Unable to delete {self._file}: {error}")


class _Savable(Protocol):
	"""What is kept in a file."""

	def toData(self) -> dict[str, Any]:
		"""Convert to the data for JSON."""
		...

	@classmethod
	def fromData(cls, data: object) -> tuple[Self, bool]:
		"""Read the data of JSON, also tell whether all of them were valid."""
		...

	def merge(self, other: Self) -> None:
		"""Take over newer data."""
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
		# The day of the copy from which a file was restored, until the user is told about it
		self._restoredDay = ""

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

	def takeRestoredDay(self) -> str:
		"""Get the day of the copy from which the data were restored, only once.

		:return: the day, e.g. "2026-12-24", empty if nothing was restored
		"""
		day, self._restoredDay = self._restoredDay, ""
		return day

	def backUp(self) -> None:
		"""Copy the files of the user, a new copy for each day. The oldest ones are deleted."""
		if not shouldWriteToDisk():
			return
		for name in (PROGRESS_FILE, ANSWERS_FILE):
			if name in self._blocked:
				continue
			try:
				text = (self._folder / name).read_bytes()
				copies = self._findCopies(name)
				if self._parse(text) is None or (copies and copies[0].read_bytes() == text):
					continue
				copy = self._folder / BACKUP_FOLDER / f"{Path(name).stem}-{date.today().isoformat()}.json"
				self._write(copy, text)
				for old in self._findCopies(name)[BACKUP_COUNT:]:
					old.unlink()
			except FileNotFoundError:
				continue
			except OSError:
				log.error(f"Unable to copy {name}", exc_info=True)

	def _findCopies(self, name: str) -> list[Path]:
		"""Find the copies of a file, the newest first."""
		pattern = f"{Path(name).stem}-????-??-??.json"
		return sorted((self._folder / BACKUP_FOLDER).glob(pattern), reverse=True)

	def _restore[T: _Savable](self, name: str, key: str, kind: type[T]) -> T | None:
		"""Read the newest copy of a file that is not damaged, None if there is none."""
		for copy in self._findCopies(name):
			try:
				saved = self._parse(copy.read_bytes())
			except OSError:
				log.error(f"Unable to read {copy}", exc_info=True)
				continue
			loaded, valid = kind.fromData(saved.get(key)) if saved else (None, False)
			if loaded is not None and valid:
				log.warning(f"{name} is restored from {copy}")
				self._restoredDay = copy.stem[-len("2026-12-24") :]
				return loaded
		return None

	@staticmethod
	def _write(file: Path, text: bytes) -> None:
		"""Write a file so that a failure never damages the previous one."""
		file.parent.mkdir(parents=True, exist_ok=True)
		temporary = file.with_name(f"{file.name}.tmp")
		with temporary.open("wb") as stream:
			stream.write(text)
			stream.flush()
			os.fsync(stream.fileno())
		temporary.replace(file)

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
			restored = self._restore(name, key, kind)
			if restored is None:
				return empty
			self._save(name, key, restored)
			return restored
		except OSError:
			log.error(f"Unable to read {file}, it will not be overwritten", exc_info=True)
			self._blocked.add(name)
			return empty
		saved = self._parse(text)
		loaded, valid = kind.fromData(saved.get(key)) if saved else (empty, False)
		if not valid:
			self._putAside(file)
			restored = self._restore(name, key, kind)
			if restored is not None:
				# What could be read from the damaged file is newer
				restored.merge(loaded)
				loaded = restored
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
		try:
			text = json.dumps({"format": FORMAT, key: data.toData()}, indent="\t", ensure_ascii=False)
			self._write(file, text.encode("utf-8"))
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
				"skill": mark.skill,
				"exercise": outcome.question.exercise.id,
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
