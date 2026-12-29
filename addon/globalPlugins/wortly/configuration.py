# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The name, the summary, the options and the folders of the add-on."""

import gettext
import os
from collections.abc import MutableMapping
from enum import StrEnum
from functools import cache
from pathlib import Path
from typing import Any, cast

import addonHandler
import config
import languageHandler
from configobj.validate import ValidateError
from logHandler import log
from NVDAState import WritePaths

from . import translation
from .learning.wordsets import BASE_LANGUAGE, findLanguages

# The manifest of the add-on has no type annotations
_addon = cast(Any, addonHandler).getCodeAddon()
ADDON_NAME: str = _addon.name
ADDON_SUMMARY: str = _addon.manifest["summary"]
ADDON_VERSION: str = _addon.manifest["version"]

# The word sets of the add-on
WORDS_FOLDER = Path(__file__).parent / "words"
# The limits of the option "newWords"
MIN_NEW_WORDS = 1
MAX_NEW_WORDS = 20
# The limits of the option "dailyLimit"
MIN_DAILY_LIMIT = 10
MAX_DAILY_LIMIT = 200

# The value of the option "recordingVoice" when the voices take turns, the other values are RecordingVoice
ALTERNATE_VOICES = "alternate"


class DownloadMode(StrEnum):
	"""The values of the option "downloadRecordings": whether the add-on downloads the recordings itself."""

	ASK = "ask"
	YES = "yes"
	NO = "no"


class ReminderInterval(StrEnum):
	"""The values of the option "reminderInterval": how often to remind of the training."""

	NEVER = "never"
	THREE_HOURS = "3hours"
	SIX_HOURS = "6hours"
	DAY = "day"
	TWO_DAYS = "2days"
	THREE_DAYS = "3days"
	WEEK = "week"


class ReminderKind(StrEnum):
	"""The values of the option "reminderKind"."""

	VOICE = "voice"
	WINDOW = "window"


def _getChoiceSpec(values: type[StrEnum], default: StrEnum) -> str:
	"""Describe an option with several values for the NVDA configuration."""
	names = ", ".join(f'"{item.value}"' for item in values)
	return f'option({names}, default="{default.value}")'


# The options of the add-on in the NVDA configuration
confspec: dict[str, str] = {
	# The language of the add-on and of the translations of the words, empty to choose it automatically
	"language": 'string(default="")',
	# The identifier of the German voice, empty to choose it automatically
	"voice": 'string(default="")',
	# The voice of the recordings
	"recordingVoice": f'option("{ALTERNATE_VOICES}", "female", "male", default="{ALTERNATE_VOICES}")',
	# The folder with recordings, empty for the default one, so a portable copy of NVDA can be moved
	"recordingsFolder": 'string(default="")',
	# Whether to download the recordings, the user is asked at first
	"downloadRecordings": 'option("ask", "yes", "no", default="ask")',
	# The word set and the exercise chosen last time
	"wordSet": 'string(default="")',
	"exercise": 'string(default="")',
	# The largest number of new words in a session
	"newWords": f"integer(default=7,min={MIN_NEW_WORDS},max={MAX_NEW_WORDS})",
	# The largest number of questions in a session of today's training
	"dailyLimit": f"integer(default=40,min={MIN_DAILY_LIMIT},max={MAX_DAILY_LIMIT})",
	# Whether the right answer is to be typed after a mistake
	"correctMistakes": "boolean(default=True)",
	# Whether to look for a newer version of the add-on once a day
	"checkUpdates": "boolean(default=True)",
	# How often and in what way to remind of the training
	"reminderInterval": _getChoiceSpec(ReminderInterval, ReminderInterval.DAY),
	"reminderKind": _getChoiceSpec(ReminderKind, ReminderKind.VOICE),
}


def registerOptions() -> None:
	"""Describe the options to NVDA, before any of them is read."""
	cast(Any, config.conf).spec[ADDON_NAME] = confspec


