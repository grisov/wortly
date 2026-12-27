# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Offers to download the recordings of words, and later downloads the new and corrected ones itself."""

import threading
from collections.abc import Callable, Sequence
from datetime import datetime

import addonHandler
import core
import tones
import ui
import wx
from gui import guiHelper
from gui.message import MessageDialog
from logHandler import log
from NVDAState import shouldWriteToDisk

from .archives import downloadAll, getUpdateTime, selectOutdated
from .background import DailySchedule, TimeFile, isDialogOpen, runInBackground
from .configuration import (
	ADDON_SUMMARY,
	ADDON_VERSION,
	DownloadMode,
	getAddonConfig,
	getDataFolder,
	getDefaultRecordingsFolder,
	getNvdaConfig,
	getOption,
	getRecordingsFolder,
	isAddonPendingRemove,
)
from .dialogs import DIALOG_STYLE, WORDS_FOLDER, WindowManager, getMainFrame
from .releases import RecordingsArchive, findArchives
from .wordsets import loadWordSets

try:
	addonHandler.initTranslation()
except addonHandler.AddonError:
	log.warning("Unable to init translations. This may be because the addon is running from NVDA scratchpad.")
_: Callable[[str], str]
ngettext: Callable[[str, str, int], str]

# The time of the last successful check, in the folder of the add-on
STATE_FILE = "recordings.json"
# In milliseconds: after the start of NVDA, between the looks at the clock,
# and between the attempts to show the dialog or to speak while another window is open
START_DELAY = 45 * 1000
TICK_INTERVAL = 10 * 60 * 1000
WAIT_INTERVAL = 30 * 1000
# Between the signals of the download
SIGNAL_INTERVAL = 1000
# Speech instead of the beeps is not so frequent
_SIGNALS_PER_MESSAGE = 10
# In pixels
_TEXT_WIDTH = 500


def describeSize(archives: Sequence[RecordingsArchive]) -> str:
	"""Tell how much is to be downloaded.

	:param archives: the archives
	:return: the text, e.g. "19 word sets, 58 MB"
	"""
	count = len(archives)
	megabytes = max(1, round(sum(archive.size for archive in archives) / 1_000_000))
	return ngettext(
		# Translators: How many recordings are to be downloaded, {size} is a number of megabytes
		"{count} word set, {size} MB",
		"{count} word sets, {size} MB",
		count,
	).format(count=count, size=megabytes)


def describeState() -> str:
	"""Tell when the recordings were checked and changed last.

	:return: the text for the settings
	"""

	def describe(moment: float | None, absent: str) -> str:
		return absent if moment is None else datetime.fromtimestamp(moment).strftime("%d.%m.%Y %H:%M")

	# Translators: The state of the recordings in the settings panel, {checked} and {updated} are dates with time
	# or the texts "not completed yet" and "not downloaded yet"
	return _("Last check: {checked}. Last update: {updated}.").format(
		# Translators: Instead of the time of the last check of the recordings
		checked=describe(TimeFile(getDataFolder() / STATE_FILE).read(), _("not completed yet")),
		# Translators: Instead of the time of the last update of the recordings
		updated=describe(getUpdateTime(getDefaultRecordingsFolder()), _("not downloaded yet")),
	)


class DownloadDialog(wx.Dialog):
	"""Offers to download the recordings."""

	def __init__(
		self,
		parent: wx.Window | None,
		archives: Sequence[RecordingsArchive],
		onAnswer: Callable[[DownloadMode], None],
	) -> None:
		"""Create the dialog.

		:param parent: the parent window
		:param archives: what is offered
		:param onAnswer: called with the choice of the user, DownloadMode.ASK to put it off
		"""
		# Translators: The title of the window that offers to download the recordings of words
		super().__init__(parent, title=_("Recordings of words for Wortly"), style=DIALOG_STYLE)
		self._onAnswer = onAnswer
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: The question about the recordings, {size} is e.g. "19 word sets, 58 MB"
		question = _(
			"Do you want to download the recordings of German words with a female and a male voice? "
			"To download: {size}. Later the add-on will download new and corrected recordings itself.",
		)
		# NVDA reads this text when the dialog is opened
		text = wx.StaticText(self, label=question.format(size=describeSize(archives)))
		text.Wrap(self.FromDIP(_TEXT_WIDTH))
		helper.addItem(text)
		buttons = helper.addDialogDismissButtons(guiHelper.ButtonHelper(wx.HORIZONTAL))
		# Translators: The button that downloads the recordings of words
		self.downloadButton: wx.Button = buttons.addButton(self, label=_("&Download"))
		self.downloadButton.Bind(wx.EVT_BUTTON, lambda event: self._answer(DownloadMode.YES))
		# Translators: The button that puts the download of the recordings off until the next day
		self.laterButton: wx.Button = buttons.addButton(self, id=wx.ID_CANCEL, label=_("&Later"))
		self.laterButton.Bind(wx.EVT_BUTTON, lambda event: self.Close())
		# Translators: The button that refuses the download of the recordings
		self.neverButton: wx.Button = buttons.addButton(self, label=_("Do &not offer again"))
		self.neverButton.Bind(wx.EVT_BUTTON, lambda event: self._answer(DownloadMode.NO))
		self.downloadButton.SetDefault()
		self.SetEscapeId(wx.ID_CANCEL)
		self.Bind(wx.EVT_CLOSE, lambda event: self._answer(DownloadMode.ASK))
		mainSizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(mainSizer)
		self.CentreOnScreen()
		self.downloadButton.SetFocus()

	def _answer(self, mode: DownloadMode) -> None:
		"""Destroy the dialog and tell the choice."""
		self.Destroy()
		self._onAnswer(mode)


