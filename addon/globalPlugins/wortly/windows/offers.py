# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The windows that the add-on opens itself: the offers, the reminder and the progress of the download."""

from collections.abc import Callable, Sequence
from typing import override

import tones
import ui
import wx

from ..background.releases import Release, RecordingsArchive
from ..configuration import ADDON_VERSION, DownloadMode, getNvdaConfig
from ..translation import _, ngettext
from .base import DETAILS_FIELD_SIZE, BaseDialog

# In milliseconds, between the signals of the download
SIGNAL_INTERVAL = 1000
# Speech instead of the beeps is not so frequent
_SIGNALS_PER_MESSAGE = 10
# In pixels
_TEXT_WIDTH = 500


def _describeSize(archives: Sequence[RecordingsArchive]) -> str:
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


class DownloadDialog(BaseDialog):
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
		super().__init__(parent, _("Recordings of words for Wortly"), lambda: onAnswer(DownloadMode.ASK))
		# Translators: The question about the recordings, {size} is e.g. "19 word sets, 58 MB"
		question = _(
			"Do you want to download the recordings of German words with a female and a male voice? "
			"To download: {size}. Later the add-on will download new and corrected recordings itself.",
		)
		text = self._addText(question.format(size=_describeSize(archives)))
		text.Wrap(self.FromDIP(_TEXT_WIDTH))
		buttons = self._addButtonRow()
		self.downloadButton = self._addButton(
			buttons,
			# Translators: The button that downloads the recordings of words
			_("&Download"),
			lambda: self._answer(lambda: onAnswer(DownloadMode.YES)),
		)
		# Translators: The button that puts the download of the recordings off until the next day
		self.laterButton = self._addCloseButton(buttons, _("&Later"), wx.ID_CANCEL)
		self.neverButton = self._addButton(
			buttons,
			# Translators: The button that refuses the download of the recordings
			_("Do &not offer again"),
			lambda: self._answer(lambda: onAnswer(DownloadMode.NO)),
		)
		self.downloadButton.SetDefault()
		self._complete(self.downloadButton)


class ProgressDialog(BaseDialog):
	"""Shows that the recordings are being downloaded.

	The progress window of NVDA can't be closed and blocks the other windows of NVDA, but the signals are the same.
	"""

	def __init__(self, parent: wx.Window | None, onHide: Callable[[], None]) -> None:
		"""Create the dialog and start the signals.

		:param parent: the parent window
		:param onHide: called when the user closes the dialog, the download goes on
		"""
		# Translators: The title of the window that offers to download the recordings of words
		super().__init__(parent, _("Recordings of words for Wortly"), onHide)
		self._signalCount = 0
		# Translators: The text of the window shown during the download of the recordings
		self._addText(_("Downloading the recordings of words. It may take a few minutes."))
		# Translators: The button that closes the window of the download, but does not stop the download
		label = _("&Continue in the background")
		self.hideButton = self._addCloseButton(self._addButtonRow(), label, wx.ID_CANCEL)
		self.hideButton.SetDefault()
		self._complete(self.hideButton)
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

	@override
	def onClose(self, event: wx.CloseEvent) -> None:
		"""Hide the dialog, the user does not want to wait.

		:param event: the closing event
		"""
		self._timer.Stop()
		super().onClose(event)

	def done(self) -> None:
		"""Destroy the dialog, the download is over."""
		if self._getSignals() in ("beep", "both"):
			tones.beep(1760, 40)
		self._timer.Stop()
		self.Destroy()


class UpdateDialog(BaseDialog):
	"""Offers a newer version of the add-on."""

	def __init__(
		self,
		parent: wx.Window | None,
		release: Release,
		onUpdate: Callable[[], None],
		onClosed: Callable[[], None],
	) -> None:
		"""Create the dialog.

		:param parent: the parent window
		:param release: the newer version
		:param onUpdate: called to update, instead of onClosed
		:param onClosed: called when the user puts the update off
		"""
		# Translators: The title of the window that offers a newer version of the add-on
		super().__init__(parent, _("Update of the add-on Wortly"), onClosed)
		# Translators: The question about the update, {current} and {new} are versions, e.g. 0.1.0
		question = _("There is a new version of Wortly. Do you want to update from {current} to {new}?")
		self._addText(question.format(current=ADDON_VERSION, new=release.version))
		if release.notes:
			self.notesField = self._addReadOnlyField(
				# Translators: The label of the read-only field with the changes in the newer version
				_("&What's new:"),
				DETAILS_FIELD_SIZE,
				release.notes,
			)
		buttons = self._addButtonRow()
		# Translators: The button that installs the newer version of the add-on
		self.updateButton = self._addButton(buttons, _("&Update"), lambda: self._answer(onUpdate))
		# Translators: The button that puts the update of the add-on off until the next daily check
		self.laterButton = self._addCloseButton(buttons, _("&Later"), wx.ID_CANCEL)
		self.updateButton.SetDefault()
		self._complete(self.updateButton)


class ReminderDialog(BaseDialog):
	"""Reminds of the training and offers to open the add-on."""

	def __init__(self, parent: wx.Window | None, message: str, onAnswer: Callable[[bool], None]) -> None:
		"""Create the dialog.

		:param parent: the parent window
		:param message: the text of the reminder
		:param onAnswer: called when the dialog is closed, with whether to open the add-on
		"""
		# Translators: The title of the window that reminds of the training
		super().__init__(parent, _("Reminder of Wortly"), lambda: onAnswer(False))
		self._addText(message)
		buttons = self._addButtonRow()
		self.openButton = self._addButton(
			buttons,
			# Translators: The button of the reminder that opens the add-on
			_("&Open Wortly"),
			lambda: self._answer(lambda: onAnswer(True)),
		)
		self._addCloseButton(buttons)
		self.openButton.SetDefault()
		self._complete(self.openButton)