def getNvdaConfig(section: str) -> MutableMapping[str, Any]:
	"""Get a section of the NVDA configuration in the current configuration profile.
	NVDA declares config.conf as None until the configuration is loaded, so its type is given here once.

	:param section: the name of the section, e.g. "audio"
	:return: the section of the configuration
	"""
	return cast(Any, config.conf)[section]


def getAddonConfig() -> MutableMapping[str, Any]:
	"""Get the options of the add-on in the current configuration profile, to change them.
	They are read with getOption().

	:return: the options of the add-on
	"""
	return getNvdaConfig(ADDON_NAME)


def getOption(name: str) -> Any:
	"""Get an option of the add-on in the current configuration profile.
	NVDA checks a value only when it is read, so a wrong one in a file edited by hand raises an error here.

	:param name: the name of the option, a key of confspec
	:return: the value, the default one if the saved one is not valid
	"""
	try:
		return getAddonConfig()[name]
	except ValidateError as error:
		log.warning(f"The default value of the option {name} is used: {error}")
		return cast(Any, config.conf).validator.get_default_value(confspec[name])


def getChosenLanguage() -> str:
	"""Get the language chosen in the settings for the add-on: its texts and the translations of the words.

	:return: the code of the language, empty to choose it automatically
	"""
	language: str = getOption("language")
	return language if language in findLanguages(WORDS_FOLDER) else ""


def getTranslationLanguage() -> str:
	"""Get the language into which the words are translated.

	:return: the chosen one, or that of NVDA or Windows; Ukrainian if there are no translations into them
	"""
	languages = findLanguages(WORDS_FOLDER)
	wanted = getChosenLanguage(), languageHandler.getLanguage(), languageHandler.getWindowsLanguage()
	codes = (language.split("_")[0] for language in wanted)
	return next((code for code in codes if code in languages), BASE_LANGUAGE)


def _getInterfaceLanguage(folder: Path) -> str:
	"""Get the language of the texts of the add-on if it differs from that of NVDA.

	NVDA has no translation into some languages of the add-on, e.g. Belarusian, so it is in English or in Russian
	when Windows is in that language.

	:param folder: the folder with the translations of the texts
	:return: the code of the language, empty for that of NVDA
	"""
	language = getChosenLanguage()
	if language or gettext.find("nvda", folder, [languageHandler.getLanguage()]):
		return language
	language = str(languageHandler.getWindowsLanguage()).split("_")[0]
	isOnlyHere = language in findLanguages(WORDS_FOLDER) and language not in languageHandler.listNVDALocales()
	return language if isOnlyHere else ""


def loadInterfaceTranslations() -> None:
	"""Load the texts of the add-on in the chosen or the automatic language."""
	folder = Path(_addon.path) / "locale"
	language = _getInterfaceLanguage(folder)
	if language:
		translation.load(gettext.translation("nvda", folder, [language], fallback=True))
	else:
		translation.load(_addon.getTranslationsInstance())


def isAddonPendingRemove() -> bool:
	"""Whether this version of the add-on works only until the restart of NVDA: the user removed it
	or another version is already installed.

	:return: whether NVDA is going to remove it
	"""
	return bool(_addon.isPendingRemove)


def getDataFolder() -> Path:
	"""Get the folder of the add-on in the user configuration of NVDA, it may not exist yet.

	:return: the folder with the progress
	"""
	return Path(WritePaths.configDir) / ADDON_NAME


@cache
def getDefaultRecordingsFolder() -> Path:
	"""Get the folder with recordings used unless the user chooses another one.
	NVDA copies its whole configuration for the logon screen, and Windows may synchronize it, so an installed copy
	keeps these large files, which can be downloaded again, in the local folder of the user.
	A portable copy leaves nothing on the computer.

	:return: the default folder, it may not exist
	"""
	localFolder = os.environ.get("LOCALAPPDATA")
	if localFolder and config.isInstalledCopy():
		return Path(localFolder) / ADDON_NAME / "audio"
	return getDataFolder() / "audio"


def getRecordingsFolder() -> Path:
	"""Get the folder with recordings.

	:return: the chosen folder or the default one, it may not exist
	"""
	folder: str = getOption("recordingsFolder")
	return Path(folder) if folder else getDefaultRecordingsFolder()
