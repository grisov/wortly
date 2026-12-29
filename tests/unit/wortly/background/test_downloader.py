# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The offer to download the recordings, the daily check and the download on request. The network is never used."""

import os
import sys
import types
import unittest
from datetime import datetime
from unittest.mock import patch

from unit.wortly.windows.test_manager import WindowTestCase
from unit.wortly.background.test_updater import FakeProgress, FakeThread, FakeTimer
from wortlySupport import REAL_WX, beeps, dialogs, messages, module, options, progressBars, state
from wortlySupport.case import LANGUAGES, loadTranslations

downloader, background, releases = module("downloader"), module("tasks"), module("releases")
configuration, windows = module("configuration"), module("manager")
ARCHIVES = [releases.RecordingsArchive(setId, "https://github.com/x", 3_000_000, "x") for setId in ("a1/arzt", "verben/a")]


class FakeProgressDialog(FakeProgress):
	def __init__(self, parent, onHide):
		super().__init__()
		self.hide = onHide

	def Show(self):
		pass

	def Raise(self):
		pass


class TestDownloader(WindowTestCase):
	def setUp(self):
		super().setUp()
		for place in (downloader, configuration):
			self.enterContext(patch.object(place, "getDataFolder", lambda: self.folder / "wortly"))
		self.timers, self.calls, FakeThread.threads = [], [], []
		self.enterContext(patch.object(background, "core", types.SimpleNamespace(callLater=self.callLater)))
		self.enterContext(patch.object(background.threading, "Thread", FakeThread))
		self.enterContext(patch.object(background.wx, "CallAfter", lambda function, *args: self.calls.append((function, args))))
		self.clock = types.SimpleNamespace(now=1_800_000_000.0)
		clock = types.SimpleNamespace(time=lambda: self.clock.now, monotonic=lambda: self.clock.now)
		self.enterContext(patch.object(background, "time", clock))
		self.enterContext(patch.object(downloader, "getMainFrame", lambda: self.parent))
		self.enterContext(patch.object(downloader.DownloadDialog, "Show", lambda dialog: self.shown.append(dialog), create=True))
		self.enterContext(patch.object(downloader.DownloadDialog, "Raise", lambda dialog: None, create=True))
		self.published, self.outdated, self.checks, self.downloads = ARCHIVES, ARCHIVES, 0, []
		self.enterContext(patch.object(downloader, "WORDS_FOLDER", windows.WORDS_FOLDER))
		self.enterContext(patch.object(downloader, "findArchives", self.findArchives))
		self.enterContext(patch.object(downloader, "selectOutdated", self.selectOutdated))
		self.enterContext(patch.object(downloader, "downloadAll", self.downloadAll))
		self.progress = []
		self.enterContext(patch.object(downloader, "ProgressDialog", self.createProgress))
		self.downloader = downloader.RecordingsDownloader(self.manager)

	def createProgress(self, *args):
		self.progress.append(FakeProgressDialog(*args))
		return self.progress[-1]

	def callLater(self, delay, action):
		self.timers.append(FakeTimer(delay, action))
		return self.timers[-1]

	def findArchives(self, version, isCancelled):
		self.checks += 1
		if isinstance(self.published, Exception):
			raise self.published
		return self.published

	def selectOutdated(self, folder, archives, setIds):
		self.assertEqual(folder, self.folder / "wortly/audio")
		self.assertIn("a1/arzt", setIds)
		return list(self.outdated)

	def downloadAll(self, folder, archives, version, isCancelled):
		self.downloads.append(list(archives))
		if isinstance(self.outdated, Exception):
			raise self.outdated
		self.outdated = []

	def work(self):
		while FakeThread.threads or self.calls:
			while FakeThread.threads:
				FakeThread.threads.pop(0).run()
			while self.calls:
				function, args = self.calls.pop(0)
				function(*args)

	def tick(self, hours=0.0):
		self.clock.now += hours * 3600
		timer = self.timers[-1]
		self.assertFalse(timer.isStopped)
		self.assertEqual(sum(not item.isStopped for item in self.timers[1:]), min(1, len(self.timers) - 1))
		timer.action()
		self.work()

	def test_offer_and_download(self):
		self.tick()
		dialog = self.window
		self.assertIsInstance(dialog, downloader.DownloadDialog)
		self.assertIn("2 word sets, 6 MB", dialog.GetChildren()[0].GetLabel().replace("\n", " "))
		self.assertIs(dialog.GetDefaultItem(), dialog.downloadButton)
		self.assertEqual(self.downloads, [])
		self.click(dialog.downloadButton)
		# No training may be started until the end
		self.assertIs(self.manager._window, self.progress[0])
		self.assertFalse(self.progress[0].isDone)
		self.work()
		self.assertTrue(self.progress[0].isDone)
		self.assertEqual((options["downloadRecordings"], self.downloads), ("yes", [ARCHIVES]))
		self.assertEqual((dialogs, messages), (["The recordings of words for Wortly are downloaded"], []))
		self.assertFalse(self.manager.isBusy)
		# Later the changes are downloaded without any questions, only the result is spoken once
		self.tick(hours=23)
		self.assertEqual(self.checks, 2)
		self.outdated = ARCHIVES[:1]
		self.tick(hours=2)
		self.assertEqual((self.downloads[1:], len(dialogs), len(self.shown), len(self.progress)), ([ARCHIVES[:1]], 1, 1, 1))
		self.assertEqual(messages, ["The recordings of words for Wortly are updated: 1 word set."])
		self.tick(hours=25)
		self.assertEqual(len(messages), 1)

	def test_later_and_never(self):
		self.tick()
		self.click(self.window.laterButton)
		self.assertEqual(options["downloadRecordings"], "ask")
		self.tick(hours=23)
		self.assertEqual(len(self.shown), 1)
		self.tick(hours=2)
		self.assertEqual(len(self.shown), 2)
		self.click(self.window.neverButton)
		self.assertEqual(options["downloadRecordings"], "no")
		self.tick(hours=50)
		self.assertEqual((self.checks, len(self.shown), self.downloads), (2, 2, []))

	def test_offer_waits_for_the_training(self):
		self.startTraining()
		self.tick()
		self.assertIsInstance(self.window, windows.TrainingDialog)
		self.assertEqual(self.timers[-1].delay, 30000)
		self.window.Close()
		self.tick()
		self.assertIsInstance(self.window, downloader.DownloadDialog)
		self.assertEqual((self.checks, self.timers[-1].delay), (1, 600000))

	def test_nothing_is_done_with_another_folder_or_without_permission(self):
		options["recordingsFolder"] = str(self.folder)
		self.tick()
		self.downloader.downloadNow()
		self.assertIn("only into the default folder", messages.pop())
		options["recordingsFolder"] = ""
		state.canWrite = False
		self.tick()
		self.downloader.downloadNow()
		self.assertIn("can not save", messages.pop())
		self.assertEqual((self.checks, FakeThread.threads), (0, []))

	def test_download_on_request(self):
		options["downloadRecordings"] = "no"
		self.downloader.downloadNow()
		self.downloader.downloadNow()
		self.assertEqual((len(FakeThread.threads), len(self.progress)), (1, 1))
		self.work()
		self.assertEqual((self.downloads, options["downloadRecordings"]), ([ARCHIVES], "no"))
		self.assertEqual(dialogs, ["The recordings of words for Wortly are downloaded"])
		self.downloader.downloadNow()
		self.work()
		self.assertEqual(dialogs[-1], "All recordings are already downloaded")
		self.published = []
		self.downloader.downloadNow()
		self.work()
		self.assertEqual(dialogs[-1], "There are no published recordings yet")

	def test_continue_in_the_background(self):
		self.downloader.downloadNow()
		self.progress[0].hide()
		self.assertFalse(self.manager.isBusy)
		self.startTraining()
		messages.clear()
		self.work()
		self.assertEqual((self.downloads, dialogs, messages), ([ARCHIVES], [], []))
		self.window.Close()
		self.tick()
		self.assertEqual((dialogs, messages), ([], ["The recordings of words for Wortly are downloaded"]))

	def test_progress_is_shown_again(self):
		self.downloader.downloadNow()
		self.progress[0].hide()
		self.downloader.downloadNow()
		self.assertEqual((len(FakeThread.threads), len(self.progress)), (1, 2))
		self.work()
		self.assertTrue(self.progress[1].isDone)
		self.assertEqual(len(dialogs), 1)

	def test_switching_on_is_quiet_if_there_is_nothing_to_download(self):
		options["downloadRecordings"] = "yes"
		self.outdated = []
		self.downloader.downloadNow(isAnswerExpected=False)
		self.work()
		self.published = OSError("no connection")
		self.downloader.downloadNow(isAnswerExpected=False)
		self.work()
		self.assertEqual((self.checks, dialogs, messages, self.progress), (2, [], [], []))
		self.published, self.outdated = ARCHIVES, ARCHIVES
		self.downloader.downloadNow(isAnswerExpected=False)
		self.work()
		self.assertEqual((self.downloads, len(self.progress)), ([ARCHIVES], 1))
		self.assertEqual(dialogs, ["The recordings of words for Wortly are downloaded"])

	def test_daily_check_is_quiet(self):
		options["downloadRecordings"] = "yes"
		self.outdated = []
		for day in range(1, 4):
			self.tick(hours=25)
			self.assertEqual((self.checks, dialogs, messages, self.progress, self.shown), (day, [], [], [], []))

	def test_result_waits_for_the_training(self):
		self.startTraining()
		self.downloader.downloadNow()
		self.assertEqual((messages, self.progress), (["The recordings are being downloaded in the background"], []))
		messages.clear()
		self.work()
		self.tick()
		self.assertEqual((messages, self.timers[-1].delay), ([], 30000))
		self.window.Close()
		self.tick()
		self.assertEqual(messages, ["The recordings of words for Wortly are downloaded"])
		self.tick()
		self.assertEqual(len(messages), 1)

	def test_background_update_is_told_after_the_training(self):
		options["downloadRecordings"] = "yes"
		self.startTraining()
		messages.clear()
		self.tick()
		self.assertEqual((self.downloads, messages, self.timers[-1].delay), ([ARCHIVES], [], 30000))
		self.window.Close()
		self.tick()
		self.assertEqual(messages, ["The recordings of words for Wortly are updated: 2 word sets."])
		self.assertEqual((dialogs, self.progress), ([], []))

	def test_failed_background_update_is_quiet(self):
		options["downloadRecordings"] = "yes"
		with patch.object(downloader, "downloadAll", side_effect=OSError("no connection")):
			self.tick()
		self.assertEqual((messages, dialogs), ([], []))

	def test_state(self):
		self.assertEqual(downloader.describeState(), "Last check: not completed yet. Last update: not downloaded yet.")
		folder = configuration.getDefaultRecordingsFolder()
		for setId, day in (("a1/arzt", 24), ("verben/a", 26)):
			file = folder / setId / "archive.json"
			file.parent.mkdir(parents=True)
			file.write_text("{}", encoding="utf-8")
			moment = datetime(2026, 12, day, 8, 5).timestamp()
			os.utime(file, (moment, moment))
		self.clock.now = datetime(2026, 12, 27, 0, 4).timestamp()
		self.outdated = []
		self.tick()
		self.assertEqual(downloader.describeState(), "Last check: 27.12.2026 00:04. Last update: 26.12.2026 08:05.")
		options["downloadRecordings"] = "no"
		self.assertTrue(downloader.describeState().endswith("26.12.2026 08:05. The automatic download is switched off."))

	def test_state_tells_why_nothing_is_downloaded(self):
		options["downloadRecordings"] = "no"
		# Also true with the own recordings of the user in the default folder
		self.assertEqual(
			downloader.describeState(),
			"The add-on has not downloaded any recordings. To download them, press the button “Download the recordings now”.",
		)
		options["recordingsFolder"] = str(self.folder)
		self.assertIn("Another folder is chosen", downloader.describeState())

	def test_failures(self):
		self.published = OSError("no connection")
		self.tick()
		self.tick(hours=0.5)
		self.assertEqual((self.checks, messages), (1, []))
		self.tick(hours=0.6)
		self.assertEqual(self.checks, 2)
		self.downloader.downloadNow()
		self.work()
		self.assertIn("Not all recordings", dialogs[-1])
		self.assertTrue(self.progress[-1].isDone)

	def test_terminate(self):
		self.tick()
		self.downloader.terminate()
		self.manager.terminate()
		self.assertEqual((options["downloadRecordings"], self.timers[-1].isStopped), ("ask", True))
		self.assertFalse((self.folder / "wortly/recordings.json").exists())

	def test_terminate_during_the_request(self):
		self.timers[-1].action()
		self.downloader.terminate()
		self.work()
		self.assertEqual((self.shown, self.downloads), ([], []))

	def test_interrupted_download_continues_after_the_restart(self):
		self.outdated = []
		self.tick()
		self.outdated = ARCHIVES
		options["downloadRecordings"] = "yes"
		self.downloader.downloadNow()
		# The check is over, the download has begun
		FakeThread.threads.pop().run()
		function, args = self.calls.pop()
		function(*args)
		self.downloader.terminate()
		self.assertTrue(self.progress[-1].isDone)
		FakeThread.threads.clear()
		self.downloader = downloader.RecordingsDownloader(self.manager)
		self.timers = self.timers[-1:]
		self.tick()
		self.assertEqual((self.downloads, len(self.progress)), ([ARCHIVES], 1))

	def test_access_keys(self):
		self.tick()
		labels = [child.GetLabel() for child in self.window.GetChildren() if "&" in child.GetLabel()]
		for texts in (labels, *([loadTranslations(language)[label] for label in labels] for language in LANGUAGES)):
			self.assertEqual(len({text[text.index("&") + 1].lower() for text in texts}), 3, texts)

	def test_plugin_connects_the_settings(self):
		panel = module("settings").WortlySettingsPanel
		plugin = sys.modules["wortly"].GlobalPlugin()
		with patch.object(plugin._downloader, "downloadNow") as download:
			panel.onDownload(False)
			self.work()
		download.assert_called_once_with(False)
		plugin.terminate()
		self.assertIsNone(panel.onDownload)
		self.assertTrue(plugin._downloader._isTerminated.is_set())


