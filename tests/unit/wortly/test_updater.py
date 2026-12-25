# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The daily check for updates, its dialog and the installation. The network is never used."""

import json
import re
import sys
import threading
import time
import types
from pathlib import Path
from unittest.mock import patch

from unit.wortly.test_dialogs import WindowTestCase, controls
from wortlySupport import dialogs, errors, module, options, state
from wortlySupport.case import AddonTestCase

updater, releases, windows, background = (module(name) for name in ("updater", "releases", "dialogs", "background"))
installAddon = sys.modules["addonStore.install"].installAddon
promptUserForRestart = sys.modules["gui.addonGui"].promptUserForRestart
RELEASE = releases.Release("0.2.0", "News", "https://github.com/x", 5, None)
REAL_THREAD = threading.Thread
DAY = 24 * 60 * 60


def makePackage(name="wortly", version="0.2.0"):
	return json.dumps({"name": name, "version": version}).encode()


class FakeTimer:
	def __init__(self, delay, action):
		self.delay, self.action = delay, action
		self.isStopped = False

	def Stop(self):
		self.isStopped = True


class FakeThread:
	"""Runs only when the test asks."""

	threads = []

	def __init__(self, target, name, daemon):
		assert daemon
		self.run = target

	def start(self):
		self.threads.append(self)


class FakeWindows:
	def __init__(self):
		self.isBusy = False
		self.shown = []

	def show(self, window):
		self.isBusy = True
		self.shown.append(window)

	def occupy(self, window):
		self.isBusy = True

	def release(self):
		self.isBusy = False


class FakeProgress:
	def __init__(self, *args):
		self.isDone = False

	def done(self):
		self.isDone = True


class UpdaterMixin:
	"""Replaces the time, the timers, the threads and the network."""

	def prepare(self):
		self.enterContext(patch.object(updater, "getDataFolder", lambda: self.folder / "wortly"))
		self.timers, FakeThread.threads = [], []
		self.enterContext(patch.object(updater, "core", types.SimpleNamespace(callLater=self.callLater)))
		self.enterContext(patch.object(background.threading, "Thread", FakeThread))
		# What is waiting for the main thread
		self.calls = []
		self.enterContext(patch.object(background.wx, "CallAfter", lambda function, *args: self.calls.append((function, args))))
		self.clock = types.SimpleNamespace(now=1_800_000_000.0, passed=1000.0)
		clock = types.SimpleNamespace(time=lambda: self.clock.now, monotonic=lambda: self.clock.passed)
		self.enterContext(patch.object(background, "time", clock))
		self.found, self.package, self.checks = None, makePackage(), 0
		self.enterContext(patch.object(updater, "findUpdate", self.findUpdate))
		self.enterContext(patch.object(updater, "download", lambda release, version, isCancelled: self.give(self.package)))
		self.progress = []
		self.enterContext(patch.object(updater.gui, "IndeterminateProgressDialog", self.createProgress, create=True))
		for mock in (installAddon, promptUserForRestart):
			mock.reset_mock(side_effect=True)

	def callLater(self, delay, action):
		self.timers.append(FakeTimer(delay, action))
		return self.timers[-1]

	def createProgress(self, *args):
		self.progress.append(FakeProgress())
		return self.progress[-1]

	@staticmethod
	def give(value):
		if isinstance(value, Exception):
			raise value
		return value

	def findUpdate(self, version, isCancelled):
		self.assertEqual(version, "0.1.0")
		self.checks += 1
		return self.give(self.found)

	def work(self):
		"""Let the threads and then the main thread finish."""
		while FakeThread.threads or self.calls:
			while FakeThread.threads:
				FakeThread.threads.pop(0).run()
			while self.calls:
				function, args = self.calls.pop(0)
				function(*args)

	def tick(self, hours=0.0):
		"""Let the time pass and the timer work."""
		self.clock.now += hours * 3600
		self.clock.passed += hours * 3600
		timer = self.timers[-1]
		self.assertFalse(timer.isStopped)
		timer.action()
		self.work()


