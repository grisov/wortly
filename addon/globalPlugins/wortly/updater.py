# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Offers to update the add-on: checks once a day whether there is a newer version, asks the user and installs it."""

import os
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import addonHandler
import core
import gui
import wx
from addonStore.install import installAddon
from gui import guiHelper
from gui.addonGui import promptUserForRestart
from gui.message import DisplayableError, MessageDialog
from logHandler import log
from NVDAState import shouldWriteToDisk

from .background import DailySchedule, isDialogOpen, runInBackground
from .configuration import (
	ADDON_NAME,
	ADDON_SUMMARY,
	ADDON_VERSION,
	getDataFolder,
	getOption,
	isAddonPendingRemove,
)
from .dialogs import DETAILS_FIELD_SIZE, DIALOG_STYLE, WindowManager, getMainFrame
from .releases import RELEASES_PAGE, Release, UpdateError, download, findUpdate, parseVersion

try:
	addonHandler.initTranslation()
except addonHandler.AddonError:
	log.warning("Unable to init translations. This may be because the addon is running from NVDA scratchpad.")
_: Callable[[str], str]

# The time of the last successful check, in the folder of the add-on
STATE_FILE = "updates.json"
# In milliseconds: after the start of NVDA, between the looks at the clock,
# and between the attempts to show the dialog while another window is open
START_DELAY = 30 * 1000
TICK_INTERVAL = 10 * 60 * 1000
WAIT_INTERVAL = 30 * 1000


class UpdateDialog(wx.Dialog):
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
		super().__init__(parent, title=_("Update of the add-on Wortly"), style=DIALOG_STYLE)
		self._onUpdate, self._onClosed = onUpdate, onClosed
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: The question about the update, {current} and {new} are versions, e.g. 0.1.0
		question = _("There is a new version of Wortly. Do you want to update from {current} to {new}?")
		# NVDA reads this text when the dialog is opened
		helper.addItem(wx.StaticText(self, label=question.format(current=ADDON_VERSION, new=release.version)))
		if release.notes:
			self.notesField = helper.addLabeledControl(
				# Translators: The label of the read-only field with the changes in the newer version
				_("&What's new:"),
				wx.TextCtrl,
				value=release.notes,
				style=wx.TE_MULTILINE | wx.TE_READONLY,
				size=self.FromDIP(wx.Size(*DETAILS_FIELD_SIZE)),
			)
		buttons = helper.addDialogDismissButtons(guiHelper.ButtonHelper(wx.HORIZONTAL))
		# Translators: The button that installs the newer version of the add-on
		self.updateButton: wx.Button = buttons.addButton(self, label=_("&Update"))
		self.updateButton.Bind(wx.EVT_BUTTON, self.onUpdateButton)
		# Translators: The button that puts the update of the add-on off until the next daily check
		self.laterButton: wx.Button = buttons.addButton(self, id=wx.ID_CANCEL, label=_("&Later"))
		self.laterButton.Bind(wx.EVT_BUTTON, lambda event: self.Close())
		self.updateButton.SetDefault()
		self.SetEscapeId(wx.ID_CANCEL)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		mainSizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(mainSizer)
		self.CentreOnScreen()
		self.updateButton.SetFocus()

	def onUpdateButton(self, event: wx.CommandEvent) -> None:
		"""Begin the update.

		:param event: the event of the button
		"""
		# At first: this dialog must not become the owner of the next one, or Windows would destroy both
		self.Destroy()
		self._onUpdate()

	def onClose(self, event: wx.CloseEvent) -> None:
		"""Destroy the dialog.

		:param event: the closing event
		"""
		self._onClosed()
		self.Destroy()


