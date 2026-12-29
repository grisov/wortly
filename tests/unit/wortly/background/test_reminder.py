# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The reminder of the training: when it comes, and that it does not disturb."""

import json
import types
import unittest
from datetime import datetime
from unittest.mock import patch

import wx
from unit.wortly.background.test_updater import FakeTimer, FakeWindows
from wortlySupport import REAL_WX, messages, module, options, state
from wortlySupport.case import AddonTestCase

reminder, background, TimeFile = module("reminder"), module("tasks"), module("storage").TimeFile
Interval = module("configuration").ReminderInterval
HOUR = 3600
# A usual evening
NOW = datetime(2026, 12, 24, 20).timestamp()


class RemindedWindows(FakeWindows):
	def __init__(self):
		super().__init__()
		self.counts, self.lastAnswer, self.opened = (12, 5), None, 0

	def countDaily(self):
		return self.counts

	def getLastAnswerTime(self):
		return self.lastAnswer

	def open(self):
		self.opened += 1


class TestReminder(AddonTestCase):
	def setUp(self):
		super().setUp()
		self.timers = []
		self.clock, self.idleTime = types.SimpleNamespace(now=NOW, passed=0.0), 60.0
		# Whether a key is pressed soon after the voice
		self.isHeard = True
		clock = types.SimpleNamespace(time=lambda: self.clock.now, monotonic=lambda: self.clock.passed)
		for name, value in (
			("getDataFolder", lambda: self.folder / "wortly"),
			("time", clock),
			("getIdleTime", self.getIdleTime),
			("getMainFrame", lambda: None),
			("isDialogOpen", lambda: False),
			("date", types.SimpleNamespace(today=lambda: datetime.fromtimestamp(self.clock.now).date(), fromtimestamp=lambda value: datetime.fromtimestamp(value).date())),
		):
			self.enterContext(patch.object(reminder, name, value))
		self.enterContext(patch.object(background, "core", types.SimpleNamespace(callLater=self.callLater)))
		self.windows = RemindedWindows()
		self.start()

	def start(self):
		self.reminder = reminder.Reminder(self.windows)
		self.addCleanup(reminder.speech.extensions.pre_speech.handlers.clear)

	def getIdleTime(self):
		return 1 if self.isHeard and self.reminder._spokenTime is not None else self.idleTime

	def callLater(self, delay, action):
		self.timers.append(FakeTimer(delay, action))
		return self.timers[-1]

	def tick(self, count=1):
		for _number in range(count):
			timer = self.timers.pop()
			self.clock.now += timer.delay / 1000
			self.clock.passed += timer.delay / 1000
			timer.action()

	def wait(self, hours):
		"""Let the time pass and give the reminder enough time to notice the silence."""
		self.clock.now += hours * HOUR
		self.clock.passed += hours * HOUR
		self.tick(10)

	def test_installed_today_then_once_a_day(self):
		self.wait(1)
		self.assertEqual(messages, [])
		self.wait(20)
		self.assertEqual(messages, ["It is time to practise German words with Wortly. To repeat: 12, new words: 5."])
		self.wait(5)
		self.assertEqual(len(messages), 1)
		self.wait(20)
		self.assertEqual(len(messages), 2)

	def test_time_of_the_last_reminder_is_kept(self):
		self.tick()
		self.wait(24)
		self.reminder.terminate()
		self.start()
		self.wait(1)
		self.assertEqual(len(messages), 1)

	def test_not_after_a_training(self):
		self.tick()
		self.clock.now += 24 * HOUR
		self.windows.lastAnswer = self.clock.now - HOUR
		self.wait(0)
		self.assertEqual(messages, [])
		self.wait(24)
		self.assertEqual(len(messages), 1)

	def test_nothing_to_learn(self):
		self.tick()
		self.windows.counts = 0, 0
		self.wait(24)
		self.assertEqual(messages, [])
		options["reminderInterval"] = "3hours"
		# New words are enough, but not twice on the same day
		self.windows.counts = 0, 5
		self.windows.lastAnswer = self.clock.now - 4 * HOUR
		self.wait(0)
		self.assertEqual(messages, [])
		self.windows.counts = 1, 5
		self.wait(0)
		self.assertEqual(len(messages), 1)

	def test_never(self):
		self.tick()
		options["reminderInterval"] = "never"
		self.wait(24 * 30)
		self.assertEqual(messages, [])

	def test_silence_is_awaited(self):
		self.tick()
		self.clock.now += 24 * HOUR
		state.isSpeaking = True
		self.tick(30)
		self.assertEqual(self.timers[-1].delay, reminder.WAIT_INTERVAL)
		state.isSpeaking = False
		self.tick(4)
		# A short message between the looks
		reminder.speech.extensions.pre_speech.notify()
		self.tick(4)
		self.assertEqual(messages, [])
		self.tick()
		self.assertEqual(len(messages), 1)
		self.tick()
		self.assertEqual(self.timers[-1].delay, reminder.TICK_INTERVAL)

	def remindUnheard(self):
		"""Let the voice remind when nobody is near the computer."""
		self.tick()
		self.isHeard = False
		self.clock.now += 24 * HOUR
		while not messages:
			self.tick()

	def test_nobody_has_heard(self):
		self.remindUnheard()
		self.assertEqual(self.timers[-1].delay, reminder.WAIT_INTERVAL)
		self.tick(6)
		self.assertEqual(self.timers[-1].delay, reminder.TICK_INTERVAL)
		self.wait(0)
		self.assertEqual(len(messages), 1)
		self.isHeard = True
		self.wait(0.5)
		self.assertEqual(len(messages), 2)
		# Now it is heard, so the next one comes as usual
		self.wait(3)
		self.assertEqual(len(messages), 2)
		self.wait(20)
		self.assertEqual(len(messages), 3)

	def test_reaction_is_awaited_after_the_end_of_the_voice(self):
		self.remindUnheard()
		state.isSpeaking = True
		self.tick(10)
		state.isSpeaking = False
		self.tick(3)
		self.idleTime = 1
		self.tick()
		self.idleTime = 60
		self.wait(3)
		self.assertEqual(len(messages), 1)

	def test_input_before_the_voice_is_not_a_reaction(self):
		self.idleTime = 12
		self.remindUnheard()
		for _number in range(6):
			self.idleTime += 2
			self.tick()
		self.wait(1)
		self.assertEqual(len(messages), 2)

	def test_unheard_after_a_restart_or_a_training(self):
		self.remindUnheard()
		self.tick(6)
		self.reminder.terminate()
		self.start()
		self.wait(0)
		self.assertEqual(len(messages), 2)
		self.windows.lastAnswer = self.clock.now
		self.wait(2)
		self.assertEqual(len(messages), 2)

	def test_user_types_or_is_away(self):
		self.tick()
		self.clock.now += 24 * HOUR
		for self.idleTime in (3, 600):
			self.tick(20)
			self.assertEqual(messages, [])
		self.idleTime = 20
		state.speechMode = 0
		self.tick(10)
		self.assertEqual(messages, [])
		state.speechMode = 2
		self.tick()
		self.assertEqual(len(messages), 1)

	def test_other_windows_are_not_disturbed(self):
		self.tick()
		self.windows.isBusy = True
		self.wait(24)
		self.windows.isBusy = False
		with patch.object(reminder, "isDialogOpen", lambda: True):
			self.tick(10)
		self.assertEqual(messages, [])
		self.tick()
		self.assertEqual(len(messages), 1)

	@unittest.skipUnless(REAL_WX, "needs wxPython")
	def test_window(self):
		app = wx.App.Get() or wx.App()
		self.addCleanup(lambda: app)
		options["reminderKind"] = "window"
		# It waits until the user is back
		self.idleTime = 9999
		self.tick()
		for opened in (0, 1):
			self.wait(24)
			dialog = self.windows.shown.pop()
			button = dialog.openButton if opened else dialog.FindWindow(wx.ID_CLOSE)
			event = wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId())
			button.GetEventHandler().ProcessEvent(event)
			self.assertFalse(self.windows.isBusy)
			self.assertEqual(self.windows.opened, opened)
		self.assertEqual((messages, self.windows.shown), ([], []))

	def test_nothing_after_the_end(self):
		self.tick()
		self.reminder.terminate()
		timer = self.timers[-1]
		self.assertTrue(timer.isStopped)
		timer.action()
		self.assertEqual(len(self.timers), 1)
		self.assertEqual(reminder.speech.extensions.pre_speech.handlers, [])


