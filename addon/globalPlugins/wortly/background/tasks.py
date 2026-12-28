# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The common parts of the work that the add-on does itself: a timer, a separate thread for the network,
a daily schedule and the check whether a window may be shown now."""

import json
import threading
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import core
import wx
from gui.message import MessageDialog, isModalMessageBoxActive
from logHandler import log
from NVDAState import shouldWriteToDisk

from ..configuration import isAddonPendingRemove

# In seconds
CHECK_INTERVAL = 24 * 60 * 60
RETRY_INTERVAL = 60 * 60


def runInBackground[ResultT](
	work: Callable[[], ResultT],
	onDone: Callable[[ResultT], None],
	onError: Callable[[Exception], None],
	isTerminated: threading.Event,
) -> None:
	"""Do the work in a separate thread, which does not delay the exit of NVDA.

	:param work: uses the network
	:param onDone: called in the main thread with the result
	:param onError: called in the main thread if the work failed
	:param isTerminated: when it is set, nothing is called any more
	"""

	def finish[ValueT](action: Callable[[ValueT], None], value: ValueT) -> None:
		if not isTerminated.is_set():
			action(value)

	def run() -> None:
		try:
			result = work()
		except Exception as error:
			if not isTerminated.is_set():
				wx.CallAfter(finish, onError, error)
		else:
			if not isTerminated.is_set():
				wx.CallAfter(finish, onDone, result)

	threading.Thread(target=run, name="wortly.background", daemon=True).start()


def isDialogOpen() -> bool:
	"""Whether NVDA shows a dialog that must be answered first."""
	topWindows = cast(list[wx.Window], cast(Any, wx).GetTopLevelWindows())
	isModalOpen = any(isinstance(window, wx.Dialog) and window.IsModal() for window in topWindows)
	return bool(isModalOpen or isModalMessageBoxActive() or MessageDialog.blockingInstancesExist())


def canSaveFiles() -> bool:
	"""Whether this copy of NVDA may write files and the add-on stays installed."""
	return bool(shouldWriteToDisk()) and not isAddonPendingRemove()


class PeriodicTask(ABC):
	"""Looks from time to time whether there is something to do. A frequent timer instead of a single long one
	also works after sleep and after a change of the clock or of the options."""

	def __init__(self, startDelay: int) -> None:
		"""Plan the first look.

		:param startDelay: the time after the start of NVDA in milliseconds
		"""
		super().__init__()
		# Also read in the thread of runInBackground()
		self._isTerminated = threading.Event()
		self._timer = core.callLater(startDelay, self._tick)

	def terminate(self) -> None:
		"""Stop everything. A running request ends itself later, and its result is ignored."""
		self._isTerminated.set()
		if self._timer is not None:
			self._timer.Stop()

	def _tick(self) -> None:
		if not self._isTerminated.is_set():
			self._look()
			self._plan()

	def _plan(self) -> None:
		"""Start the timer again, also earlier than it is planned."""
		if self._timer is not None:
			self._timer.Stop()
		self._timer = core.callLater(self._getInterval(), self._tick)

	@abstractmethod
	def _look(self) -> None:
		"""Do what it is time for."""

	@abstractmethod
	def _getInterval(self) -> int:
		"""Get the time until the next look in milliseconds, a shorter one if something waits for the user."""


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


class DailySchedule:
	"""Tells when it is time for something done once a day. The time of the last success is kept in a file."""

	def __init__(self, file: Path) -> None:
		"""Create the schedule.

		:param file: the file with the time, it may not exist yet
		"""
		super().__init__()
		self._file = TimeFile(file)
		# The time by time.monotonic() before which there are no attempts
		self._nextAttempt: float | None = None

	def isDue(self) -> bool:
		"""Whether it is time to do it."""
		if self._nextAttempt is not None and time.monotonic() < self._nextAttempt:
			return False
		lastTime = self._file.read()
		# Not true either for a time in the future
		return lastTime is None or not 0 <= time.time() - lastTime < CHECK_INTERVAL

	def succeed(self) -> None:
		"""Begin to wait for the next day."""
		isSaved = self._file.write(time.time())
		self._nextAttempt = None if isSaved else time.monotonic() + CHECK_INTERVAL

	def forget(self) -> None:
		"""Make it due again, also after a restart of NVDA: something has begun and may be interrupted."""
		self._nextAttempt = None
		self._file.delete()

	def fail(self) -> None:
		"""Try again later."""
		self._nextAttempt = time.monotonic() + RETRY_INTERVAL
