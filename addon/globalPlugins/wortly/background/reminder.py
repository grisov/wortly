# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Reminds the user of the training, by voice or with a window, when NVDA is silent and nobody is typing."""

import ctypes
import time
from ctypes import wintypes
from datetime import date, datetime, timedelta
from typing import NamedTuple, override

import speech
import ui

from ..configuration import ReminderInterval, ReminderKind, getDataFolder, getOption
from ..storage import TimeFile, canSaveFiles
from ..translation import _
from ..windows.base import getMainFrame
from ..windows.manager import WindowManager
from ..windows.offers import ReminderDialog
from .tasks import PeriodicTask, isDialogOpen

# The time of the last reminder, in the folder of the add-on
STATE_FILE = "reminder.json"
# In milliseconds: after the start of NVDA, between the looks at the clock and at the silence when it is time to remind
START_DELAY = 2 * 60 * 1000
TICK_INTERVAL = 5 * 60 * 1000
WAIT_INTERVAL = 2 * 1000
# In seconds: how long NVDA must be silent and the keyboard and the mouse must not be used
QUIET_TIME = 10
# After a longer time without input the user may be away and would not hear the voice
AWAY_TIME = 5 * 60
# If the keyboard and the mouse are not used for this time after the voice, probably nobody has heard it
REACTION_TIME = 10
# Then the voice reminds again after this time
REPEAT_TIME = 60 * 60
# A new day begins at this hour, so those who work at midnight are not disturbed
DAY_START = timedelta(hours=5)


class _Period(NamedTuple):
	"""The time between the reminders."""

	days: int = 0
	hours: int = 0


PERIODS = {
	ReminderInterval.THREE_HOURS: _Period(hours=3),
	ReminderInterval.SIX_HOURS: _Period(hours=6),
	ReminderInterval.DAY: _Period(days=1),
	ReminderInterval.TWO_DAYS: _Period(days=2),
	ReminderInterval.THREE_DAYS: _Period(days=3),
	ReminderInterval.WEEK: _Period(days=7),
}


def isPassed(period: _Period, since: float, now: float) -> bool:
	"""Whether it is time to remind again.

	:param period: the time between the reminders
	:param since: the time of the last reminder or answer
	:param now: the current time
	:return: also True if the last time is in the future, because the clock was wrong
	"""
	if period.hours:
		return not 0 <= now - since < period.hours * 60 * 60
	first, last = ((datetime.fromtimestamp(value) - DAY_START).date() for value in (since, now))
	return not 0 <= (last - first).days < period.days


