# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Deletes the downloaded recordings when the add-on is removed.

NVDA calls onUninstall() after its restart, before the speech and the windows are ready,
so the user can't be asked here. That is why only what can be downloaded again is deleted.
The modules of the add-on can't be imported here either.
"""

import json
import os
from pathlib import Path

import addonHandler
import config
from logHandler import log
from NVDAState import WritePaths

# The same as in configuration.py, sound/recordings.py, background/archives.py and background/downloader.py
_ADDON_NAME = "wortly"
_DESCRIPTION_FILE = "audio.json"
_ORIGIN_FILE = "archive.json"
_STATE_FILE = "recordings.json"


def _isUpdate() -> bool:
	"""Whether a new version replaces this one: NVDA also calls onUninstall() for the old version."""
	path = Path(addonHandler.getCodeAddon().path)
	pending = path.with_name(path.name + addonHandler.ADDON_PENDINGINSTALL_SUFFIX)
	return pending.exists()


def _deleteSet(setFolder: Path) -> None:
	"""Delete the recordings of a downloaded set, but not the files added there by the user."""
	description = json.loads((setFolder / _DESCRIPTION_FILE).read_bytes())
	names = {
		item["file"] for kinds in description["files"].values() for items in kinds.values() for item in items
	}
	for name in names:
		# The description is not trusted: nothing outside this folder may be deleted
		if Path(name).name == name and name.lower().endswith((".mp3", ".wav")):
			(setFolder / name).unlink(missing_ok=True)
	(setFolder / _DESCRIPTION_FILE).unlink()
	(setFolder / _ORIGIN_FILE).unlink()


def _getRecordingsFolder(dataFolder: Path) -> Path:
	"""The default folder with recordings, the same as in configuration.py."""
	localFolder = os.environ.get("LOCALAPPDATA")
	if localFolder and config.isInstalledCopy():
		return Path(localFolder) / _ADDON_NAME / "audio"
	return dataFolder / "audio"


def deleteRecordings(dataFolder: Path) -> None:
	"""Delete the downloaded recordings, but not the progress and not the sets put there by the user.

	:param dataFolder: the folder of the add-on in the user configuration of NVDA
	"""
	folder = _getRecordingsFolder(dataFolder)
	for origin in list(folder.rglob(_ORIGIN_FILE)):
		try:
			_deleteSet(origin.parent)
		except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
			log.warning(f"Unable to delete the recordings in {origin.parent}: {error!r}")
	# The deepest folders are the first
	for path in sorted(folder.rglob("*"), reverse=True):
		_deleteEmptyFolder(path)
	_deleteEmptyFolder(folder)
	_deleteEmptyFolder(folder.parent)
	try:
		# So the recordings are offered at once if the add-on is installed again
		(dataFolder / _STATE_FILE).unlink(missing_ok=True)
	except OSError as error:
		log.warning(f"Unable to delete {_STATE_FILE}: {error}")


def _deleteEmptyFolder(folder: Path) -> None:
	if folder.is_dir():
		try:
			folder.rmdir()
		except OSError:
			# It has files of the user
			pass


def onUninstall() -> None:
	"""Called by NVDA when the add-on is removed or replaced with another version."""
	if not _isUpdate():
		deleteRecordings(Path(WritePaths.configDir) / _ADDON_NAME)
