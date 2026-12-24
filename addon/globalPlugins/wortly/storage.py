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
from typing import Any, cast

from logHandler import log
from NVDAState import shouldWriteToDisk

from .repetition import Progress
from .session import Outcome

# The version of the format of the progress file
FORMAT = 1
PROGRESS_FILE = "progress.json"
HISTORY_FILE = "history.jsonl"


class Storage:
	"""Reads and writes the progress in the folder of the add-on."""

	def __init__(self, folder: Path) -> None:
		"""Remember the folder, nothing is read or created yet.

		:param folder: the folder of the add-on in the user configuration of NVDA
		"""
		super().__init__()
		self._folder = folder
		self._file = folder / PROGRESS_FILE
		# Whether the existing file must not be overwritten, because it could not be read or put aside
		self._isBlocked = False

	def load(self) -> Progress:
		"""Read the saved progress. A damaged file is kept under another name,
		and the cards that can be read from it are still used.

		:return: the progress, empty if there is none
		"""
		self._isBlocked = False
		try:
			text = self._file.read_bytes()
		except FileNotFoundError:
			return Progress()
		except OSError:
			log.error(f"Unable to read {self._file}, the progress will not be saved", exc_info=True)
			self._isBlocked = True
			return Progress()
		progress, valid = self._parse(text)
		if not valid:
			self._putAside()
			if progress.cards:
				self.save(progress)
		return progress

	@staticmethod
	def _parse(text: bytes) -> tuple[Progress, bool]:
		try:
			data = json.loads(text.decode("utf-8"))
		except (ValueError, RecursionError):
			return Progress(), False
		if not isinstance(data, dict):
			return Progress(), False
		saved = cast(dict[str, Any], data)
		if saved.get("format") != FORMAT:
			return Progress(), False
		return Progress.fromData(saved.get("cards"))

	def _putAside(self) -> None:
		"""Rename the damaged file, so it is not overwritten."""
		if not shouldWriteToDisk():
			return
		stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
		copy = self._file.with_name(f"progress.damaged-{stamp}.json")
		try:
			self._file.replace(copy)
		except OSError:
			log.error(f"Unable to rename the damaged {self._file}, the progress is not saved", exc_info=True)
			self._isBlocked = True
		else:
			log.error(f"The progress file is damaged or has an unknown format, it is kept as {copy}")

	def save(self, progress: Progress) -> bool:
		"""Write the progress so that a failure never damages the previous file.

		:param progress: the progress of all words
		:return: False if the progress could not be saved
		"""
		if not shouldWriteToDisk():
			return True
		if self._isBlocked:
			return False
		temporary = self._file.with_name(f"{PROGRESS_FILE}.tmp")
		try:
			self._folder.mkdir(parents=True, exist_ok=True)
			with temporary.open("w", encoding="utf-8", newline="\n") as file:
				json.dump({"format": FORMAT, "cards": progress.toData()}, file, indent="\t")
				file.flush()
				os.fsync(file.fileno())
			temporary.replace(self._file)
		except OSError:
			log.error(f"Unable to save {self._file}", exc_info=True)
			return False
		return True

	@property
	def historyFile(self) -> Path:
		"""The file with the history of answers, it may not exist yet."""
		return self._folder / HISTORY_FILE

	def addToHistory(self, outcome: Outcome) -> None:
		"""Append an answer to the history, one line for each skill.

		:param outcome: the result of the answer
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
