# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Common parts of the tests: words, an audio player without a thread and a base class with a clean state."""

import re
import shutil
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from typing import Any

from . import (
	ROOT,
	beeps,
	brailled,
	copied,
	delayed,
	dialogAnswers,
	dialogs,
	errors,
	messages,
	module,
	options,
	players,
	progressBars,
	queued,
	refreshed,
	spoken,
	state,
	waitingCallbacks,
)

Word, Synonym = module("wordsets").Word, module("wordsets").Synonym
TODAY = date(2026, 12, 24)
# The translations of the interface
LANGUAGES = ("uk", "de", "be")


def loadTranslations(language: str) -> dict[str, str]:
	"""Get the translated texts of the add-on, only those written in one line and without plural forms."""
	text = (ROOT / f"addon/locale/{language}/LC_MESSAGES/nvda.po").read_text(encoding="utf-8")
	return dict(re.findall(r'^msgid "(.+)"\nmsgstr "(.+)"$', text, re.MULTILINE))


def makeWord(wordId: str, de: str, *uk: str, **attributes: Any) -> Any:
	"""Create a word, a noun if it has an article."""
	return Word(id=wordId, type="noun" if attributes.get("article") else "verb", de=de, translations=uk, **attributes)


ARZT = makeWord("arzt", "Arzt", "лікар", "доктор", article=("der",), deAlso=(Synonym("Doktor", ("der",)),))
PRAXIS = makeWord("praxis", "Praxis", "кабінет лікаря", article=("die",), deAlso=(Synonym("Ordination", ("die",)),))
KOEPFE = makeWord("koepfe", "Köpfe", "голови", article=("die",))
FIEBER = makeWord("fieber", "Fieber", "температура", article=("das",), hint="підвищена")
STRASSE = makeWord("strasse", "Straße", "вулиця", article=("die",))
JOGHURT = makeWord("joghurt", "Joghurt", "йогурт", article=("der", "das"))
HELFEN = makeWord("helfen", "helfen", "допомагати", "допомогти")
GEHEN = makeWord(
	"gehen",
	"gehen",
	"йти",
	"піти",
	forms={"present3": "geht", "preterite": "ging", "participle": "gegangen", "auxiliary": "sein"},
	conjugation={
		"present": (("gehe",), ("gehst",), ("geht",), ("gehen",), ("geht",), ("gehen",)),
		"preterite": (("ging",), ("gingst",), ("ging",), ("gingen",), ("gingt",), ("gingen",)),
	},
)
WORDS = (ARZT, KOEPFE, FIEBER, STRASSE, JOGHURT, HELFEN)


class Clock:
	"""The current day controlled by a test."""

	def __init__(self) -> None:
		self.today = TODAY

	def __call__(self) -> date:
		return self.today

	def advance(self, days: int) -> None:
		"""Go to a later day."""
		self.today += timedelta(days=days)


class FakeAudio:
	"""Stands for audio.GermanAudio in the tests of the trainer: records the texts."""

	def __init__(self) -> None:
		self.played: list[str] = []
		self.files: list[Any] = []
		self.slow: list[bool] = []
		self.stops = 0
		self.isAvailable = True

	def play(self, files: Any, text: str, voiceId: str, isSlow: bool, onUnavailable: Any) -> None:
		self.files = list(files)
		self.slow.append(isSlow)
		if self.isAvailable:
			self.played.append(text)
		else:
			onUnavailable()

	def stop(self) -> None:
		self.stops += 1

	def terminate(self) -> None:
		self.stop()


class AddonTestCase(unittest.TestCase):
	"""Every test begins with the default options, an empty folder and nothing recorded."""

	def setUp(self) -> None:
		records = (spoken, brailled, waitingCallbacks, queued, delayed, dialogs, dialogAnswers, players, errors, refreshed, messages, beeps, copied)
		for record in records:
			record.clear()
		options.clear()
		progressBars.update(progressBarOutputMode="beep", reportBackgroundProgressBars=False)
		options.update(language="", voice="", recordingVoice="alternate", recordingsFolder="", downloadRecordings="ask", newWords=7, dailyLimit=40, correctMistakes=True, checkUpdates=True, reminderInterval="day", reminderKind="voice")
		state.speechMode, state.callbacks, state.canWrite, state.isInstalled = 2, True, True, False
		state.language, state.windowsLanguage, state.canCopy, state.isSpeaking = "uk", "en", True, False
		state.voiceLanguage, state.synthLanguages = "uk", ("en", "uk", "be")
		module("configuration").getDefaultRecordingsFolder.cache_clear()
		self.addCleanup(module("configuration").getDefaultRecordingsFolder.cache_clear)
		self.folder = Path(tempfile.mkdtemp(prefix="wortly-test-"))
		self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
		# The real one is only on the computer of the author
		self.enterContext(patch.object(module("greeting"), "GREETING_FILE", self.folder / "absent.wav"))