class TestSchedule(UpdaterMixin, AddonTestCase):
	def setUp(self):
		super().setUp()
		self.prepare()
		self.enterContext(patch.object(updater, "UpdateDialog", lambda parent, release, *actions: (release, *actions)))
		self.windows = FakeWindows()
		self.updater = updater.Updater(self.windows)

	def restart(self):
		self.updater.terminate()
		self.windows = FakeWindows()
		self.updater = updater.Updater(self.windows)

	def test_once_a_day(self):
		self.assertEqual((self.checks, self.timers[0].delay), (0, 30000))
		self.tick()
		self.assertEqual(self.checks, 1)
		for _number in range(5):
			self.tick(hours=1)
		self.restart()
		self.tick()
		self.assertEqual(self.checks, 1)
		self.tick(hours=18.9)
		self.assertEqual(self.checks, 1)
		self.tick(hours=0.2)
		self.assertEqual(self.checks, 2)
		self.assertEqual((self.windows.shown, dialogs, errors), ([], [], []))

	def test_only_one_check_at_a_time(self):
		self.timers[-1].action()
		self.timers[-1].action()
		self.assertEqual(len(FakeThread.threads), 1)

	def test_damaged_time_means_check_now(self):
		file = self.folder / "wortly/updates.json"
		file.parent.mkdir()
		for number, text in enumerate(
      (
       b"", b"{", b"\xff", b"[]", b"{}", b'{"lastCheck": null}', b'{"lastCheck": "x"}', b'{"lastCheck": NaN}', b"[" * 100000,
       b'{"lastCheck": 1' + b"0" * 400 + b"}", json.dumps({"lastCheck": self.clock.now + 60}).encode(),
      ), 1,
  ):
			file.write_bytes(text)
			self.tick()
			self.assertEqual(self.checks, number, text[:30])
			self.assertEqual(json.loads(file.read_bytes()), {"lastCheck": self.clock.now})

	def test_time_that_can_not_be_saved(self):
		(self.folder / "wortly").write_text("a file instead of the folder")
		self.tick()
		self.tick(hours=23)
		self.assertEqual(self.checks, 1)
		self.tick(hours=2)
		self.assertEqual(self.checks, 2)

	def test_failure_is_quiet_and_repeated_in_an_hour(self):
		for error in (OSError("no connection"), releases.UpdateError("x"), RuntimeError("x")):
			self.checks, self.found = 0, error
			self.tick(hours=25)
			self.tick(hours=0.5)
			self.assertEqual(self.checks, 1)
			self.tick(hours=0.6)
			self.assertEqual(self.checks, 2)
		self.found = RELEASE
		self.tick(hours=2)
		self.assertEqual(len(self.windows.shown), 1)
		self.assertEqual((dialogs, errors), ([], []))

	def test_no_check(self):
		addon = sys.modules["addonHandler"].getCodeAddon()
		options["checkUpdates"] = False
		self.tick()
		options["checkUpdates"] = True
		state.canWrite = False
		self.tick()
		state.canWrite = True
		with patch.object(addon, "isPendingRemove", True):
			self.tick()
		self.assertEqual(self.checks, 0)
		self.tick()
		self.assertEqual(self.checks, 1)

	def test_offer_waits_for_other_windows(self):
		self.found = RELEASE
		self.windows.isBusy = True
		self.tick()
		self.assertEqual(self.timers[-1].delay, 30000)
		self.windows.isBusy = False
		for name, owner in (("isModalMessageBoxActive", background), ("blockingInstancesExist", background.MessageDialog)):
			with patch.object(owner, name, lambda: True):
				self.tick()
				self.assertEqual(self.windows.shown, [])
		self.tick()
		self.assertEqual([window[0] for window in self.windows.shown], [RELEASE])
		self.assertEqual((self.checks, self.timers[-1].delay), (1, 600000))

	def test_waiting_offer_is_dropped_when_the_option_is_switched_off(self):
		self.found = RELEASE
		self.windows.isBusy = True
		self.tick()
		options["checkUpdates"] = False
		self.windows.isBusy = False
		self.tick()
		options["checkUpdates"] = True
		self.tick()
		self.assertEqual(self.windows.shown, [])

	def test_conditions_are_checked_again_after_the_request(self):
		self.found = RELEASE
		addon = sys.modules["addonHandler"].getCodeAddon()
		for place, name, value in ((options, "checkUpdates", False), (vars(state), "canWrite", False), (vars(addon), "isPendingRemove", True)):
			self.clock.now += 2 * DAY
			self.timers[-1].action()
			with patch.dict(place, {name: value}):
				self.work()
				self.assertEqual(self.windows.shown, [], name)
			# It is not kept for later either
			self.tick()
			self.assertEqual(self.windows.shown, [], name)
		self.tick(hours=25)
		self.assertEqual((self.checks, len(self.windows.shown)), (4, 1))

	def test_later_means_the_next_day(self):
		self.found = RELEASE
		self.tick()
		_release, _onUpdate, onClosed = self.windows.shown[-1]
		onClosed()
		self.tick(hours=23)
		self.assertEqual(len(self.windows.shown), 1)
		self.tick(hours=2)
		self.assertEqual(len(self.windows.shown), 2)

	def test_offer_open_for_days(self):
		self.found = RELEASE
		for answer in ("later", "failed update"):
			self.checks = 0
			self.windows.shown.clear()
			self.tick(hours=25)
			for _number in range(3):
				self.tick(hours=24)
			_release, onUpdate, onClosed = self.windows.shown[-1]
			if answer == "later":
				onClosed()
			else:
				self.package = OSError("no connection")
				onUpdate()
				# Neither during the download
				self.timers[-1].action()
				self.work()
				self.assertEqual(len(dialogs), 1)
			self.assertFalse(self.windows.isBusy)
			for _number in range(3):
				self.tick(hours=7)
			self.assertEqual((self.checks, len(self.windows.shown)), (1, 1), answer)
			self.tick(hours=4)
			self.assertEqual((self.checks, len(self.windows.shown)), (2, 2), answer)
			self.windows.shown[-1][2]()

	def test_exit_is_not_an_answer(self):
		self.found = RELEASE
		self.tick()
		_release, _onUpdate, onClosed = self.windows.shown[-1]
		self.clock.now += 3 * DAY
		self.updater.terminate()
		onClosed()
		self.restart()
		self.tick()
		self.assertEqual((self.checks, len(self.windows.shown)), (2, 1))

	def test_terminate(self):
		self.found = RELEASE
		# During the request
		self.timers[-1].action()
		self.updater.terminate()
		self.assertTrue(self.timers[-1].isStopped)
		self.work()
		# After the request, but before the main thread has got the answer
		self.updater = updater.Updater(self.windows)
		self.timers[-1].action()
		FakeThread.threads.pop().run()
		self.updater.terminate()
		self.work()
		self.assertEqual(self.windows.shown, [])
		count = len(self.timers)
		self.timers[-1].action()
		self.assertEqual((len(self.timers), self.checks), (count, 2))

	def test_terminate_does_not_wait_for_the_network(self):
		answer, started = threading.Event(), threading.Event()

		def findUpdate(version, isCancelled):
			started.set()
			answer.wait(10)

		with patch.object(background, "threading", types.SimpleNamespace(Thread=self.realThread)), patch.object(updater, "findUpdate", findUpdate):
			self.timers[-1].action()
			self.assertTrue(started.wait(10))
			begin = time.perf_counter()
			self.updater.terminate()
			self.assertLess(time.perf_counter() - begin, 1)
			answer.set()
			self.thread.join(10)
		self.assertEqual(self.calls, [])

	def realThread(self, **kwargs):
		self.thread = REAL_THREAD(**kwargs)
		return self.thread


