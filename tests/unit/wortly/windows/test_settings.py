# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The settings panel."""

import unittest
from unittest.mock import MagicMock, patch

from unit.wortly.windows.test_manager import WindowTestCase, controls
from wortlySupport import REAL_CONFIGOBJ, REAL_WX, module, options, state
from wortlySupport.case import loadTranslations

if REAL_WX:
	import wx

configuration = module("configuration")


class TestSettings(WindowTestCase):
	def createPanel(self, *voices):
		with patch.object(module("settings"), "getGermanVoices", lambda: list(voices)):
			return module("settings").WortlySettingsPanel(self.parent)

	def test_save(self):
		panel = self.createPanel(("id1", "Hedda"), ("id2", "Katja"))
		self.assertEqual(panel.voiceChoice.GetStrings(), ["Automatic", "Hedda", "Katja"])
		self.assertEqual(panel.newWordsField.GetValue(), 7)
		panel.voiceChoice.SetSelection(2)
		self.assertEqual(panel.recordingVoiceChoice.GetSelection(), 0)
		panel.recordingVoiceChoice.SetSelection(2)
		panel.newWordsField.SetValue(12)
		self.assertEqual((panel.dailyLimitField.GetMin(), panel.dailyLimitField.GetMax()), (10, 200))
		panel.dailyLimitField.SetValue(100)
		panel.onSave()
		self.assertEqual(options, {"language": "", "voice": "id2", "recordingVoice": "male", "recordingsFolder": "", "downloadRecordings": "ask", "newWords": 12, "dailyLimit": 100, "correctMistakes": True, "checkUpdates": True, "reminderInterval": "day", "reminderKind": "voice"})
		self.assertIs(controls(panel)[1], panel.updatesCheckBox)
		panel.updatesCheckBox.SetValue(False)
		panel.onSave()
		self.assertIs(options["checkUpdates"], False)
		self.assertFalse(self.createPanel().updatesCheckBox.GetValue())
		panel.folderField.SetValue(str(self.folder))
		panel.onSave()
		self.assertEqual(configuration.getRecordingsFolder(), self.folder)

	def test_correction_of_mistakes(self):
		for isChecked in (True, False, True):
			panel = self.createPanel()
			panel.correctionCheckBox.SetValue(isChecked)
			panel.onSave()
			self.assertIs(options["correctMistakes"], isChecked)
			self.assertEqual(self.createPanel().correctionCheckBox.GetValue(), isChecked)

	def test_download_of_recordings(self):
		requests = []
		self.enterContext(patch.object(module("settings").WortlySettingsPanel, "onDownload", requests.append))
		panel = self.createPanel()
		self.assertFalse(panel.downloadCheckBox.GetValue())
		self.click(panel.downloadButton)
		self.assertEqual(len(requests), 1)
		for isChecked, value, count in ((True, "yes", 2), (True, "yes", 2), (False, "no", 2), (True, "yes", 3)):
			panel.downloadCheckBox.SetValue(isChecked)
			panel.onSave()
			self.assertEqual((options["downloadRecordings"], len(requests)), (value, count))
		# Only the button always gets an answer
		self.assertEqual(requests, [True, False, False])
		self.assertTrue(self.createPanel().downloadCheckBox.GetValue())

	def test_state_of_recordings_is_refreshed(self):
		texts = ["old", "new"]
		self.enterContext(patch.object(module("settings"), "describeState", lambda: texts[0]))
		panel = self.createPanel()
		self.assertEqual((panel.stateField.GetValue(), panel.stateField.IsEditable()), ("old", False))
		# The Tab key does not skip it
		self.assertTrue(panel.stateField.AcceptsFocusFromKeyboard())
		texts.pop(0)
		panel.stateField.GetEventHandler().ProcessEvent(wx.FocusEvent(wx.wxEVT_SET_FOCUS, panel.stateField.GetId()))
		self.assertEqual(panel.stateField.GetValue(), "new")

	def test_saved_recording_voice_is_loaded(self):
		for index, voice in enumerate(("alternate", "female", "male")):
			options["recordingVoice"] = voice
			panel = self.createPanel()
			self.assertEqual(panel.recordingVoiceChoice.GetSelection(), index)
			panel.onSave()
			self.assertEqual(dict(options)["recordingVoice"], voice)

	@unittest.skipUnless(REAL_CONFIGOBJ, "needs configobj")
	def test_panel_with_wrong_options(self):
		options.update(recordingVoice="Male", newWords="many", dailyLimit=5, voice=["a", "b"])
		panel = self.createPanel()
		self.assertEqual(panel.recordingVoiceChoice.GetSelection(), 0)
		self.assertEqual(panel.voiceChoice.GetSelection(), 0)
		self.assertEqual((panel.newWordsField.GetValue(), panel.dailyLimitField.GetValue()), (7, 40))
		panel.onSave()
		self.assertEqual(options, {"language": "", "voice": "", "recordingVoice": "alternate", "recordingsFolder": "", "downloadRecordings": "ask", "newWords": 7, "dailyLimit": 40, "correctMistakes": True, "checkUpdates": True, "reminderInterval": "day", "reminderKind": "voice"})

	def test_access_keys_are_unique(self):
		"""Also with those of the settings dialog of NVDA: its list of categories and the button Apply."""
		def findKeys(labels):
			return [label[label.index("&") + 1].lower() for label in labels if "&" in label]

		labels = [child.GetLabel() for box in self.createPanel().GetChildren() for child in box.GetChildren() if isinstance(child, (wx.StaticText, wx.Button, wx.CheckBox))]
		self.assertEqual(len(findKeys(labels)), 13)
		for keys in (
			findKeys([*labels, "&Categories:", "&Apply"]),
			findKeys([*map(loadTranslations("uk").__getitem__, labels), "&Категорії:", "&Застосувати"]),
			findKeys([*map(loadTranslations("de").__getitem__, labels), "&Kategorien:", "&Übernehmen"]),
			# NVDA has no Belarusian interface: its own labels are in English or Russian
			findKeys([*map(loadTranslations("be").__getitem__, labels), "&Categories:", "&Apply"]),
			findKeys([*map(loadTranslations("be").__getitem__, labels), "&Категории:", "&Применить"]),
		):
			self.assertEqual(len(set(keys)), len(keys), keys)

	def test_language(self):
		configuration = module("configuration")
		panel = self.createPanel()
		self.assertEqual(panel.languageChoice.GetStrings(), ["Automatic, as in NVDA", "Ukrainian", "Belarusian"])
		self.assertEqual(panel.languageChoice.GetSelection(), 0)
		panel.languageChoice.SetSelection(2)
		translations = MagicMock()
		with (
			patch.object(module("translation"), "_translations"),
			patch.object(configuration.gettext, "translation", return_value=translations) as found,
		):
			panel.onSave()
			self.assertIs(module("translation")._translations, translations)
		self.assertEqual((options["language"], found.call_args.args[2]), ("be", ["be"]))
		self.assertEqual(configuration.getTranslationLanguage(), "be")
		# It was chosen, but the add-on does not have it any more
		options["language"] = "xx"
		panel = self.createPanel()
		self.assertEqual(panel.languageChoice.GetStringSelection(), "xx")
		self.assertEqual((configuration.getChosenLanguage(), configuration.getTranslationLanguage()), ("", "uk"))

	def test_automatic_language(self):
		for nvda, windowsLanguage, expected in (
			("uk", "be_BY", "uk"), ("be", "en_US", "be"), ("ru", "be_BY", "be"), ("en", "uk_UA", "uk"), ("de_CH", "de_CH", "uk"),
		):
			state.language, state.windowsLanguage = nvda, windowsLanguage
			self.assertEqual(module("configuration").getTranslationLanguage(), expected, (nvda, windowsLanguage))

	def test_automatic_language_of_the_texts(self):
		"""NVDA has no Belarusian interface, so the language of Windows is used, but only for such languages."""
		configuration = module("configuration")
		for nvda, windowsLanguage, expected in (
			("en", "be_BY", "be"), ("ru", "be_BY", "be"), ("uk", "be_BY", ""), ("de_CH", "be_BY", ""), ("en", "uk_UA", ""), ("en", "pl_PL", ""),
		):
			state.language, state.windowsLanguage = nvda, windowsLanguage
			# The compiled translations exist only after the build
			with patch.object(configuration.gettext, "find", lambda domain, folder, languages: languages[0].split("_")[0] in ("uk", "de", "be") or None):
				self.assertEqual(configuration._getInterfaceLanguage(self.folder), expected, (nvda, windowsLanguage))
				options["language"] = "uk"
				self.assertEqual(configuration._getInterfaceLanguage(self.folder), "uk")
				options["language"] = ""

	def test_reminder(self):
		for interval, kind, indexes in (("never", "window", (0, 1)), ("week", "voice", (6, 0)), ("day", "window", (3, 1))):
			options.update(reminderInterval=interval, reminderKind=kind)
			panel = self.createPanel()
			self.assertEqual((panel.reminderIntervalChoice.GetSelection(), panel.reminderKindChoice.GetSelection()), indexes)
			options.update(reminderInterval="", reminderKind="")
			panel.onSave()
			self.assertEqual((dict(options)["reminderInterval"], dict(options)["reminderKind"]), (interval, kind))

	def test_missing_voice_is_kept(self):
		options["voice"] = "gone"
		panel = self.createPanel(("id1", "Hedda"))
		self.assertEqual(panel.voiceChoice.GetSelection(), 2)
		panel.onSave()
		self.assertEqual(options["voice"], "gone")

	def test_groups(self):
		"""NVDA tells the name of the group when the focus moves into it, so every option is in one."""
		panel = self.createPanel()
		boxes = panel.GetChildren()
		self.assertTrue(all(isinstance(box, wx.StaticBox) for box in boxes))
		self.assertEqual([box.GetLabel() for box in boxes], ["General", "Pronunciation", "Training", "Reminders"])
		self.assertEqual(controls(boxes[0]), [panel.languageChoice, panel.updatesCheckBox])
		self.assertEqual(controls(boxes[2]), [panel.newWordsField, panel.dailyLimitField, panel.correctionCheckBox])
		self.assertEqual(controls(boxes[3]), [panel.reminderIntervalChoice, panel.reminderKindChoice])

	def test_every_field_has_a_label(self):
		panel = self.createPanel()
		for control in (panel.recordingVoiceChoice, panel.voiceChoice, panel.folderField, panel.newWordsField, panel.dailyLimitField, panel.reminderIntervalChoice, panel.reminderKindChoice):
			self.assertIsInstance(control.GetPrevSibling(), wx.StaticText)
