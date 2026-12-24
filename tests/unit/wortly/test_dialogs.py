# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The windows with the real wxPython, never shown on the screen, and the settings panel."""

import builtins
import re
import unittest
from dataclasses import replace
from unittest.mock import patch

from wortlySupport import REAL_CONFIGOBJ, REAL_WX, delayed, dialogAnswers, dialogs, finishSpeaking, module, options, pump, runDelayed, spoken
from wortlySupport.case import AddonTestCase, FakeAudio

if REAL_WX:
	import wx

windows, configuration = module("dialogs"), module("configuration")
Exercise = module("exercises").Exercise


def controls(window):
	"""The controls that can be reached with Tab, in this order."""
	return [child for child in window.GetChildren() if not isinstance(child, wx.StaticText)]


@unittest.skipUnless(REAL_WX, "needs wxPython on Windows")
class WindowTestCase(AddonTestCase):
	@classmethod
	def setUpClass(cls):
		cls.app = wx.GetApp() or wx.App()

	def setUp(self):
		super().setUp()
		self.parent = wx.Frame(None)
		self.addCleanup(self.parent.Destroy)
		self.enterContext(patch.object(windows, "getMainFrame", lambda: self.parent))
		self.parent.prePopup = self.parent.postPopup = lambda: None
		self.shown = []
		# Hidden windows never have the focus, so it is imitated together with what NVDA tells about it
		self.focus = None
		self.announced = []
		test = self

		def setFocus(control):
			test.focus = control
			test.announced.append("focus")

		def setLabel(control, label):
			if test.focus is control and label != control.GetLabel():
				test.announced.append("name")
			originalSetLabel(control, label)

		originalSetLabel = wx.Button.SetLabel
		self.enterContext(patch.object(windows.TrainingDialog, "FindFocus", lambda dialog: self.focus, create=True))
		self.enterContext(patch.object(wx.TextCtrl, "SetFocus", setFocus, create=True))
		self.enterContext(patch.object(wx.Button, "SetLabel", setLabel, create=True))
		for name in ("StartDialog", "WordsDialog", "TrainingDialog", "SummaryDialog"):
			dialogClass = getattr(windows, name)
			self.enterContext(patch.object(dialogClass, "Show", lambda dialog: self.shown.append(dialog), create=True))
			self.enterContext(patch.object(dialogClass, "Raise", lambda dialog: None, create=True))
		self.enterContext(patch.object(windows, "GermanAudio", FakeAudio))
		self.enterContext(patch.object(windows, "WORDS_FOLDER", module("wordsets").Path(__file__).parents[3] / "words"))
		self.enterContext(patch.object(windows, "getDataFolder", lambda: self.folder))
		self.manager = windows.WindowManager()

	@property
	def window(self):
		return self.shown[-1]

	def click(self, button):
		"""Press a button, the focus is on it."""
		self.focus = button
		button.ProcessEvent(wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId()))
		pump()

	def press(self, key, modifiers=False, focus=None, isRepeated=False):
		self.focus = focus or self.window.answerField
		event = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
		event.SetKeyCode(key)
		event.SetControlDown(modifiers)
		# Not initialized by wxWidgets in an event created by a program
		with patch.object(wx.KeyEvent, "IsAutoRepeat", lambda event: isRepeated):
			self.window.onCharHook(event)
		pump()
		return event.GetSkipped()

	def startTraining(self, exercise=Exercise.UK_TO_DE, newWords=2, wait=True):
		options["newWords"] = newWords
		options["wordSet"] = "a1/arzt"
		self.manager.open()
		self.window.exerciseChoice.SetSelection(list(Exercise).index(exercise))
		self.click(self.window.startButton)
		self.assertIsInstance(self.window, windows.TrainingDialog)
		if wait:
			runDelayed()


