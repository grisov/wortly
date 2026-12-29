# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Offers to download the recordings of words, and later downloads the new and corrected ones itself."""

from collections.abc import Sequence
from datetime import datetime
from typing import override

import ui
from gui.message import MessageDialog
from logHandler import log

from ..configuration import (
	ADDON_SUMMARY,
	ADDON_VERSION,
	WORDS_FOLDER,
	DownloadMode,
	getAddonConfig,
	getDataFolder,
	getDefaultRecordingsFolder,
	getOption,
	getRecordingsFolder,
)
from ..learning.wordsets import loadWordSets
from ..storage import TimeFile, canSaveFiles
from ..translation import _, ngettext
from ..windows.base import getMainFrame
from ..windows.manager import WindowManager
from ..windows.offers import DownloadDialog, ProgressDialog
from .archives import downloadAll, getUpdateTime, selectOutdated
from .releases import RecordingsArchive, findArchives
from .tasks import DailySchedule, PeriodicTask, isDialogOpen, runInBackground

# The time of the last successful check, in the folder of the add-on
STATE_FILE = "recordings.json"
# In milliseconds: after the start of NVDA, between the looks at the clock,
# and between the attempts to show the dialog or to speak while another window is open
START_DELAY = 45 * 1000
TICK_INTERVAL = 10 * 60 * 1000
WAIT_INTERVAL = 30 * 1000


def describeState() -> str:
	"""Tell when the recordings were checked and changed last, or why the add-on does not download them.

	:return: the text for the settings
	"""

	def describe(moment: float | None, absent: str) -> str:
		return absent if moment is None else datetime.fromtimestamp(moment).strftime("%d.%m.%Y %H:%M")

	if getRecordingsFolder() != getDefaultRecordingsFolder():
		# Translators: The state of the recordings in the settings panel if the user has chosen another folder
		return _("Another folder is chosen, the add-on does not change the recordings in it.")
	updateTime = getUpdateTime(getDefaultRecordingsFolder())
	isRefused = getOption("downloadRecordings") == DownloadMode.NO.value
	if isRefused and updateTime is None:
		return _(
			# Translators: The state of the recordings in the settings panel if the user has refused to download them
			"The add-on has not downloaded any recordings. "
			"To download them, press the button “Download the recordings now”.",
		)
	# Translators: The state of the recordings in the settings panel, {checked} and {updated} are dates with time
	# or the texts "not completed yet" and "not downloaded yet"
	state = _("Last check: {checked}. Last update: {updated}.").format(
		# Translators: Instead of the time of the last check of the recordings
		checked=describe(TimeFile(getDataFolder() / STATE_FILE).read(), _("not completed yet")),
		# Translators: Instead of the time of the last update of the recordings
		updated=describe(updateTime, _("not downloaded yet")),
	)
	if isRefused:
		# Translators: Added to the state of the recordings if their automatic download is switched off
		state += " " + _("The automatic download is switched off.")
	return state


