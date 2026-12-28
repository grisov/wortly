# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The greeting is played the first times when the add-on is opened, and stops when the user goes on."""

from unittest.mock import MagicMock, patch

from unit.wortly.windows.test_manager import WindowTestCase
from wortlySupport import module, options

greeting = module("greeting")


class TestGreeting(WindowTestCase):
	def setUp(self):
		super().setUp()
		self.file = self.folder / "greeting.wav"
		self.file.touch()
		self.player, self.play = MagicMock(), MagicMock()
		self.enterContext(patch.object(greeting, "GREETING_FILE", self.file))
		self.enterContext(patch.object(greeting.nvwave, "playWaveFile", self.play))
		self.enterContext(patch.object(greeting.nvwave, "fileWavePlayer", self.player))

	def test_only_the_first_times(self):
		for count in (1, 2, 3, 3, 3):
			self.manager.open()
			self.window.Close()
			self.assertEqual(self.play.call_count, count)
		self.play.assert_called_with(str(self.file))
		self.assertEqual((options["greetingCount"], self.player.stop.call_count), (3, 3))

	def test_stops_in_the_next_window_and_does_not_return_with_the_start_dialog(self):
		self.manager.open()
		self.player.stop.assert_not_called()
		self.click(self.window.browseButton)
		self.player.stop.assert_called_once()
		self.window.Close()
		self.assertEqual(self.play.call_count, 1)

	def test_stops_with_nvda(self):
		self.manager.open()
		self.manager.terminate()
		self.player.stop.assert_called_once()

	def test_without_the_file_or_with_a_damaged_one(self):
		self.play.side_effect = OSError("no device")
		self.manager.open()
		self.window.Close()
		self.file.unlink()
		self.manager.open()
		self.assertEqual((self.play.call_count, options["greetingCount"]), (1, 0))
