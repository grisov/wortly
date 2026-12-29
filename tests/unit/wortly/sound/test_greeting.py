# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The greeting is played once, before the first opening of the add-on. The window opens a second after it."""

import wave
from unittest.mock import MagicMock, patch

from unit.wortly.windows.test_manager import WindowTestCase
from wortlySupport import module, options

greeting = module("greeting")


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
		self.assertEqual((len(self.shown), self.play.call_count, options["isGreetingPlayed"]), (2, 1, True))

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
		self.assertFalse(options["isGreetingPlayed"])
