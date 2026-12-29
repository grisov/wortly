# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The greeting is played once, before the first opening of the add-on. The window opens a second after it."""

import wave
from unittest.mock import MagicMock, patch

from unit.wortly.windows.test_manager import WindowTestCase
from wortlySupport import module, state

greeting, windows = module("greeting"), module("manager")


class TestGreeting(WindowTestCase):
	def setUp(self):
		super().setUp()
		self.file = self.folder / "greeting.wav"
		with wave.open(str(self.file), "wb") as writer:
			writer.setparams((2, 2, 1000, 0, "NONE", ""))
			writer.writeframes(bytes(4 * 2500))
		self.player, self.play, self.timer = MagicMock(), MagicMock(), MagicMock()
		self.enterContext(patch.object(greeting, "GREETING_FILE", self.file))
		self.enterContext(patch.object(greeting.nvwave, "playWaveFile", self.play))
		self.enterContext(patch.object(greeting.nvwave, "fileWavePlayer", self.player))
		self.enterContext(patch.object(greeting.wx, "CallLater", self.timer))

	def restart(self):
		"""Imitate the next start of NVDA."""
		self.manager = windows.WindowManager()

	def test_window_opens_a_second_after_the_only_greeting(self):
		self.manager.open()
		self.play.assert_called_once_with(str(self.file))
		self.assertEqual((len(self.shown), self.manager.isBusy), (0, True))
		(delay, finish), _options = self.timer.call_args
		self.assertEqual(delay, 3500)
		finish()
		self.assertEqual(len(self.shown), 1)
		self.window.Close()
		self.assertFalse(self.manager.isBusy)
		self.manager.open()
		self.assertEqual((len(self.shown), self.play.call_count), (2, 1))
		self.window.Close()
		self.restart()
		self.manager.open()
		self.assertEqual((len(self.shown), self.play.call_count), (3, 1))

	def test_greeting_is_not_repeated_until_the_restart_if_it_is_not_saved(self):
		def openTwice():
			self.manager.open()
			self.manager.open()
			self.window.Close()
			self.manager.open()
			self.window.Close()

		state.canWrite = False
		openTwice()
		self.assertEqual((len(self.shown), self.play.call_count), (2, 1))
		self.assertFalse((self.folder / "greeting.json").exists())
		state.canWrite = True
		self.restart()
		with patch.object(greeting.TimeFile, "write", return_value=False):
			openTwice()
		self.assertEqual((len(self.shown), self.play.call_count), (4, 2))

	def test_error_of_the_audio_device_does_not_stop_the_add_on(self):
		self.player.stop.side_effect = OSError("the device is disconnected")
		self.manager.open()
		self.timer.call_args.args[1]()
		self.assertEqual(len(self.shown), 1)
		self.window.Close()
		self.assertFalse(self.manager.isBusy)
		(self.folder / "greeting.json").unlink()
		self.restart()
		self.manager.open()
		self.manager.terminate()
		self.assertEqual((self.player.stop.call_count, self.manager.isBusy), (2, False))

	def test_message_of_nvda_at_the_end_of_the_greeting(self):
		self.manager.open()
		with (
			patch.object(windows.MessageDialog, "blockingInstancesExist", return_value=True),
			patch.object(windows.MessageDialog, "focusBlockingInstances", create=True) as focus,
		):
			self.timer.call_args.args[1]()
		focus.assert_called_once()
		self.assertEqual((len(self.shown), self.manager.isBusy), (0, False))
		self.manager.open()
		self.assertEqual((len(self.shown), self.play.call_count), (1, 1))

	def test_second_press_skips_the_greeting(self):
		self.manager.open()
		self.manager.open()
		self.assertEqual((len(self.shown), self.play.call_count), (1, 1))
		self.player.stop.assert_called_once()
		self.timer.return_value.Stop.assert_called_once()

	def test_training_skips_the_greeting(self):
		self.manager.open()
		self.manager.startDaily()
		self.assertEqual(len(self.shown), 1)
		self.timer.return_value.Stop.assert_called_once()

	def test_nothing_opens_after_nvda_exits(self):
		self.manager.open()
		self.manager.terminate()
		self.player.stop.assert_called_once()
		self.timer.return_value.Stop.assert_called_once()

	def test_window_opens_at_once_without_the_greeting(self):
		def openAndClose():
			count = len(self.shown)
			self.manager.open()
			self.assertEqual(len(self.shown), count + 1)
			self.window.Close()

		self.play.side_effect = OSError("no device")
		openAndClose()
		self.play.side_effect = None
		with patch.object(greeting.nvwave, "fileWavePlayer", None):
			openAndClose()
		self.file.write_bytes(b"damaged")
		openAndClose()
		self.file.unlink()
		openAndClose()
		self.timer.assert_not_called()
		self.assertFalse((self.folder / "greeting.json").exists())