class Updater:
	"""Checks for updates and installs them. The network is used only in a separate thread."""

	def __init__(self, windows: WindowManager) -> None:
		"""Plan the first check soon after the start of NVDA.

		:param windows: the windows of the add-on, the update never interrupts them
		"""
		super().__init__()
		self._windows = windows
		self._schedule = DailySchedule(getDataFolder() / STATE_FILE)
		# Also read in the other thread
		self._isTerminated = threading.Event()
		self._isChecking = False
		# From the offer until the user puts it off or the update ends, there are no checks in this time
		self._isOffering = False
		# The found version until it can be offered
		self._release: Release | None = None
		self._progressDialog: Any = None
		self._timer = core.callLater(START_DELAY, self._tick)

	def terminate(self) -> None:
		"""Stop everything. A running request ends itself later, and its result is ignored."""
		self._isTerminated.set()
		if self._timer is not None:
			self._timer.Stop()
		self._closeProgress()

	def _tick(self) -> None:
		"""Do what it is time for. A rare timer instead of a single long one also works after sleep
		and after a change of the clock or of the option."""
		if self._isTerminated.is_set():
			return
		if not self._isAllowed():
			self._release = None
		elif self._release:
			self._offer(self._release)
		elif not self._isChecking and not self._isOffering and self._schedule.isDue():
			self._isChecking = True
			runInBackground(
				lambda: findUpdate(ADDON_VERSION, self._isTerminated.is_set),
				self._onChecked,
				self._onCheckFailed,
				self._isTerminated,
			)
		self._timer = core.callLater(WAIT_INTERVAL if self._release else TICK_INTERVAL, self._tick)

	@staticmethod
	def _isAllowed() -> bool:
		"""Whether the user wants the updates and this copy of NVDA can install them now."""
		return bool(getOption("checkUpdates")) and shouldWriteToDisk() and not isAddonPendingRemove()

	def _onChecked(self, release: Release | None) -> None:
		self._isChecking = False
		self._schedule.succeed()
		# The option may be switched off or the add-on removed during the request
		if release and self._isAllowed():
			self._offer(release)
			if self._release and self._timer is not None:
				# It is not shown yet: try again sooner
				self._timer.Stop()
				self._timer = core.callLater(WAIT_INTERVAL, self._tick)

	def _onCheckFailed(self, error: Exception) -> None:
		self._isChecking = False
		self._schedule.fail()
		log.warning(f"Unable to check for updates of Wortly: {error!r}")

	def _offer(self, release: Release) -> None:
		"""Show the dialog, or keep the release until the other windows are closed."""
		if self._windows.isBusy or isDialogOpen():
			self._release = release
			return
		self._release = None
		self._isOffering = True
		self._windows.show(
			UpdateDialog(getMainFrame(), release, lambda: self._update(release), self._endOffer),
		)

	def _endOffer(self) -> None:
		"""Allow the other windows and the checks. The next one is in a day from now, however long the offer
		was open. When NVDA exits, the user has not answered, so the time is not changed."""
		self._windows.release()
		self._isOffering = False
		if not self._isTerminated.is_set():
			self._schedule.succeed()

	def _update(self, release: Release) -> None:
		"""Download the package, the progress is told by NVDA in the usual way."""
		self._progressDialog = cast(Any, gui).IndeterminateProgressDialog(
			getMainFrame(),
			# Translators: The title of the window with the progress of the update
			_("Update of the add-on Wortly"),
			# Translators: The text of the window with the progress of the update
			_("Downloading and installing the new version"),
		)
		# No training may be started now: NVDA is going to ask about its restart
		self._windows.occupy(self._progressDialog)
		runInBackground(
			lambda: download(release, ADDON_VERSION, self._isTerminated.is_set),
			lambda package: self._finish(release, package),
			self._reportFailure,
			self._isTerminated,
		)

	def _closeProgress(self) -> None:
		if self._progressDialog is not None:
			self._progressDialog.done()
			self._progressDialog = None
			self._endOffer()

	def _finish(self, release: Release, package: bytes) -> None:
		"""Install the downloaded package and offer to restart NVDA."""
		try:
			_install(release, package)
		except Exception as error:
			self._reportFailure(error)
			return
		# NVDA handles its events during the installation
		if not self._isTerminated.is_set():
			self._closeProgress()
			promptUserForRestart()

	def _reportFailure(self, error: Exception) -> None:
		if self._isTerminated.is_set():
			return
		log.warning(f"Unable to update Wortly: {error!r}")
		self._closeProgress()
		texts = [
			# Translators: An error message
			_("The add-on Wortly could not be updated."),
			# Translators: Added to a message that the update failed
			_("You can download the new version from this page: {address}").format(address=RELEASES_PAGE),
		]
		if isinstance(error, DisplayableError):
			# The explanation of NVDA
			texts.insert(1, error.displayMessage)
		MessageDialog.alert("\n".join(texts), ADDON_SUMMARY)


def _install(release: Release, package: bytes) -> None:
	"""Check that the package is the promised version of this add-on and install it.

	:raises DisplayableError: if NVDA can't install it
	:raises UpdateError: if it is something else
	"""
	handle, name = tempfile.mkstemp(prefix=f"{ADDON_NAME}-", suffix=".nvda-addon")
	file = Path(name)
	try:
		with os.fdopen(handle, "wb") as stream:
			stream.write(package)
		manifest = cast(Any, addonHandler).AddonBundle(name).manifest
		found = manifest["name"], parseVersion(manifest["version"])
		if found != (ADDON_NAME, parseVersion(release.version)):
			raise UpdateError(f"The package has {manifest['name']} {manifest['version']}")
		installAddon(cast(Any, name))
	finally:
		try:
			file.unlink()
		except OSError as error:
			log.warning(f"Unable to delete {file}: {error}")
