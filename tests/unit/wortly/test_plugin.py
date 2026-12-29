# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The global plugin: what it adds to NVDA and removes from it."""

import sys
from unittest.mock import patch

from wortlySupport import addon, errors, module
from wortlySupport.case import AddonTestCase

settingsDialog = sys.modules["gui.settingsDialogs"].NVDASettingsDialog
trayIcon = sys.modules["gui"].mainFrame.sysTrayIcon


class TestPlugin(AddonTestCase):
	def setUp(self):
		super().setUp()
		trayIcon.reset_mock()

	def test_start_and_terminate(self):
		plugin = addon.GlobalPlugin()
		self.assertIn("wortly", sys.modules["config"].conf.spec)
		self.assertEqual(settingsDialog.categoryClasses, [module("settings").WortlySettingsPanel])
		trayIcon.toolsMenu.Append.assert_called_once()
		item = trayIcon.toolsMenu.Append.return_value
		self.assertFalse(plugin._updater._isTerminated.is_set())
		plugin.terminate()
		self.assertTrue(plugin._updater._isTerminated.is_set())
		self.assertEqual(settingsDialog.categoryClasses, [])
		trayIcon.toolsMenu.Remove.assert_called_once_with(item)
		self.assertTrue(plugin.isTerminated)
		self.assertEqual(module("audio").pre_speechCanceled.handlers, [])

	def test_failure_of_one_part_does_not_leave_the_others(self):
		plugin = addon.GlobalPlugin()
		with patch.object(plugin._reminder, "terminate", side_effect=RuntimeError("deleted")):
			plugin.terminate()
		plugin._reminder.terminate()
		self.assertTrue(plugin._updater._isTerminated.is_set())
		self.assertEqual(settingsDialog.categoryClasses, [])
		trayIcon.toolsMenu.Remove.assert_called_once()
		self.assertTrue(plugin.isTerminated)
		self.assertEqual(errors, ["Unable to remove a part of Wortly"])

	def test_the_command_and_the_menu_item_open_the_window(self):
		plugin = addon.GlobalPlugin()
		self.addCleanup(plugin.terminate)
		self.assertEqual(addon.GlobalPlugin.script_openWortly.__doc__, "Open Wortly")
		self.assertEqual(addon.GlobalPlugin.script_openWortly.gesture, "kb:NVDA+w")
		self.assertEqual(addon.GlobalPlugin.script_startDailyTraining.gesture, "kb:NVDA+i")
		with (
			patch.object(sys.modules["wx"], "CallAfter", lambda function: function()),
			patch.object(plugin._windows, "open") as opened,
		):
			plugin.script_openWortly(None)
			plugin.onMenuItem(None)
		self.assertEqual(opened.call_count, 2)

	def test_the_command_of_the_daily_training(self):
		plugin = addon.GlobalPlugin()
		self.addCleanup(plugin.terminate)
		with (
			patch.object(sys.modules["wx"], "CallAfter", lambda function: function()),
			patch.object(plugin._windows, "startDaily") as started,
		):
			plugin.script_startDailyTraining(None)
		started.assert_called_once_with()

	def test_secure_mode_replaces_the_plugin(self):
		with patch.object(sys.modules["globalVars"].appArgs, "secure", True):
			replaced = addon.disableInSecureMode(addon.GlobalPlugin)
		self.assertIs(replaced, sys.modules["globalPluginHandler"].GlobalPlugin)
		self.assertIs(addon.disableInSecureMode(addon.GlobalPlugin), addon.GlobalPlugin)
