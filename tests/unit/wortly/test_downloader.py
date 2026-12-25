# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The offer to download the recordings, the daily check and the download on request. The network is never used."""

import re
import sys
import types
from unittest.mock import patch

from unit.wortly.test_dialogs import WindowTestCase
from unit.wortly.test_updater import FakeThread, FakeTimer
from wortlySupport import messages, module, options, state

downloader, background, releases = module("downloader"), module("background"), module("releases")
configuration, windows = module("configuration"), module("dialogs")
ARCHIVES = [releases.RecordingsArchive(setId, "https://github.com/x", 3_000_000, "x") for setId in ("a1/arzt", "verben/a")]


class TestDownloader(WindowTestCase):
	def setUp(self):
		super().setUp()
		for place in (downloader, configuration):
			self.enterContext(patch.object(place, "getDataFolder", lambda: self.folder / "wortly"))
		self.timers, self.calls, FakeThread.threads = [], [], []
		self.enterContext(patch.object(downloader, "core", types.SimpleNamespace(callLater=self.callLater)))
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
		self.downloader = downloader.RecordingsDownloader(self.manager)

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
		self.work()
		self.assertEqual((options["downloadRecordings"], self.downloads), ("yes", [ARCHIVES]))
		self.assertEqual(messages, ["The recordings of words for Wortly are downloaded"])
		self.assertFalse(self.manager.isBusy)
		# Later the changes are downloaded without any questions and messages
		self.tick(hours=23)
		self.assertEqual(self.checks, 2)
		self.outdated = ARCHIVES[:1]
		self.tick(hours=2)
		self.assertEqual((self.downloads[1:], len(messages), len(self.shown)), ([ARCHIVES[:1]], 1, 1))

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
		self.assertEqual(len(FakeThread.threads), 1)
		self.work()
		self.assertEqual((self.downloads, options["downloadRecordings"]), ([ARCHIVES], "no"))
		self.assertEqual(messages[2:], ["The recordings of words for Wortly are downloaded"])
		self.downloader.downloadNow()
		self.work()
		self.assertEqual(messages[-1], "All recordings are already downloaded")
		self.published = []
		self.downloader.downloadNow()
		self.work()
		self.assertEqual(messages[-1], "There are no published recordings yet")

	def test_result_waits_for_the_training(self):
		self.downloader.downloadNow()
		self.startTraining()
		messages.clear()
		self.work()
		self.tick()
		self.assertEqual((messages, self.timers[-1].delay), ([], 30000))
		self.window.Close()
		self.tick()
		self.assertEqual(messages, ["The recordings of words for Wortly are downloaded"])
		self.tick()
		self.assertEqual(len(messages), 1)

	def test_failures(self):
		self.published = OSError("no connection")
		self.tick()
		self.tick(hours=0.5)
		self.assertEqual((self.checks, messages), (1, []))
		self.tick(hours=0.6)
		self.assertEqual(self.checks, 2)
		self.downloader.downloadNow()
		self.work()
		self.assertIn("Not all recordings", messages[-1])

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

	def test_access_keys(self):
		self.tick()
		labels = [child.GetLabel() for child in self.window.GetChildren() if "&" in child.GetLabel()]
		file = windows.WORDS_FOLDER.parent / "addon/locale/uk/LC_MESSAGES/nvda.po"
		translations = dict(re.findall(r'^msgid "(.+)"\nmsgstr "(.+)"$', file.read_text(encoding="utf-8"), re.MULTILINE))
		for texts in (labels, [translations[label] for label in labels]):
			self.assertEqual(len({text[text.index("&") + 1].lower() for text in texts}), 3, texts)

	def test_plugin_connects_the_settings(self):
		panel = module("settings").WortlySettingsPanel
		plugin = sys.modules["wortly"].GlobalPlugin()
		self.assertEqual(panel.onDownload, plugin._downloader.downloadNow)
		plugin.terminate()
		self.assertIsNone(panel.onDownload)
		self.assertTrue(plugin._downloader._isTerminated.is_set())