class TestUpdate(UpdaterMixin, AddonTestCase):
	def setUp(self):
		super().setUp()
		self.prepare()
		self.enterContext(patch.object(updater, "UpdateDialog", lambda parent, release, *actions: (release, *actions)))
		self.windows = FakeWindows()
		self.updater = updater.Updater(self.windows)
		self.found = RELEASE
		self.files = []

	def accept(self):
		self.tick()
		self.windows.shown[-1][1]()
		self.assertTrue(self.windows.isBusy)

	def install(self, path):
		self.files.append((path, Path(path).read_bytes()))

	def assertFailed(self, text=""):
		self.assertEqual(len(dialogs), 1)
		self.assertIn("https://github.com/grisov/wortly/releases", dialogs[-1])
		self.assertIn(text, dialogs[-1])
		self.assertTrue(self.progress[-1].isDone)
		self.assertFalse(self.windows.isBusy)
		promptUserForRestart.assert_not_called()

	def test_update(self):
		installAddon.side_effect = self.install
		self.accept()
		self.assertFalse(self.progress[-1].isDone)
		self.work()
		(path, content), = self.files
		self.assertEqual(content, self.package)
		self.assertTrue(path.endswith(".nvda-addon"))
		self.assertFalse(Path(path).exists())
		self.assertTrue(self.progress[-1].isDone)
		self.assertFalse(self.windows.isBusy)
		promptUserForRestart.assert_called_once_with()
		self.assertEqual(dialogs, [])

	def test_failed_download(self):
		self.package = OSError("no connection")
		self.accept()
		self.work()
		self.assertFailed()
		installAddon.assert_not_called()

	def test_wrong_package(self):
		for package in (makePackage(name="other"), makePackage(version="0.3.0"), makePackage(version="x"), b"{}", b"\x00"):
			dialogs.clear()
			self.package = package
			before = set(Path(updater.tempfile.gettempdir()).glob("wortly-*.nvda-addon"))
			self.accept()
			self.work()
			self.assertFailed()
			installAddon.assert_not_called()
			self.assertEqual(set(Path(updater.tempfile.gettempdir()).glob("wortly-*.nvda-addon")) - before, set())
			self.clock.now += 2 * DAY

	def test_nvda_refuses_to_install(self):
		def refuse(path):
			self.install(path)
			raise updater.DisplayableError("Add-on not supported")

		installAddon.side_effect = refuse
		self.accept()
		self.work()
		self.assertFailed("Add-on not supported")
		self.assertFalse(Path(self.files[0][0]).exists())

	def test_terminate_during_the_download(self):
		self.accept()
		self.updater.terminate()
		self.assertTrue(self.progress[-1].isDone)
		self.work()
		installAddon.assert_not_called()

	def test_terminate_during_the_installation(self):
		installAddon.side_effect = lambda path: self.updater.terminate()
		self.accept()
		self.work()
		promptUserForRestart.assert_not_called()
		self.assertEqual(dialogs, [])