class _LastInputInfo(ctypes.Structure):
	"""LASTINPUTINFO of Windows."""

	_fields_ = (("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD))


def getIdleTime() -> float:
	"""Get how long the keyboard and the mouse have not been used.

	:return: the time in seconds
	"""
	info = _LastInputInfo(cbSize=ctypes.sizeof(_LastInputInfo))
	if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
		return 0
	# The counter of Windows begins again from 0 after 49 days
	now = int(ctypes.windll.kernel32.GetTickCount())
	return ((now - int(info.dwTime)) & 0xFFFFFFFF) / 1000


class SpeechWatcher:
	"""Measures how long NVDA has been silent, getSilence() must be called often."""

	def __init__(self) -> None:
		"""Begin to watch."""
		super().__init__()
		self.restart()
		# A short message may be spoken between two calls of getSilence()
		speech.extensions.pre_speech.register(self.restart)

	def terminate(self) -> None:
		"""Stop watching."""
		speech.extensions.pre_speech.unregister(self.restart)

	def restart(self) -> None:
		"""Measure from this moment."""
		self._lastTime = time.monotonic()

	def getSilence(self) -> float:
		"""Get how long NVDA has been silent.

		:return: the time in seconds since the last speech or since restart()
		"""
		if speech.isSpeaking():
			self.restart()
		return time.monotonic() - self._lastTime


class Reminder(PeriodicTask):
	"""Reminds of the training if there is something to learn today and the user has not trained for the chosen time."""

	def __init__(self, windows: WindowManager) -> None:
		"""Plan the first look soon after the start of NVDA.

		:param windows: the windows of the add-on, they know what is to be learned
		"""
		super().__init__(START_DELAY)
		self._windows = windows
		self._file = TimeFile(getDataFolder() / STATE_FILE)
		self._lastTime = self._file.read()
		self._watcher = SpeechWatcher()
		# Whether it is time to remind, but the user is busy
		self._isWaiting = False
		# When the voice has reminded, by the monotonic clock, until it is known whether somebody has heard it
		self._spokenTime: float | None = None
		# When it became known that nobody had heard the last reminder
		self._unheardTime: float | None = None

	@override
	def terminate(self) -> None:
		"""Stop reminding."""
		super().terminate()
		self._watcher.terminate()

	@override
	def _look(self) -> None:
		"""Remind if it is time and the user is not busy."""
		if self._spokenTime is not None:
			self._checkReaction(self._spokenTime)
		elif not self._isAllowed():
			self._isWaiting = False
		elif self._isWaiting or self._isDue():
			if not self._isWaiting:
				# Nobody has watched what was spoken before
				self._watcher.restart()
				self._isWaiting = True
			elif self._isQuiet():
				self._isWaiting = False
				self._remind()

	@override
	def _getInterval(self) -> int:
		return WAIT_INTERVAL if self._isWaiting or self._spokenTime is not None else TICK_INTERVAL

	def _checkReaction(self, spokenTime: float) -> None:
		"""Find out whether somebody has heard the voice: the keyboard or the mouse is used during it or soon after it.

		:param spokenTime: when the voice began to remind
		"""
		if getIdleTime() < time.monotonic() - spokenTime:
			self._spokenTime = None
			self._remember()
		elif self._watcher.getSilence() >= REACTION_TIME:
			# The time of the reminder is not saved, so it also comes again after a restart of NVDA
			self._spokenTime = None
			self._unheardTime = time.time()

	def _isAllowed(self) -> bool:
		"""Whether the user wants the reminders and does not train just now."""
		return (
			bool(getOption("reminderInterval") != ReminderInterval.NEVER.value)
			and not self._windows.isBusy
			and canSaveFiles()
		)

	def _isDue(self) -> bool:
		"""Whether enough time has passed since the last reminder and since the last answer."""
		now = time.time()
		if self._lastTime is None:
			# The add-on is just installed
			self._remember()
			return False
		if self._unheardTime is not None and 0 <= now - self._unheardTime < REPEAT_TIME:
			return False
		period = PERIODS[ReminderInterval(getOption("reminderInterval"))]
		if not isPassed(period, self._lastTime, now):
			return False
		lastAnswer = self._windows.getLastAnswerTime()
		return lastAnswer is None or isPassed(period, lastAnswer, now)

	def _remember(self) -> None:
		self._unheardTime = None
		self._lastTime = time.time()
		self._file.write(self._lastTime)

	@staticmethod
	def _isByVoice() -> bool:
		return bool(getOption("reminderKind") == ReminderKind.VOICE.value)

	def _isQuiet(self) -> bool:
		"""Whether the reminder does not disturb the user, and the voice will be heard."""
		idleTime = getIdleTime()
		if min(idleTime, self._watcher.getSilence()) < QUIET_TIME or isDialogOpen():
			return False
		if not self._isByVoice():
			return True
		return idleTime < AWAY_TIME and bool(speech.getState().speechMode == speech.SpeechMode.talk)

	def _remind(self) -> None:
		# The user may have trained while the reminder was waiting
		if not self._isDue():
			return
		dueCount, newCount = self._windows.countDaily()
		lastAnswer = self._windows.getLastAnswerTime()
		isTrainedToday = lastAnswer is not None and date.fromtimestamp(lastAnswer) == date.today()
		if not dueCount and (isTrainedToday or not newCount):
			return
		# Translators: The reminder of the training, {due} is the number of words to be repeated
		message = _("It is time to practise German words with Wortly. To repeat: {due}, new words: {new}.")
		message = message.format(due=dueCount, new=newCount)
		if self._isByVoice():
			self._spokenTime = time.monotonic()
			self._watcher.restart()
			ui.message(message)
		else:
			self._remember()
			self._windows.show(ReminderDialog(getMainFrame(), message, self._onAnswer))

	def _onAnswer(self, isOpening: bool) -> None:
		self._windows.release()
		if isOpening and not self._isTerminated.is_set():
			self._windows.open()
