# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The name, the summary, the options and the folders of the add-on."""

from collections.abc import MutableMapping
from pathlib import Path
from typing import Any, cast

import addonHandler
import config
from NVDAState import WritePaths

# The manifest of the add-on has no type annotations
_addon = cast(Any, addonHandler).getCodeAddon()
ADDON_NAME: str = _addon.name
ADDON_SUMMARY: str = _addon.manifest["summary"]

# The limits of the option "newWords"
MIN_NEW_WORDS = 1
MAX_NEW_WORDS = 20

# The options of the add-on in the NVDA configuration
confspec: dict[str, str] = {
	# The identifier of the German voice, empty to choose it automatically
	"voice": 'string(default="")',
	# The folder with recordings, empty for the default one, so a portable copy of NVDA can be moved
	"recordingsFolder": 'string(default="")',
	# The largest number of new words in a session
	"newWords": f"integer(default=7,min={MIN_NEW_WORDS},max={MAX_NEW_WORDS})",
}


def getNvdaConfig(section: str) -> MutableMapping[str, Any]:
	"""Get a section of the NVDA configuration in the current configuration profile.
	NVDA declares config.conf as None until the configuration is loaded, so its type is given here once.

	:param section: the name of the section, e.g. "audio"
	:return: the section of the configuration
	"""
	return cast(Any, config.conf)[section]


def getAddonConfig() -> MutableMapping[str, Any]:
	"""Get the options of the add-on in the current configuration profile.

	:return: the options of the add-on
	"""
	return getNvdaConfig(ADDON_NAME)


def getDataFolder() -> Path:
	"""Get the folder of the add-on in the user configuration of NVDA, it may not exist yet.

	:return: the folder with the progress
	"""
	return Path(WritePaths.configDir) / ADDON_NAME


def getDefaultRecordingsFolder() -> Path:
	"""Get the folder with recordings used unless the user chooses another one.

	:return: the default folder, it may not exist
	"""
	return getDataFolder() / "audio"


def getRecordingsFolder() -> Path:
	"""Get the folder with recordings.

	:return: the chosen folder or the default one, it may not exist
	"""
	folder: str = getAddonConfig()["recordingsFolder"]
	return Path(folder) if folder else getDefaultRecordingsFolder()
