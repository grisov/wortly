# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Offers to update the add-on: checks once a day whether there is a newer version, asks the user and installs it."""

import os
import tempfile
from pathlib import Path
from typing import Any, cast, override

import addonHandler
import gui
from addonStore.install import installAddon
from gui.addonGui import promptUserForRestart
from gui.message import DisplayableError, MessageDialog
from logHandler import log

from ..configuration import (
	ADDON_NAME,
	ADDON_SUMMARY,
	ADDON_VERSION,
	getDataFolder,
	getOption,
)
from ..storage import canSaveFiles
from ..translation import _
from ..windows.base import getMainFrame
from ..windows.manager import WindowManager
from ..windows.offers import UpdateDialog
from .releases import RELEASES_PAGE, Release, UpdateError, download, findUpdate, parseVersion
from .tasks import DailySchedule, PeriodicTask, isDialogOpen, runInBackground

# The time of the last successful check, in the folder of the add-on
STATE_FILE = "updates.json"
# In milliseconds: after the start of NVDA, between the looks at the clock,
# and between the attempts to show the dialog while another window is open
START_DELAY = 30 * 1000
TICK_INTERVAL = 10 * 60 * 1000
WAIT_INTERVAL = 30 * 1000


class Updater(PeriodicTask):
	"""Checks for updates and installs them. The network is used only in a separate thread."""

	def __init__(self, windows: WindowManager) -> None:
		"""Plan the first check soon after the start of NVDA.

		:param windows: the windows of the add-on, the update never interrupts them
		"""
		super().__init__(START_DELAY)
		self._windows = windows
		self._schedule = DailySchedule(getDataFolder() / STATE_FILE)
		self._isChecking = False
		# From the offer until the user puts it off or the update ends, there are no checks in this time
		self._isOffering = False
		# The found version until it can be offered
		self._release: Release | None = None
		self._progressDialog: Any = None

	@override
	def terminate(self) -> None:
		"""Stop everything and close the progress window."""
		super().terminate()
		self._closeProgress()

	@override
	def _look(self) -> None:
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

	@override
	def _getInterval(self) -> int:
		return WAIT_INTERVAL if self._release else TICK_INTERVAL

	@staticmethod
	def _isAllowed() -> bool:
		"""Whether the user wants the updates and this copy of NVDA can install them now."""
		return bool(getOption("checkUpdates")) and canSaveFiles()

	def _onChecked(self, release: Release | None) -> None:
		self._isChecking = False
		self._schedule.succeed()
		# The option may be switched off or the add-on removed during the request
		if release and self._isAllowed():
			self._offer(release)
			if self._release:
				# It is not shown yet: try again sooner
				self._plan()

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
		self._windows.show(
			UpdateDialog(getMainFrame(), release, lambda: self._update(release), self._endOffer),
		)
		# Not before: if the window fails, the offer is made again later
		self._isOffering = True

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