class RecordingsDownloader(PeriodicTask):
	"""Keeps the recordings up to date. The network is used only in a separate thread.

	Only the default folder is changed: another one chosen by the user belongs to the user.
	"""

	def __init__(self, windows: WindowManager) -> None:
		"""Plan the first check soon after the start of NVDA.

		:param windows: the windows of the add-on, the offer never interrupts them
		"""
		super().__init__(START_DELAY)
		self._windows = windows
		self._schedule = DailySchedule(getDataFolder() / STATE_FILE)
		self._isWorking = False
		self._isOffering = False
		# Whether the user waits for the result, so it is told
		self._isRequested = False
		# Whether the automatic download was just switched on, so nothing is told unless there is something to download
		self._isSwitchedOn = False
		# What is waiting until the other windows are closed
		self._offered: Sequence[RecordingsArchive] = ()
		self._message = ""
		# Shown only while the user waits for the result
		self._progressDialog: ProgressDialog | None = None

	@override
	def terminate(self) -> None:
		"""Stop everything and close the progress window."""
		super().terminate()
		self._closeProgress()

	def downloadNow(self, isAnswerExpected: bool = True) -> None:
		"""Download at once what is absent or has been changed.

		:param isAnswerExpected: whether to tell the user that there is nothing to download or that the check failed
		"""
		if not canSaveFiles():
			# Translators: Spoken when the recordings can't be downloaded
			ui.message(_("This copy of NVDA can not save the recordings."))
		elif getRecordingsFolder() != getDefaultRecordingsFolder():
			ui.message(
				_(
					# Translators: Spoken instead of the download if another folder is chosen in the settings
					"The recordings are downloaded only into the default folder. "
					"Clear the field with the folder, save the settings and try again.",
				),
			)
		elif isAnswerExpected:
			self._startRequested()
		else:
			self._isSwitchedOn = True
			if not self._isWorking:
				self._check()

	def _startRequested(self) -> None:
		"""Download what is needed and show that it is being done."""
		self._showProgress()
		if not self._isWorking:
			self._check()

	def _showProgress(self) -> None:
		"""Show that the recordings are being downloaded, the result will be told too."""
		self._isRequested = True
		if self._progressDialog is None:
			if self._windows.isBusy or isDialogOpen():
				# Translators: Spoken when the recordings are downloaded while another window of the add-on is open
				ui.message(_("The recordings are being downloaded in the background"))
			else:
				self._progressDialog = ProgressDialog(getMainFrame(), self._onProgressHidden)
				self._windows.show(self._progressDialog)

	def _onProgressHidden(self) -> None:
		"""The download goes on in the background, its result will be spoken."""
		self._progressDialog = None
		self._windows.release()

	def _closeProgress(self) -> None:
		if self._progressDialog is not None:
			self._progressDialog.done()
			self._progressDialog = None
			self._windows.release()

	@override
	def _look(self) -> None:
		if self._message:
			self._announce(self._message)
		if not self._isAllowed():
			self._offered = ()
		elif self._offered:
			self._offer(self._offered)
		elif not self._isWorking and not self._isOffering and self._schedule.isDue():
			self._check()

	@override
	def _getInterval(self) -> int:
		return WAIT_INTERVAL if self._offered or self._message else TICK_INTERVAL

	@staticmethod
	def _isAllowed() -> bool:
		"""Whether the add-on may look for recordings itself."""
		return (
			bool(getOption("downloadRecordings") != DownloadMode.NO.value)
			and getRecordingsFolder() == getDefaultRecordingsFolder()
			and canSaveFiles()
		)

	def _check(self) -> None:
		"""Find out what is to be downloaded."""
		self._isWorking = True
		folder = getDefaultRecordingsFolder()

		def work() -> tuple[bool, list[RecordingsArchive]]:
			published = findArchives(ADDON_VERSION, self._isTerminated.is_set)
			setIds = {wordSet.id for wordSet in loadWordSets(WORDS_FOLDER)[0]}
			return bool(published), selectOutdated(folder, published, setIds)

		runInBackground(work, self._onChecked, self._onFailed, self._isTerminated)

	def _onChecked(self, result: tuple[bool, list[RecordingsArchive]]) -> None:
		self._isWorking = False
		isPublished, archives = result
		isSwitchedOn, self._isSwitchedOn = self._isSwitchedOn, False
		if archives and (self._isRequested or self._isAllowed()):
			if self._isRequested or getOption("downloadRecordings") == DownloadMode.YES.value:
				if isSwitchedOn:
					self._showProgress()
				self._download(archives)
			else:
				self._offer(archives)
				self._plan()
			return
		self._schedule.succeed()
		if isPublished:
			# Translators: Spoken when the user asks to download the recordings, but there is nothing new
			self._finish(_("All recordings are already downloaded"))
		else:
			# Translators: Spoken when the user asks to download the recordings
			self._finish(_("There are no published recordings yet"))

	def _download(self, archives: Sequence[RecordingsArchive]) -> None:
		self._isWorking = True
		self._offered = ()
		# If NVDA is closed now, the rest is downloaded after its next start
		self._schedule.forget()
		folder = getDefaultRecordingsFolder()
		runInBackground(
			lambda: downloadAll(folder, archives, ADDON_VERSION, self._isTerminated.is_set),
			lambda _result: self._onDownloaded(len(archives)),
			self._onFailed,
			self._isTerminated,
		)

	def _onDownloaded(self, count: int) -> None:
		self._isWorking = False
		self._schedule.succeed()
		if not self._isRequested:
			self._announce(
				ngettext(
					# Translators: Spoken once after new or corrected recordings were downloaded in the background
					"The recordings of words for Wortly are updated: {count} word set.",
					"The recordings of words for Wortly are updated: {count} word sets.",
					count,
				).format(count=count),
			)
			self._plan()
			return
		# Translators: Spoken after the download asked by the user
		self._finish(_("The recordings of words for Wortly are downloaded"))

	def _onFailed(self, error: Exception) -> None:
		self._isWorking = self._isSwitchedOn = False
		self._schedule.fail()
		log.warning(f"Unable to download the recordings of Wortly: {error!r}")
		self._finish(
			# Translators: Spoken if the download asked by the user failed
			_("Not all recordings of words for Wortly could be downloaded. Try again later."),
		)

	def _finish(self, message: str) -> None:
		"""Tell the result if the user waits for it."""
		if self._isRequested:
			self._isRequested = False
			if self._progressDialog is None:
				self._announce(message)
				self._plan()
			else:
				self._closeProgress()
				# Not only spoken: the change of the focus would interrupt it
				MessageDialog.alert(message, ADDON_SUMMARY)

	def _announce(self, message: str) -> None:
		"""Speak a message, or keep it until the training is over."""
		if self._windows.isBusy:
			self._message = message
		else:
			self._message = ""
			ui.message(message)

	def _offer(self, archives: Sequence[RecordingsArchive]) -> None:
		"""Show the dialog, or keep the offer until the other windows are closed."""
		if self._windows.isBusy or isDialogOpen():
			self._offered = archives
			return
		self._offered = ()
		self._windows.show(
			DownloadDialog(getMainFrame(), archives, self._onAnswer),
		)
		# Not before: if the window fails, the offer is made again later
		self._isOffering = True

	def _onAnswer(self, mode: DownloadMode) -> None:
		self._windows.release()
		self._isOffering = False
		if self._isTerminated.is_set():
			# NVDA exits, the user has not answered
			return
		if mode is not DownloadMode.ASK:
			getAddonConfig()["downloadRecordings"] = mode.value
		if mode is DownloadMode.YES:
			# Not the offered archives: the offer may have been open for days
			self._startRequested()
		else:
			self._schedule.succeed()
