# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Helps to learn German words with flashcards and spaced repetition:
speaks a word in Ukrainian or plays it in German and checks the answer typed by the user.
"""

from collections.abc import Callable
from typing import Any, cast, override

import addonHandler
import config
import globalPluginHandler
import wx
from globalVars import appArgs
from gui.settingsDialogs import NVDASettingsDialog
from inputCore import InputGesture
from logHandler import log
from scriptHandler import script

from . import translation
from .background.downloader import RecordingsDownloader
from .background.reminder import Reminder
from .background.updater import Updater
from .configuration import ADDON_NAME, ADDON_SUMMARY, confspec
from .translation import _
from .windows.base import getMainFrame
from .windows.manager import WindowManager
from .windows.settings import WortlySettingsPanel

# The texts are translated only when they are used, so the modules above may be imported before this
translation.load(cast(Any, addonHandler).getCodeAddon().getTranslationsInstance())


def disableInSecureMode[PluginT: type[globalPluginHandler.GlobalPlugin]](decoratedCls: PluginT) -> PluginT:
	"""Replace the global plugin with an empty one in the secure mode of NVDA (e.g. on the logon screen).

	:param decoratedCls: the global plugin of the add-on
	:return: the global plugin to use, the empty base class in the secure mode
	"""
	# appArgs of NVDA has no type annotations
	if cast(Any, appArgs).secure:
		# The empty base class stands for the plugin: NVDA only creates it and calls its methods
		return cast(PluginT, globalPluginHandler.GlobalPlugin)
	return decoratedCls


def describeScript[ScriptT: Callable[..., None]](
	description: str,
	gesture: str | None = None,
) -> Callable[[ScriptT], ScriptT]:
	"""Make a method a command of NVDA. The decorator of NVDA has no type annotations.

	:param description: the name of the command in the NVDA input gestures dialog
	:param gesture: the default gesture, the user can change it in the same dialog
	:return: the decorator
	"""
	return cast(Callable[[ScriptT], ScriptT], script(description=description, gesture=gesture))


@disableInSecureMode
class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	"""The entry point of the add-on in NVDA."""

	# The category of the commands of the add-on in the NVDA "Input gestures" dialog
	scriptCategory: str = ADDON_SUMMARY

	def __init__(self, *args: Any, **kwargs: Any) -> None:
		"""Initialize the add-on when NVDA starts or the plugins are reloaded."""
		super().__init__(*args, **kwargs)
		cast(Any, config.conf).spec[ADDON_NAME] = confspec
		self._windows = WindowManager()
		self._updater = Updater(self._windows)
		self._downloader = RecordingsDownloader(self._windows)
		self._reminder = Reminder(self._windows)
		# After the settings dialog is closed, if the download is switched on with its button OK
		WortlySettingsPanel.onDownload = lambda isAnswerExpected: wx.CallAfter(
			self._downloader.downloadNow,
			isAnswerExpected,
		)
		NVDASettingsDialog.categoryClasses.append(WortlySettingsPanel)
		self._trayIcon = getMainFrame().sysTrayIcon
		self._menuItem: wx.MenuItem = self._trayIcon.toolsMenu.Append(
			wx.ID_ANY,
			# Translators: The item of the NVDA menu, Tools
			_("&Wortly..."),
			# Translators: The description of the item of the NVDA menu
			_("Learn German words"),
		)
		self._trayIcon.Bind(wx.EVT_MENU, self.onMenuItem, self._menuItem)

	@override
	def terminate(self) -> None:
		"""Remove everything added to NVDA. A failure of one part does not leave the others there."""
		for remove in (
			self._reminder.terminate,
			self._updater.terminate,
			self._downloader.terminate,
			self._windows.terminate,
			self._removeMenuItem,
			self._removeSettings,
		):
			try:
				remove()
			except Exception:
				log.error("Unable to remove a part of Wortly", exc_info=True)
		super().terminate()

	def _removeMenuItem(self) -> None:
		self._trayIcon.Unbind(wx.EVT_MENU, source=self._menuItem)
		self._trayIcon.toolsMenu.Remove(self._menuItem)
		self._menuItem.Destroy()

	@staticmethod
	def _removeSettings() -> None:
		WortlySettingsPanel.onDownload = None
		NVDASettingsDialog.categoryClasses.remove(WortlySettingsPanel)

	def onMenuItem(self, event: wx.CommandEvent) -> None:
		"""Open the add-on from the NVDA menu.

		:param event: the event of the menu item
		"""
		# After the menu is closed and the focus has returned from it
		wx.CallAfter(self._windows.open)

	# Translators: The name of the command in the NVDA input gestures dialog
	@describeScript(_("Start today's training of Wortly"))
	def script_startDailyTraining(self, gesture: InputGesture) -> None:
		"""Begin today's training without the start dialog."""
		wx.CallAfter(self._windows.startDaily)

	# Translators: The name of the command in the NVDA input gestures dialog
	@describeScript(_("Open Wortly"), gesture="kb:NVDA+w")
	def script_openWortly(self, gesture: InputGesture) -> None:
		"""Open the window of the add-on."""
		wx.CallAfter(self._windows.open)