class TestTime(AddonTestCase):
	def test_periods(self):
		self.assertEqual(set(reminder.PERIODS), set(Interval) - {Interval.NEVER})

		def check(interval, since, now):
			return reminder.isPassed(reminder.PERIODS[interval], datetime(2026, *since).timestamp(), datetime(2026, *now).timestamp())

		self.assertFalse(check(Interval.THREE_HOURS, (3, 1, 10), (3, 1, 12, 59)))
		self.assertTrue(check(Interval.THREE_HOURS, (3, 1, 10), (3, 1, 13)))
		# A day is not 24 hours, but midnight does not begin a new one
		self.assertFalse(check(Interval.DAY, (3, 1, 21), (3, 2, 1)))
		self.assertTrue(check(Interval.DAY, (3, 1, 21), (3, 2, 8)))
		self.assertFalse(check(Interval.WEEK, (3, 1, 21), (3, 7, 22)))
		self.assertTrue(check(Interval.WEEK, (3, 1, 21), (3, 8, 8)))
		# The clock was wrong
		self.assertTrue(check(Interval.DAY, (3, 9, 8), (3, 2, 8)))

	def test_idle_time_of_windows(self):
		self.assertGreaterEqual(reminder.getIdleTime(), 0)
		self.assertLess(reminder.getIdleTime(), 60 * 24 * HOUR)

	def test_damaged_file(self):
		file = self.folder / "x.json"
		for content in ("", "[]", '{"lastCheck": null}'):
			file.write_text(content, encoding="utf-8")
			self.assertIsNone(TimeFile(file).read())
		TimeFile(file).write(5)
		self.assertEqual(json.loads(file.read_text(encoding="utf-8")), {"lastCheck": 5})