class TestWindows(WindowTestCase):
	def test_start_dialog(self):
		self.manager.open()
		dialog = self.window
		self.assertEqual(
			[type(control).__name__ for control in controls(dialog)], ["Choice", "Choice", "Button", "Button", "Button"],
		)
		self.assertEqual(dialog.exerciseChoice.GetCount(), 12)
		self.assertIs(dialog.GetDefaultItem(), dialog.startButton)
		self.assertEqual(dialog.GetEscapeId(), wx.ID_CLOSE)
		self.manager.open()
		self.assertEqual(len(self.shown), 1)
		dialog.Close()
		self.manager.open()
		self.assertEqual(len(self.shown), 2)

	def test_the_last_choice_is_remembered(self):
		self.manager.open()
		dialog = self.window
		self.assertEqual((dialog.wordSetChoice.GetSelection(), dialog.exerciseChoice.GetSelection()), (0, 0))
		dialog.Close()
		self.startTraining(Exercise.MISSING_LETTERS)
		self.window.Close()
		self.assertEqual((options["wordSet"], options["exercise"]), ("a1/arzt", "missingLetters"))
		self.manager.open()
		dialog = self.window
		self.assertTrue(dialog.wordSetChoice.GetStringSelection().startswith("У лікаря, A1, 25 words"))
		self.assertEqual(dialog.exerciseChoice.GetSelection(), 1)
		dialog.Close()
		options.update(wordSet="removed", exercise="removed")
		self.manager.open()
		self.assertEqual((self.window.wordSetChoice.GetSelection(), self.window.exerciseChoice.GetSelection()), (0, 0))

	def test_due_words_are_counted_for_the_exercise(self):
		self.startTraining()
		self.press(wx.WXK_RETURN)
		self.window.Close()
		self.manager.open()
		dialog = self.window
		selected = dialog.wordSetChoice.GetSelection()
		texts = dialog.wordSetChoice.GetStrings()
		self.assertEqual([text for text in texts if "repeat" in text], ["У лікаря, A1, 25 words, to repeat: 1"])
		self.assertEqual(texts[selected], "У лікаря, A1, 25 words, to repeat: 1")
		for exercise, expected in ((Exercise.DE_TO_UK, 0), (Exercise.UK_TO_DE, 1)):
			dialog.exerciseChoice.SetSelection(list(Exercise).index(exercise))
			dialog.exerciseChoice.ProcessEvent(wx.CommandEvent(wx.wxEVT_CHOICE, dialog.exerciseChoice.GetId()))
			self.assertEqual(sum("repeat" in text for text in dialog.wordSetChoice.GetStrings()), expected)
			self.assertEqual(dialog.wordSetChoice.GetSelection(), selected)
			self.assertEqual(dialog.wordSetChoice.GetCount(), len(texts))

	def browse(self, setId="a1/arzt"):
		options["wordSet"] = setId
		self.manager.open()
		self.click(self.window.browseButton)
		self.assertIsInstance(self.window, windows.WordsDialog)
		return self.window

	def choose(self, dialog, wordId):
		dialog.wordsList.SetSelection([word.id for word in dialog._wordSet.words].index(wordId))
		dialog.wordsList.ProcessEvent(wx.CommandEvent(wx.wxEVT_LISTBOX, dialog.wordsList.GetId()))

	def test_words_of_a_set(self):
		dialog = self.browse()
		self.assertEqual(
			[type(control).__name__ for control in controls(dialog)], ["ListBox", "TextCtrl", *["Button"] * 5],
		)
		self.assertIn("У лікаря", dialog.GetTitle())
		self.assertEqual(dialog.wordsList.GetCount(), 25)
		self.assertEqual(dialog.wordsList.GetStringSelection(), "der Arzt - лікар")
		self.assertTrue(dialog.detailsField.GetValue().startswith("der Arzt\nPlural: die Ärzte\n"))
		self.assertFalse(dialog.detailsField.IsEditable())
		self.assertIn("(F3)", dialog.GetDefaultItem().GetLabel())
		played = self.manager._audio.played
		for key, text in ((wx.WXK_F3, "der Arzt"), (wx.WXK_F4, "die Ärzte"), (wx.WXK_F6, "Der Arzt kommt gleich.")):
			self.assertFalse(self.press(key, focus=dialog.wordsList))
			self.assertEqual(played.pop(), text)
		spoken.clear()
		self.press(wx.WXK_F5, focus=dialog.wordsList)
		self.assertEqual(spoken, [["d, e, r, space, capital a, r, z, t"]])
		self.assertTrue(self.press(wx.WXK_RETURN, focus=dialog.wordsList))
		self.assertTrue(self.press(wx.WXK_F4, modifiers=True, focus=dialog.wordsList))
		self.choose(dialog, "helfen")
		self.assertIn("Three forms: hilft, half, hat geholfen", dialog.detailsField.GetValue())
		self.press(wx.WXK_F4, focus=dialog.wordsList)
		self.assertEqual(played, ["hilft, half, hat geholfen"])

	def test_keys_reach_the_window_with_words(self):
		dialog = self.browse()
		event = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
		event.SetKeyCode(wx.WXK_F3)
		with patch.object(wx.KeyEvent, "IsAutoRepeat", lambda event: False):
			dialog.ProcessEvent(event)
		pump()
		self.assertEqual(self.manager._audio.played, ["der Arzt"])

	def test_another_word_stops_the_audio_but_not_nvda(self):
		dialog = self.browse()
		stops = self.manager._audio.stops
		with patch.object(module("speaker").speech, "cancelSpeech", side_effect=AssertionError):
			self.choose(dialog, "helfen")
		self.assertEqual(self.manager._audio.stops, stops + 1)

	def test_word_without_other_forms(self):
		dialog = self.browse()
		plain = next(word for word in dialog._wordSet.words if not word.plural and not word.forms)
		self.choose(dialog, plain.id)
		spoken.clear()
		self.press(wx.WXK_F4, focus=dialog.wordsList)
		self.assertEqual((spoken, self.manager._audio.played), ([["There are no plural or verb forms for this word."]], []))

	def test_voices_alternate_when_a_word_is_repeated(self):
		voices = []

		def find(_folder, _setId, _wordId, _kind, voice):
			voices.append(voice)
			return []

		dialog = self.browse()
		with patch.object(module("speaker"), "findRecordings", find):
			for _number in range(4):
				self.press(wx.WXK_F3, focus=dialog.wordsList)
		self.assertEqual(voices, [voices[0], voices[0].other] * 2)

	def test_start_dialog_returns_after_the_words(self):
		self.browse("a1/reisen").Close()
		dialog = self.window
		self.assertIsInstance(dialog, windows.StartDialog)
		self.assertEqual(dialog._getWordSet().id, "a1/reisen")
		self.click(dialog.browseButton)
		count = len(self.shown)
		self.manager.terminate()
		self.assertEqual((len(self.shown), self.manager._window), (count, None))

	def test_set_without_suitable_words(self):
		self.manager.open()
		dialog = self.window
		texts = dialog.wordSetChoice.GetStrings()
		verbs = next(index for index, wordSet in enumerate(dialog._wordSets) if wordSet.id == "verben/a")
		self.assertFalse([text for text in texts if "not for" in text])
		dialog.exerciseChoice.SetSelection(list(Exercise).index(Exercise.PLURAL))
		dialog.exerciseChoice.ProcessEvent(wx.CommandEvent(wx.wxEVT_CHOICE, dialog.exerciseChoice.GetId()))
		texts = dialog.wordSetChoice.GetStrings()
		self.assertEqual(sum("not for this exercise" in text for text in texts), 4)
		self.assertTrue(texts[verbs].endswith(", not for this exercise"))
		dialog.wordSetChoice.SetSelection(verbs)
		self.click(dialog.startButton)
		self.assertIs(self.window, dialog)
		message = str(dialogs[-1])
		self.assertIn("“Plural of nouns” needs nouns", message)
		self.assertIn("choose another word set, for example “", message)
		self.assertIn("choose another exercise, for example “Three forms of verbs”", message)
		# A set without verbs
		nouns = dialog._wordSets[0]
		nouns = replace(nouns, words=tuple(word for word in nouns.words if word.isNoun))
		text = self.manager._suggestAnotherChoice(nouns, Exercise.VERB_FORMS)
		self.assertIn("“Three forms of verbs” needs verbs", text)
		self.assertIn("for example “Plural of nouns”", text)

	def test_conjugation_training(self):
		self.startTraining(Exercise.CONJUGATION_PRESENT)
		self.assertRegex(self.window.questionField.GetValue(), r"^.+\. \w+, Präsens, [\w/]+$")
		self.press(wx.WXK_RETURN)
		self.assertIn("The right answer:", self.window.resultField.GetValue())

	def test_training_window(self):
		self.startTraining()
		dialog = self.window
		tabOrder = controls(dialog)
		self.assertEqual(tabOrder[:4], [dialog.questionField, dialog.answerField, dialog.proceedButton, dialog.resultField])
		self.assertEqual(
			[button.GetLabel()[-3:-1] for button in tabOrder[4:-1]], ["F2", "F3", "F4", "F5", "F6"],
		)
		self.assertEqual(tabOrder[-1].GetId(), wx.ID_CLOSE)
		self.assertIs(dialog.GetDefaultItem(), dialog.proceedButton)
		self.assertEqual(dialog.GetEscapeId(), wx.ID_CLOSE)
		self.assertFalse(dialog.questionField.IsEditable() or dialog.resultField.IsEditable())
		self.assertTrue(dialog.answerField.IsEditable())
		self.assertEqual(dialog.questionField.GetValue(), "лікар")
		for control in (dialog.questionField, dialog.answerField, dialog.resultField):
			self.assertIsInstance(control.GetPrevSibling(), wx.StaticText)

	def test_training_with_the_keyboard(self):
		self.startTraining()
		dialog = self.window
		dialog.answerField.SetValue("Arzt")
		self.assertFalse(self.press(wx.WXK_RETURN))
		self.assertEqual((dialog.resultField.GetValue(), dialog.proceedButton.GetLabel()), ("Right.", "&Next"))
		self.press(wx.WXK_RETURN)
		self.assertEqual(dialog.questionField.GetValue(), "лікарка")
		self.assertEqual((dialog.resultField.GetValue(), dialog.answerField.GetValue()), ("", ""))
		self.assertEqual(dialog.proceedButton.GetLabel(), "Chec&k")
		self.press(wx.WXK_RETURN)
		self.press(wx.WXK_RETURN)
		dialog.answerField.SetValue("Aerztin")
		self.press(wx.WXK_NUMPAD_ENTER)
		self.press(wx.WXK_NUMPAD_ENTER)
		summary = self.window
		self.assertIsInstance(summary, windows.SummaryDialog)
		self.assertEqual(summary.hardWordsList.GetStrings(), ["die Ärztin - лікарка, 1 mistake"])
		self.assertIs(summary.GetDefaultItem(), summary.practiseButton)
		self.click(summary.practiseButton)
		self.assertIsInstance(self.window, windows.TrainingDialog)

	def test_voices_continue_when_the_mistakes_are_practised(self):
		speaker, voices = module("speaker"), []

		def find(_folder, _setId, _wordId, _kind, voice):
			voices.append(voice)
			return []

		with patch.object(speaker, "findRecordings", find):
			self.startTraining(Exercise.DE_TO_UK, newWords=1)
			trained = self.window
			self.press(wx.WXK_RETURN)
			self.press(wx.WXK_RETURN)
			trained.answerField.SetValue(trained._trainer._session.word.uk[0])
			self.press(wx.WXK_RETURN)
			self.press(wx.WXK_RETURN)
			last = voices[-1]
			voices.clear()
			# A new training that begins by chance would repeat the last voice
			with patch.object(speaker.random, "choice", lambda _voices: last.other):
				self.click(self.window.practiseButton)
			runDelayed()
			finishSpeaking()
		self.assertEqual(voices, [last.other])

	def assertUniqueAccessKeys(self, closeLabel):
		"""Check the current window. wxWidgets translates the label of the standard button Close itself."""
		labels = [
			closeLabel if child.GetId() == wx.ID_CLOSE else child.GetLabel()
			for child in self.window.GetChildren() if isinstance(child, (wx.StaticText, wx.Button))
		]
		keys = [label[label.index("&") + 1].lower() for label in labels if "&" in label]
		self.assertGreater(len(keys), 1)
		self.assertEqual(len(set(keys)), len(keys), labels)

	def test_access_keys_are_unique_in_every_window(self):
		file = windows.WORDS_FOLDER.parent / "addon/locale/uk/LC_MESSAGES/nvda.po"
		translations = dict(re.findall(r'^msgid "(.+)"\nmsgstr "(.+)"$', file.read_text(encoding="utf-8"), re.MULTILINE))
		for close, translate in (("&Close", str), ("&Закрити", lambda text: translations.get(text, text))):
			with patch.dict(builtins.__dict__, _=translate):
				self.browse()
				self.assertUniqueAccessKeys(close)
				self.window.Close()
				self.assertUniqueAccessKeys(close)
				self.window.Close()
				self.startTraining(newWords=1)
				self.assertUniqueAccessKeys(close)
				self.press(wx.WXK_RETURN)
				# The button Check has become Next
				self.assertUniqueAccessKeys(close)
				self.window._closeWith(self.window._onFinished)
				self.assertTrue(self.window.practiseButton)
				self.assertUniqueAccessKeys(close)
				self.window.Close()

	def test_keys_left_to_windows(self):
		self.startTraining()
		self.assertTrue(self.press(wx.WXK_F4, modifiers=True))
		self.assertTrue(self.press(wx.WXK_ESCAPE))
		self.assertTrue(self.press(wx.WXK_RETURN, focus=self.window.proceedButton))
		self.assertFalse(self.press(wx.WXK_F4))

	def test_escape_closes_every_window(self):
		def escape():
			event = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
			event.SetKeyCode(wx.WXK_ESCAPE)
			self.window.ProcessEvent(event)
			self.assertIsNone(self.manager._window)

		self.manager.open()
		escape()
		self.startTraining()
		escape()
		self.startTraining(newWords=1)
		self.press(wx.WXK_F6)
		self.window._closeWith(self.window._onFinished)
		self.assertIsInstance(self.window, windows.SummaryDialog)
		escape()

	def test_windows_do_not_own_each_other(self):
		# Otherwise Windows destroys the training window together with the start dialog
		self.startTraining()
		self.window._closeWith(self.window._onFinished)
		self.assertEqual(len(self.shown), 3)
		for dialog in self.shown:
			self.assertTrue(dialog.GetWindowStyle() & wx.DIALOG_NO_PARENT)

	def test_held_enter_does_not_answer_the_next_question(self):
		self.startTraining()
		self.press(wx.WXK_RETURN, isRepeated=True)
		self.assertFalse(self.press(wx.WXK_RETURN, focus=self.window.proceedButton, isRepeated=True))
		self.assertEqual(self.window.resultField.GetValue(), "")

	def test_training_with_buttons(self):
		self.startTraining(Exercise.ARTICLE_BY_EAR)
		dialog = self.window
		dialog.answerField.SetValue("der Arzt")
		for button in controls(dialog)[4:-1]:
			self.click(button)
		self.click(dialog.proceedButton)
		runDelayed()
		self.assertTrue(dialog.resultField.GetValue())
		self.click(dialog.proceedButton)
		runDelayed()
		self.assertEqual(dialog.answerField.GetValue(), "")

	def test_keys_before_the_first_question_are_ignored(self):
		self.startTraining(wait=False)
		dialog = self.window
		self.assertEqual(dialog.questionField.GetValue(), "лікар")
		self.assertEqual(spoken, [])
		dialog.answerField.SetValue("Ar")
		for key in (wx.WXK_RETURN, wx.WXK_F2, wx.WXK_F4, wx.WXK_F6):
			self.assertFalse(self.press(key))
		self.click(dialog.proceedButton)
		self.assertEqual(spoken, [])
		self.assertEqual((dialog.resultField.GetValue(), dialog.answerField.GetValue()), ("", "Ar"))
		self.assertIsNone(dialog._trainer._session.outcome)
		runDelayed()
		self.assertIn("лікар", spoken[-1][0])
		self.assertEqual(dialog.answerField.GetValue(), "Ar")
		dialog.answerField.SetValue("Arzt")
		self.press(wx.WXK_RETURN)
		self.assertEqual(dialog.resultField.GetValue(), "Right.")

	def test_nothing_is_announced_over_the_audio(self):
		"""NVDA tells about a new focus or a new label a little later, so nothing may be played until then."""
		self.startTraining(Exercise.ARTICLE_BY_EAR)
		finishSpeaking()
		dialog, played = self.window, self.manager._audio.played
		for label, answer in (("&Next", "der Arzt"), ("Chec&k", "")):
			played.clear()
			spoken.clear()
			self.announced.clear()
			dialog.answerField.SetValue(answer)
			self.click(dialog.proceedButton)
			self.assertIs(self.focus, dialog.answerField)
			self.assertEqual((self.announced, spoken, played), (["focus"], [], []))
			# Pressed again and typed too early
			self.press(wx.WXK_RETURN)
			self.click(dialog.proceedButton)
			self.focus = dialog.answerField
			self.assertEqual(len(delayed), 1)
			dialog.answerField.SetValue(answer or "die")
			self.announced.clear()
			runDelayed()
			finishSpeaking()
			self.assertEqual(self.announced, [])
			self.assertEqual(len(played), 1)
			self.assertEqual(dialog.proceedButton.GetLabel(), label)
		self.assertEqual(dialog.answerField.GetValue(), "die")

	def test_enter_in_the_answer_field_is_not_delayed(self):
		self.startTraining(Exercise.ARTICLE_BY_EAR)
		self.press(wx.WXK_RETURN)
		self.assertEqual((delayed, self.announced[1:]), ([], []))
		self.assertTrue(self.window.resultField.GetValue())
		self.press(wx.WXK_RETURN)
		self.assertEqual((delayed, self.announced[1:]), ([], []))

	def test_window_closed_during_the_delay(self):
		self.startTraining(wait=False)
		self.window.Close()
		runDelayed()
		self.assertEqual(spoken, [])
		self.startTraining()
		self.click(self.window.proceedButton)
		spoken.clear()
		self.window.Close()
		runDelayed()
		self.assertEqual(spoken, [])

	def test_closed_window_ignores_queued_actions(self):
		self.startTraining()
		dialog = self.window
		dialog.Close()
		dialog._queueAction(lambda: self.fail("the window is closed"))
		pump()
		self.manager.open()
		self.assertIsInstance(self.window, windows.StartDialog)

	def finishAll(self):
		"""Learn all words of the set today."""
		# More than the option allows
		with patch.object(windows, "getOption", lambda name: 100):
			self.startTraining()
		while isinstance(self.window, windows.TrainingDialog):
			trainer = self.window._trainer
			self.window.answerField.SetValue(trainer._session.word.de)
			self.press(wx.WXK_RETURN)
			self.press(wx.WXK_RETURN)
		self.assertIs(self.window.GetDefaultItem(), self.window.closeButton)
		self.window.Close()

	def test_nothing_is_due(self):
		self.finishAll()
		self.manager.open()
		start = self.window
		dialogAnswers.extend([0, 1])
		self.click(start.startButton)
		self.assertIn("nothing to repeat", dialogs[0])
		self.assertIs(self.window, start)
		self.click(start.startButton)
		self.assertIsInstance(self.window, windows.TrainingDialog)

	def test_terminate_closes_the_window(self):
		self.startTraining()
		audio = self.manager._audio
		audio.terminate = lambda: audio.played.append("terminated")
		self.manager.terminate()
		self.assertIsNone(self.manager._window)
		self.assertEqual(audio.played[-1], "terminated")

	def test_no_word_sets(self):
		with patch.object(windows, "WORDS_FOLDER", self.folder):
			self.manager.open()
		self.assertEqual((len(dialogs), self.shown), (1, []))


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
		panel.onSave()
		self.assertEqual(options, {"voice": "id2", "recordingVoice": "male", "recordingsFolder": "", "newWords": 12})
		panel.folderField.SetValue(str(self.folder))
		panel.onSave()
		self.assertEqual(configuration.getRecordingsFolder(), self.folder)

	def test_saved_recording_voice_is_loaded(self):
		for index, voice in enumerate(("alternate", "female", "male")):
			options["recordingVoice"] = voice
			panel = self.createPanel()
			self.assertEqual(panel.recordingVoiceChoice.GetSelection(), index)
			panel.onSave()
			self.assertEqual(dict(options)["recordingVoice"], voice)

	@unittest.skipUnless(REAL_CONFIGOBJ, "needs configobj")
	def test_panel_with_wrong_options(self):
		options.update(recordingVoice="Male", newWords="many", voice=["a", "b"])
		panel = self.createPanel()
		self.assertEqual(panel.recordingVoiceChoice.GetSelection(), 0)
		self.assertEqual(panel.voiceChoice.GetSelection(), 0)
		self.assertEqual(panel.newWordsField.GetValue(), 7)
		panel.onSave()
		self.assertEqual(options, {"voice": "", "recordingVoice": "alternate", "recordingsFolder": "", "newWords": 7})

	def test_access_keys_are_unique(self):
		"""Also with those of the settings dialog of NVDA: its list of categories and the button Apply."""
		def findKeys(labels):
			return [label[label.index("&") + 1].lower() for label in labels if "&" in label]

		labels = [child.GetLabel() for child in self.createPanel().GetChildren() if isinstance(child, (wx.StaticText, wx.Button))]
		self.assertEqual(len(findKeys(labels)), 5)
		file = module("wordsets").Path(__file__).parents[3] / "addon/locale/uk/LC_MESSAGES/nvda.po"
		translations = dict(re.findall(r'^msgid "(.+)"\nmsgstr "(.+)"$', file.read_text(encoding="utf-8"), re.MULTILINE))
		for keys in (
			findKeys([*labels, "&Categories:", "&Apply"]),
			findKeys([*(translations[label] for label in labels), "&Категорії:", "За&стосувати"]),
		):
			self.assertEqual(len(set(keys)), len(keys), keys)

	def test_missing_voice_is_kept(self):
		options["voice"] = "gone"
		panel = self.createPanel(("id1", "Hedda"))
		self.assertEqual(panel.voiceChoice.GetSelection(), 2)
		panel.onSave()
		self.assertEqual(options["voice"], "gone")

	def test_every_field_has_a_label(self):
		panel = self.createPanel()
		for control in (panel.recordingVoiceChoice, panel.voiceChoice, panel.folderField, panel.newWordsField):
			self.assertIsInstance(control.GetPrevSibling(), wx.StaticText)