class TestDialog(UpdaterMixin, WindowTestCase):
	def setUp(self):
		super().setUp()
		self.prepare()
		self.enterContext(patch.object(updater, "getMainFrame", lambda: self.parent))
		self.enterContext(patch.object(updater.UpdateDialog, "Show", lambda dialog: self.shown.append(dialog), create=True))
		self.enterContext(patch.object(updater.UpdateDialog, "Raise", lambda dialog: None, create=True))
		self.updater = updater.Updater(self.manager)
		self.found = RELEASE

	def test_dialog(self):
		self.tick()
		dialog = self.window
		self.assertIsInstance(dialog, updater.UpdateDialog)
		text = dialog.GetChildren()[0].GetLabel()
		self.assertIn("Wortly", dialog.GetTitle())
		self.assertIn("update from 0.1.0 to 0.2.0?", text)
		self.assertEqual([type(control).__name__ for control in controls(dialog)], ["TextCtrl", "Button", "Button"])
		self.assertEqual(dialog.notesField.GetValue(), "News")
		self.assertFalse(dialog.notesField.IsEditable())
		self.assertIs(dialog.GetDefaultItem(), dialog.updateButton)
		self.assertEqual(dialog.GetEscapeId(), dialog.laterButton.GetId())
		self.click(dialog.laterButton)
		self.assertFalse(self.manager.isBusy)
		self.found = releases.Release("0.2.0", "", "", 5, None)
		self.tick(hours=25)
		self.assertEqual([type(control).__name__ for control in controls(self.window)], ["Button", "Button"])

	def test_training_is_not_interrupted(self):
		self.startTraining()
		self.tick()
		self.assertIsInstance(self.window, windows.TrainingDialog)
		self.window.Close()
		self.tick()
		self.assertIsInstance(self.window, updater.UpdateDialog)
		# Wortly does not open another window over the offer
		self.manager.open()
		self.assertIsInstance(self.window, updater.UpdateDialog)

	def test_no_training_during_the_update(self):
		with patch.object(FakeProgress, "Raise", lambda progress: None, create=True):
			self.tick()
			self.click(self.window.updateButton)
			self.assertIs(self.manager._window, self.progress[-1])
			count = len(self.shown)
			self.manager.open()
			self.assertEqual(len(self.shown), count)
			self.work()
			promptUserForRestart.assert_called_once_with()
			self.manager.open()
			self.assertIsInstance(self.window, windows.StartDialog)

	def test_terminate_closes_the_offer(self):
		self.tick()
		self.updater.terminate()
		self.manager.terminate()
		self.assertFalse(self.manager.isBusy)

	def test_access_keys(self):
		self.tick()
		labels = [child.GetLabel() for child in self.window.GetChildren()]
		labels = [label for label in labels if "&" in label]
		self.assertEqual(len(labels), 3)
		file = windows.WORDS_FOLDER.parent / "addon/locale/uk/LC_MESSAGES/nvda.po"
		translations = dict(re.findall(r'^msgid "(.+)"\nmsgstr "(.+)"$', file.read_text(encoding="utf-8"), re.MULTILINE))
		for texts in (labels, [translations[label] for label in labels]):
			self.assertEqual(len({text[text.index("&") + 1].lower() for text in texts}), 3, texts)
