# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The progress in one file, to continue learning on another computer."""

from collections.abc import Callable
from datetime import date
from pathlib import Path

import wx
from gui.message import MessageDialog
from logHandler import log

from ..configuration import ADDON_SUMMARY
from ..storage import Storage
from ..translation import _


def _askFile(parent: wx.Window, title: str, style: int, name: str = "") -> Path | None:
	"""Ask for a file.

	:param parent: the parent window
	:param title: the title of the dialog
	:param style: whether the file is opened or saved
	:param name: the suggested name
	:return: the file, None if the user cancels
	"""
	# Translators: The type of the files in the dialog that saves or opens the progress
	wildcard = _("Progress of Wortly") + " (*.json)|*.json"
	with wx.FileDialog(parent, title, defaultFile=name, wildcard=wildcard, style=style) as dialog:
		return Path(dialog.GetPath()) if dialog.ShowModal() == wx.ID_OK else None


def exportProgress(storage: Storage, parent: wx.Window, isStopped: Callable[[], bool]) -> None:
	"""Save the progress, the own answers and the history into a file chosen by the user.

	:param storage: the data of the user
	:param parent: the parent window of the dialogs
	:param isStopped: whether the add-on was terminated while the file was being chosen
	"""
	file = _askFile(
		parent,
		# Translators: The title of the dialog that chooses the file for the progress
		_("Export the progress"),
		wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
		f"wortly-{date.today().isoformat()}.json",
	)
	if file is None or isStopped():
		return
	try:
		storage.exportAll(file)
	except OSError:
		log.error(f"Unable to export the progress to {file}", exc_info=True)
		# Translators: An error message
		message = _("The progress could not be exported. Try another folder.")
	else:
		message = _(
			# Translators: Shown when the progress is saved into a file
			"The progress is saved in the file {name}. Copy it to another computer "
			"and import it there in the statistics of Wortly.",
		).format(name=file.name)
	MessageDialog.alert(message, ADDON_SUMMARY, parent)


def importProgress(storage: Storage, parent: wx.Window, isStopped: Callable[[], bool]) -> bool:
	"""Add the progress from a file chosen by the user.

	:param storage: the data of the user
	:param parent: the parent window of the dialogs
	:param isStopped: whether the add-on was terminated while the file was being chosen
	:return: whether the progress may have changed
	"""
	# Translators: The title of the dialog that chooses the file with the progress of another computer
	file = _askFile(parent, _("Import progress"), wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
	if file is None or isStopped():
		return False
	try:
		result = storage.importAll(file)
	except OSError:
		log.error(f"Unable to import the progress from {file}", exc_info=True)
		# Translators: An error message
		MessageDialog.alert(_("The progress could not be imported."), ADDON_SUMMARY, parent)
		return True
	if result is None:
		# Translators: An error message
		MessageDialog.alert(_("This file has no progress of Wortly."), ADDON_SUMMARY, parent)
		return False
	if result.cards:
		# Translators: Shown after the import of the progress. A word is counted in each of its exercises
		message = _("Newer results are added from the file: {count}.").format(count=result.cards)
	else:
		# Translators: Shown after the import of the progress
		message = _("The file has no newer results than this computer.")
	if not result.isComplete:
		# Translators: Shown after the import of the progress
		message += " " + _(
			"A part of the file could not be read. Maybe it is from a newer version of Wortly.",
		)
	MessageDialog.alert(message, ADDON_SUMMARY, parent)
	return True