class ProgressDialog(wx.Dialog):
	"""Shows that the recordings are being downloaded.

	The progress window of NVDA can't be closed and blocks the other windows of NVDA, but the signals are the same.
	"""

	def __init__(self, parent: wx.Window | None, onHide: Callable[[], None]) -> None:
		"""Create the dialog and start the signals.

		:param parent: the parent window
		:param onHide: called when the user closes the dialog, the download goes on
		"""
		# Translators: The title of the window that offers to download the recordings of words
		super().__init__(parent, title=_("Recordings of words for Wortly"), style=DIALOG_STYLE)
		self._onHide = onHide
		self._signalCount = 0
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: The text of the window shown during the download of the recordings
		text = _("Downloading the recordings of words. It may take a few minutes.")
		helper.addItem(wx.StaticText(self, label=text))
		buttons = helper.addDialogDismissButtons(guiHelper.ButtonHelper(wx.HORIZONTAL))
		# Translators: The button that closes the window of the download, but does not stop the download
		label = _("&Continue in the background")
		self.hideButton: wx.Button = buttons.addButton(self, id=wx.ID_CANCEL, label=label)
		self.hideButton.Bind(wx.EVT_BUTTON, lambda event: self.Close())
		self.hideButton.SetDefault()
		self.SetEscapeId(wx.ID_CANCEL)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		mainSizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(mainSizer)
		self.CentreOnScreen()
		self.hideButton.SetFocus()
		self._timer = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self.onTimer, self._timer)
		self._timer.Start(SIGNAL_INTERVAL)

	def _getSignals(self) -> str:
		"""Get the kind of signals chosen in NVDA for progress bars: off, beep, speak or both."""
		options = getNvdaConfig("presentation")["progressBarUpdates"]
		isHeard = self.IsActive() or options["reportBackgroundProgressBars"]
		return str(options["progressBarOutputMode"]) if isHeard else "off"

	def onTimer(self, event: wx.TimerEvent) -> None:
		"""Signal that the download goes on.

		:param event: the event of the timer
		"""
		signals = self._getSignals()
		self._signalCount += 1
		if signals in ("beep", "both"):
			tones.beep(440, 40)
		if signals in ("speak", "both") and self._signalCount % _SIGNALS_PER_MESSAGE == 0:
			# Translators: Spoken periodically during the download of the recordings
			ui.message(_("Please wait"))

	def onClose(self, event: wx.CloseEvent) -> None:
		"""Hide the dialog, the user does not want to wait.

		:param event: the closing event
		"""
		self._destroy()
		self._onHide()

	def done(self) -> None:
		"""Destroy the dialog, the download is over."""
		if self._getSignals() in ("beep", "both"):
			tones.beep(1760, 40)
		self._destroy()

	def _destroy(self) -> None:
		self._timer.Stop()
		self.Destroy()


class RecordingsDownloader:
	"""Keeps the recordings up to date. The network is used only in a separate thread.

	Only the default folder is changed: another one chosen by the user belongs to the user.
	"""

	def __init__(self, windows: WindowManager) -> None:
		"""Plan the first check soon after the start of NVDA.

		:param windows: the windows of the add-on, the offer never interrupts them
		"""
		super().__init__()
		self._windows = windows
		self._schedule = DailySchedule(getDataFolder() / STATE_FILE)
		# Also read in the other thread
		self._isTerminated = threading.Event()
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
		self._timer = core.callLater(START_DELAY, self._tick)

	def terminate(self) -> None:
		"""Stop everything. A running request ends itself later, and its result is ignored."""
		self._isTerminated.set()
		if self._timer is not None:
			self._timer.Stop()
		self._closeProgress()

	def downloadNow(self, isAnswerExpected: bool = True) -> None:
		"""Download at once what is absent or has been changed.

		:param isAnswerExpected: whether to tell the user that there is nothing to download or that the check failed
		"""
		if not shouldWriteToDisk() or isAddonPendingRemove():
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

	def _tick(self) -> None:
		"""Do what it is time for."""
		if self._isTerminated.is_set():
			return
		if self._message:
			self._announce(self._message)
		if not self._isAllowed():
			self._offered = ()
		elif self._offered:
			self._offer(self._offered)
		elif not self._isWorking and not self._isOffering and self._schedule.isDue():
			self._check()
		self._plan()

	def _plan(self) -> None:
		"""Start the timer again, a shorter one if something waits for the other windows."""
		if self._timer is not None:
			self._timer.Stop()
		isWaiting = self._offered or self._message
		self._timer = core.callLater(WAIT_INTERVAL if isWaiting else TICK_INTERVAL, self._tick)

	@staticmethod
	def _isAllowed() -> bool:
		"""Whether the add-on may look for recordings itself."""
		return (
			bool(getOption("downloadRecordings") != DownloadMode.NO.value)
			and getRecordingsFolder() == getDefaultRecordingsFolder()
			and shouldWriteToDisk()
			and not isAddonPendingRemove()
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
		self._isOffering = True
		self._windows.show(
			DownloadDialog(getMainFrame(), archives, self._onAnswer),
		)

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