@unittest.skipUnless(REAL_WX, "needs wxPython")
class TestProgressDialog(WindowTestCase):
	def setUp(self):
		super().setUp()
		self.hidden = []
		self.isActive = True
		self.enterContext(patch.object(downloader.ProgressDialog, "IsActive", lambda dialog: self.isActive, create=True))
		self.dialog = downloader.ProgressDialog(self.parent, lambda: self.hidden.append(1))

	def signal(self, count=1):
		beeps.clear()
		messages.clear()
		for _number in range(count):
			self.dialog.onTimer(None)
		return len(beeps), len(messages)

	def test_signals_follow_the_options_of_nvda(self):
		for mode, expected in (("beep", (20, 0)), ("speak", (0, 2)), ("both", (20, 2)), ("off", (0, 0))):
			progressBars["progressBarOutputMode"] = mode
			self.assertEqual(self.signal(20), expected, mode)
		progressBars["progressBarOutputMode"] = "beep"
		self.isActive = False
		self.assertEqual(self.signal(), (0, 0))
		progressBars["reportBackgroundProgressBars"] = True
		self.assertEqual(self.signal(), (1, 0))

	def test_hide(self):
		self.assertEqual(self.dialog.GetEscapeId(), self.dialog.hideButton.GetId())
		self.assertIs(self.dialog.GetDefaultItem(), self.dialog.hideButton)
		self.assertTrue(self.dialog._timer.IsRunning())
		timer = self.dialog._timer
		self.click(self.dialog.hideButton)
		self.assertEqual((self.hidden, timer.IsRunning(), beeps), ([1], False, []))

	def test_done(self):
		self.dialog.done()
		self.assertEqual((self.hidden, beeps), ([], [1760]))
