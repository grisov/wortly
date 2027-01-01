# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The windows with the real wxPython, never shown on the screen."""

import sys
import types
import unittest
from dataclasses import replace
from datetime import timedelta
from unittest.mock import MagicMock, patch

from wortlySupport import REAL_CONFIGOBJ, REAL_WX, WORDS_DIR, LangChangeCommand, delayed, dialogAnswers, dialogs, errors, finishSpeaking, module, options, pump, refreshed, runDelayed, spoken, state
from wortlySupport.case import AddonTestCase, FakeAudio, loadTranslations

if REAL_WX:
	import wx

windows, configuration = module("manager"), module("configuration")
exercises = module("exercises")


def controls(window):
	"""The controls that can be reached with Tab, in this order. Those of a group are the children of its box."""
	found = []
	for child in window.GetChildren():
		if isinstance(child, wx.StaticBox):
			found += controls(child)
		elif not isinstance(child, wx.StaticText):
			found.append(child)
	return found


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
		for name in ("StartDialog", "WordsDialog", "StatisticsDialog", "TrainingDialog", "SummaryDialog"):
			dialogClass = getattr(windows, name)
			self.enterContext(patch.object(dialogClass, "Show", lambda dialog: self.shown.append(dialog), create=True))
			self.enterContext(patch.object(dialogClass, "Raise", lambda dialog: None, create=True))
		self.enterContext(patch.object(windows, "GermanAudio", FakeAudio))
		self.enterContext(patch.object(windows, "WORDS_FOLDER", WORDS_DIR))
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

	def startTraining(self, exercise=exercises.UK_TO_DE, newWords=2, wait=True):
		options["newWords"] = newWords
		options["wordSet"] = "a1/arzt"
		self.manager.open()
		self.window.exerciseChoice.SetSelection(exercises.EXERCISES.index(exercise))
		self.click(self.window.startButton)
		self.assertIsInstance(self.window, windows.TrainingDialog)
		if wait:
			runDelayed()


class TestWindows(WindowTestCase):
	def test_start_dialog(self):
		self.manager.open()
		dialog = self.window
		self.assertEqual(
			[type(control).__name__ for control in controls(dialog)], ["Button", "Choice", "Choice", *["Button"] * 5],
		)
		self.assertEqual(dialog.exerciseChoice.GetCount(), len(exercises.EXERCISES))
		# A focused button is the default one itself, Start is pressed with Enter in the lists
		dialog.wordSetChoice.SetFocus()
		self.assertIs(dialog.GetDefaultItem(), dialog.startButton)
		self.assertEqual(dialog.GetEscapeId(), wx.ID_CLOSE)
		self.manager.open()
		self.assertEqual(len(self.shown), 1)
		dialog.Close()
		self.manager.open()
		self.assertEqual(len(self.shown), 2)

	def test_own_word_sets(self):
		startfile = self.enterContext(patch.object(windows.ownsets.os, "startfile", create=True))
		folder = self.folder / "sets"
		self.manager.open()
		self.click(self.window.ownSetsButton)
		startfile.assert_called_once_with(folder)
		instructions = folder / "How to make a word set.txt"
		self.assertTrue(all(line.startswith("#") for line in instructions.read_text(encoding="utf-8-sig").splitlines()))
		instructions.write_text("# changed by the user", encoding="utf-8")
		self.click(self.window.ownSetsButton)
		self.assertEqual(instructions.read_text(encoding="utf-8"), "# changed by the user")
		self.window.Close()
		(folder / "Сад.txt").write_text("der Garten, die Gärten = сад\nBaum\n" + "x\n" * 7, encoding="utf-8")
		options.update(wordSet="own/Сад", newWords=5)
		self.manager.open()
		[message] = dialogs
		self.assertIn("Сад, line 2: there is no = between the German word and its translation.", message)
		self.assertIn("And 3 more lines.", message)
		self.assertEqual(self.window.wordSetChoice.GetStringSelection(), "Сад, own, 1 word")
		self.click(self.window.dailyButton)
		self.assertEqual(self.window._trainer._session.question.word.full, "der Garten")
		self.window.Close()
		self.manager.open()
		self.assertEqual(len(dialogs), 1)
		with patch.object(windows.ownsets.os, "startfile", side_effect=OSError, create=True):
			self.click(self.window.ownSetsButton)
		self.assertEqual(dialogs[-1], "The folder of your word sets could not be opened.")

	def test_the_last_choice_is_remembered(self):
		self.manager.open()
		dialog = self.window
		self.assertEqual((dialog.wordSetChoice.GetSelection(), dialog.exerciseChoice.GetSelection()), (0, 0))
		dialog.Close()
		self.startTraining(exercises.MISSING_LETTERS)
		self.window.Close()
		self.assertEqual((options["wordSet"], options["exercise"]), ("a1/arzt", "missingLetters"))
		self.manager.open()
		dialog = self.window
		self.assertTrue(dialog.wordSetChoice.GetStringSelection().startswith("У лікаря, A1, 25 words"))
		self.assertEqual(dialog.exerciseChoice.GetSelection(), exercises.EXERCISES.index(exercises.MISSING_LETTERS))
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
		for exercise, expected in ((exercises.DE_TO_UK, 0), (exercises.UK_TO_DE, 1)):
			dialog.exerciseChoice.SetSelection(exercises.EXERCISES.index(exercise))
			dialog.exerciseChoice.ProcessEvent(wx.CommandEvent(wx.wxEVT_CHOICE, dialog.exerciseChoice.GetId()))
			self.assertEqual(sum("repeat" in text for text in dialog.wordSetChoice.GetStrings()), expected)
			self.assertEqual(dialog.wordSetChoice.GetSelection(), selected)
			self.assertEqual(dialog.wordSetChoice.GetCount(), len(texts))

	def startDaily(self, setId="a1/arzt", newWords=2):
		options.update(newWords=newWords, wordSet=setId)
		self.manager.open()
		self.click(self.window.dailyButton)
		self.assertIsInstance(self.window, windows.TrainingDialog)
		runDelayed()
		return self.window

	def answerRight(self, isNext=True):
		"""Answer the current question, or type the right answer after a mistake, and go to the next one."""
		dialog = self.window
		question = dialog._trainer._session.question
		dialog.answerField.SetValue(question.answer if question.exercise is exercises.DE_TO_UK else question.fullAnswer)
		self.press(wx.WXK_RETURN)
		if isNext:
			self.press(wx.WXK_RETURN)

	def setCard(self, wordId, skill, days, setId="a1/arzt", isAskedToday=False):
		"""Save a card that is due the given number of days ago."""
		repetition, today = module("repetition"), windows.date.today()
		storage = self.manager._storage
		progress = storage.load()
		day = today - timedelta(days=days)
		progress.cards[setId, wordId, skill] = repetition.Card(
			1, day, today if isAskedToday else min(day, today) - timedelta(days=1),
		)
		storage.save(progress)

	def test_daily_button_tells_what_is_waiting(self):
		self.setCard("arzt", "uk2de", 3)
		options.update(newWords=5, wordSet="a1/arzt")
		self.manager.open()
		dialog = self.window
		self.assertEqual(dialog.dailyButton.GetLabel(), "&Today's training, to repeat: 1, new words: 5")
		# A focused button is the default one itself, Start is pressed with Enter in the lists
		dialog.wordSetChoice.SetFocus()
		self.assertIs(dialog.GetDefaultItem(), dialog.startButton)
		for word in dialog._getWordSet().words[:22]:
			self.setCard(word.id, "uk2de", -3, isAskedToday=True)
		dialog.Close()
		self.manager.open()
		dialog = self.window
		self.assertEqual(dialog.dailyButton.GetLabel(), "&Today's training, to repeat: 0, new words: 3")
		dialog.wordSetChoice.SetSelection(0)
		dialog.wordSetChoice.ProcessEvent(wx.CommandEvent(wx.wxEVT_CHOICE, dialog.wordSetChoice.GetId()))
		self.assertEqual(dialog.dailyButton.GetLabel(), "&Today's training, to repeat: 0, new words: 5")

	def test_daily_training_changes_the_exercise(self):
		options["exercise"] = "plural"
		self.setCard("arzt", "uk2de", 3)
		self.setCard("aerztin", "missingLetters", 2)
		self.setCard("gehen", "verbForms", 1, setId="verben/d")
		self.setCard("gehen", "uk2de", -5, setId="verben/d")
		dialog = self.startDaily(newWords=1)
		self.assertEqual(dialog.GetTitle(), "Today's training")
		label = dialog.answerField.GetPrevSibling()
		seen, counts = [], []
		for _number in range(4):
			seen.append((label.GetLabel(), dialog.questionField.GetValue().partition(".")[0]))
			finishSpeaking()
			counts.append(len(refreshed))
			self.answerRight()
		self.assertEqual(
      [item[0] for item in seen], [
       "&Answer in German:", "&Answer in German:", "&Answer, present, preterite and perfect:", "&Answer, the translation:",
      ],
  )
		self.assertEqual(counts, [0, 0, 1, 2])
		texts = [item for sequence in spoken for item in sequence if isinstance(item, str)]
		self.assertTrue(next(text for text in texts if "4 questions" in text).endswith("Into German. лікар"))
		self.assertTrue(any(text.startswith("Three forms. ") for text in texts))
		self.assertIn("From German.", [text.strip() for text in texts])
		self.assertIsInstance(self.window, windows.SummaryDialog)
		self.assertEqual((options["exercise"], options["wordSet"]), ("plural", "a1/arzt"))
		history = (self.folder / "history.jsonl").read_text(encoding="utf-8")
		self.assertIn('"set": "verben/d"', history)

	def test_daily_training_continues_after_the_limit(self):
		words = module("wordsets").loadWordSets(windows.WORDS_FOLDER)[0][0].words
		for number, word in enumerate(words[:5]):
			self.setCard(word.id, "uk2de", number, setId="a1/kennenlernen")
		# Less than the user can choose in the settings
		with patch.object(windows, "getOption", lambda name: 3 if name == "dailyLimit" else options[name]):
			self.startDaily()
			for _number in range(3):
				self.answerRight()
			summary = self.window
			self.assertIsInstance(summary, windows.SummaryDialog)
			text = next(child for child in summary.GetChildren() if isinstance(child, wx.StaticText)).GetLabel()
			self.assertIn("Words left to repeat: 2.", text)
			self.assertIs(summary.GetDefaultItem(), summary.continueButton)
			self.click(summary.continueButton)
			self.assertIsInstance(self.window, windows.TrainingDialog)
			runDelayed()
			self.assertEqual(self.window._trainer._session.remaining, 3)
			for _number in range(3):
				self.answerRight()
			self.assertFalse(hasattr(self.window, "continueButton"))

	def test_limit_of_the_daily_training_is_an_option(self):
		words = module("wordsets").loadWordSets(windows.WORDS_FOLDER)[0][0].words
		for word in words[:20]:
			self.setCard(word.id, "uk2de", 1, setId="a1/kennenlernen")
		for limit, new in ((10, 0), (21, 1), (200, 2)):
			options["dailyLimit"] = limit
			dialog = self.startDaily()
			self.assertEqual(dialog._trainer._session.remaining, min(limit, 20) + new)
			dialog.Close()

	def test_nothing_for_today(self):
		wordSets = module("wordsets").loadWordSets(windows.WORDS_FOLDER)[0]
		last = wordSets[-1]
		for word in last.words:
			self.setCard(word.id, "uk2de", -3, setId=last.id, isAskedToday=True)
		options["wordSet"] = last.id
		self.manager.startDaily()
		self.assertEqual(self.shown, [])
		self.assertIn("nothing to repeat today. All words of the set", dialogs[-1])
		self.assertIn(f"for example “{wordSets[0].title['uk']}”", dialogs[-1])

	def test_new_words_that_were_conjugated_today(self):
		wordSets = module("wordsets").loadWordSets(windows.WORDS_FOLDER)[0]
		verbs = next(item for item in wordSets if item.id == "verben/a")
		for word in verbs.words:
			self.setCard(word.id, "present1", -1, setId=verbs.id, isAskedToday=True)
		options["wordSet"] = verbs.id
		self.manager.startDaily()
		self.assertIn(f"The remaining new words of the set “{verbs.title['uk']}” were already asked today", dialogs[-1])
		self.assertNotIn("already started", dialogs[-1])
		# There are no new words in the other sets
		for wordSet in wordSets:
			for word in wordSet.words if wordSet is not verbs else ():
				if word.full not in [verb.full for verb in verbs.words]:
					self.setCard(word.id, "uk2de", -3, setId=wordSet.id, isAskedToday=True)
		names = {verb.full for verb in verbs.words}
		options["wordSet"] = next(item.id for item in wordSets if names.isdisjoint(word.full for word in item.words))
		self.manager.startDaily()
		self.assertIn("were already asked today", dialogs[-1])
		self.assertEqual(self.shown, [])

	def test_label_counts_a_conjugated_verb_once(self):
		for wordId in ("gehen", "stehen"):
			self.setCard(wordId, "present1", 1, setId="verben/d")
		verbs = next(item for item in module("wordsets").loadWordSets(windows.WORDS_FOLDER)[0] if item.id == "verben/d")
		self.assertLessEqual({"gehen", "stehen"}, {word.id for word in verbs.words})
		options.update(newWords=20, wordSet="verben/d")
		self.manager.open()
		self.assertEqual(
			self.window.dailyButton.GetLabel(), f"&Today's training, to repeat: 0, new words: {min(20, len(verbs.words))}",
		)

	def test_label_counts_a_word_started_in_the_dictation(self):
		self.setCard("arzt", "wordByEar", 0)
		self.setCard("fieber", "wordByEar", -2)
		options.update(newWords=20, wordSet="a1/arzt")
		self.manager.open()
		# Both are to be repeated: one in the dictation, the other goes on along its path
		self.assertEqual(self.window.dailyButton.GetLabel(), "&Today's training, to repeat: 2, new words: 20")

	def test_daily_training_without_the_start_dialog(self):
		options.update(newWords=1, wordSet="a1/reisen")
		self.manager.startDaily()
		self.assertIsInstance(self.window, windows.TrainingDialog)
		self.assertEqual(self.window._trainer._session.question.setId, "a1/reisen")
		self.manager.startDaily()
		self.assertEqual(len(self.shown), 1)

	def showStatistics(self):
		options["wordSet"] = "a1/arzt"
		self.manager.open()
		self.click(self.window.statisticsButton)
		self.assertIsInstance(self.window, windows.StatisticsDialog)
		return self.window

	def test_statistics_at_the_beginning(self):
		dialog = self.showStatistics()
		self.assertEqual([type(control).__name__ for control in controls(dialog)], ["ListBox", *["Button"] * 3])
		text = dialog.GetChildren()[0].GetLabel()
		wordSets = module("wordsets").loadWordSets(windows.WORDS_FOLDER)[0]
		# A word that is in several sets is counted once
		total = len({word.full for wordSet in wordSets for word in wordSet.words})
		self.assertEqual(text, f"Words started: 0 of {total}. Learned: 0.\nToday: no answers.\nLast 7 days: no answers.")
		self.assertEqual(dialog.setsList.GetCount(), len(wordSets))
		self.assertEqual(dialog.setsList.GetStringSelection(), "Знайомство: not started, 24 words")
		dialog.Close()
		self.assertIsInstance(self.window, windows.StartDialog)
		self.assertEqual(self.window._getWordSet().id, "a1/arzt")

	def test_statistics_and_the_hard_words(self):
		self.startTraining(exercises.UK_TO_DE, newWords=1)
		for answer in ("x", "Arzt", "x", "Arzt", "Arzt"):
			self.window.answerField.SetValue(answer)
			self.press(wx.WXK_RETURN)
			if self.window.proceedButton.GetLabel() == "&Next":
				self.press(wx.WXK_RETURN)
		self.window.Close()
		dialog = self.showStatistics()
		text = dialog.GetChildren()[0].GetLabel()
		self.assertIn("Words started: 1 of", text)
		self.assertIn("Today: 3 answers, 33% right.", text)
		self.assertIn("У лікаря: started 1 of 25, learned 0", dialog.setsList.GetStrings())
		self.assertEqual(dialog.hardWordsList.GetStrings(), ["der Arzt - лікар, 2 mistakes"])
		self.click(dialog.practiseButton)
		self.assertIsInstance(self.window, windows.TrainingDialog)
		self.assertEqual(self.window.GetTitle(), "Hard words")
		runDelayed()
		self.assertIn("Into German. лікар", spoken[-1][0])
		self.press(wx.WXK_RETURN)
		self.answerRight()
		self.answerRight()
		self.click(self.window.practiseButton)
		self.assertEqual(self.window.GetTitle(), "Hard words")

	def chooseFile(self, path):
		"""Imitate the dialog that chooses a file, None cancels it."""
		dialog = MagicMock()
		dialog.__enter__.return_value = dialog
		dialog.ShowModal.return_value = wx.ID_CANCEL if path is None else wx.ID_OK
		dialog.GetPath.return_value = str(path)
		return patch.object(wx, "FileDialog", return_value=dialog)

	def test_progress_is_carried_in_a_file(self):
		file = self.folder / "export" / "wortly.json"
		self.startTraining(exercises.UK_TO_DE, newWords=1)
		self.window.answerField.SetValue("Arzt")
		self.press(wx.WXK_RETURN)
		self.window.Close()
		dialog = self.showStatistics()
		with self.chooseFile(None):
			self.click(dialog.exportButton)
			self.click(dialog.importButton)
		self.assertEqual((dialogs, self.window), ([], dialog))
		with self.chooseFile(file):
			self.click(dialog.exportButton)
			self.assertIn("The progress is saved in the file wortly.json.", dialogs[-1])
			self.click(dialog.importButton)
			self.assertEqual(dialogs[-1], "The file has no newer results than this computer.")
			# Like another computer
			for name in ("progress.json", "history.jsonl", "backups/*.json"):
				for data in self.folder.glob(name):
					data.unlink()
			self.click(self.window.importButton)
		self.assertEqual(dialogs[-1], "Newer results are added from the file: 1.")
		self.assertIsNot(self.window, dialog)
		text = self.window.GetChildren()[0].GetLabel()
		self.assertIn("Words started: 1 of", text)
		self.assertIn("Today: 1 answer", text)
		file.write_text("{}", encoding="utf-8")
		with self.chooseFile(file):
			self.click(self.window.importButton)
		self.assertEqual(dialogs[-1], "This file has no progress of Wortly.")
		with self.chooseFile(self.folder / "absent.json"):
			self.click(self.window.importButton)
		self.assertEqual(dialogs[-1], "The progress could not be imported.")
		with self.chooseFile(self.folder):
			self.click(self.window.exportButton)
		self.assertEqual(dialogs[-1], "The progress could not be exported. Try another folder.")

	def test_add_on_is_not_disturbed_while_a_file_is_chosen(self):
		dialog = self.showStatistics()

		def use():
			with patch.object(dialog, "Raise", side_effect=AssertionError):
				self.manager.open()
				self.manager.startDaily()
			self.manager.terminate()
			return wx.ID_OK

		with self.chooseFile(self.folder / "absent.json") as fileDialog:
			fileDialog.return_value.ShowModal = use
			self.click(dialog.importButton)
		self.assertEqual((dialogs, self.window), ([], dialog))

	def test_statistics_with_an_unreadable_history(self):
		(self.folder / "history.jsonl").mkdir()
		self.assertIn("Today: no answers.", self.showStatistics().GetChildren()[0].GetLabel())
		self.assertEqual(len(errors), 1)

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

	def test_word_without_an_example(self):
		dialog = self.browse()
		word = replace(dialog._word, example={})
		spoken.clear()
		with patch.object(type(dialog), "_word", word):
			self.press(wx.WXK_F6, focus=dialog.wordsList)
		self.assertEqual((spoken, self.manager._audio.played), ([["There is no example for this word."]], []))

	def test_voices_alternate_when_a_word_is_repeated(self):
		voices = []

		def find(_folder, _setId, _wordId, _kind, voice, _text):
			voices.append(voice)
			return []

		dialog = self.browse()
		with patch.object(module("speaker"), "findRecordings", find):
			for _number in range(4):
				self.press(wx.WXK_F3, focus=dialog.wordsList)
		# The slow repetition has the same voice
		self.assertEqual(voices, [voices[0]] * 2 + [voices[0].other] * 2)
		self.assertEqual(self.manager._audio.slow[-4:], [False, True] * 2)

	def test_only_the_same_text_is_repeated_slowly(self):
		dialog, slow = self.browse(), self.manager._audio.slow
		for key in (wx.WXK_F3, wx.WXK_F4, wx.WXK_F4, wx.WXK_F6, wx.WXK_F6, wx.WXK_F3):
			self.press(key, focus=dialog.wordsList)
		self.choose(dialog, "helfen")
		self.choose(dialog, "arzt")
		self.press(wx.WXK_F3, focus=dialog.wordsList)
		self.assertEqual(slow, [False, False, True, False, True, False, False])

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
		dialog.exerciseChoice.SetSelection(exercises.EXERCISES.index(exercises.PLURAL))
		dialog.exerciseChoice.ProcessEvent(wx.CommandEvent(wx.wxEVT_CHOICE, dialog.exerciseChoice.GetId()))
		texts = dialog.wordSetChoice.GetStrings()
		unsuitable = [not exercises.PLURAL.getWords(wordSet.words) for wordSet in dialog._wordSets]
		self.assertEqual(["not for this exercise" in text for text in texts], unsuitable)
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
		text = self.manager._suggestAnotherChoice(nouns, exercises.VERB_FORMS)
		self.assertIn("“Three forms of verbs” needs verbs", text)
		self.assertIn("for example “Plural of nouns”", text)

	def test_conjugation_training(self):
		self.startTraining(exercises.CONJUGATION_PRESENT)
		self.assertRegex(self.window.questionField.GetValue(), r"^.+\. \w+, Präsens, [\w/]+$")
		self.press(wx.WXK_RETURN)
		self.assertIn("Type the right answer:", self.window.resultField.GetValue())

	def test_training_window(self):
		self.startTraining()
		dialog = self.window
		tabOrder = controls(dialog)
		self.assertEqual(tabOrder[:4], [dialog.questionField, dialog.answerField, dialog.proceedButton, dialog.resultField])
		self.assertEqual(
			[button.GetLabel()[-3:-1] for button in tabOrder[4:-1]], ["F2", "F3", "F4", "F5", "F6", "F7", "F8"],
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
		label = dialog.answerField.GetPrevSibling()
		dialog.answerField.SetValue("Arztin")
		self.press(wx.WXK_RETURN)
		for _number in range(2):
			self.assertEqual((label.GetLabel(), dialog.answerField.GetValue()), ("Type the right &answer:", ""))
			self.assertEqual((dialog.questionField.GetValue(), dialog.proceedButton.GetLabel()), ("лікарка", "Chec&k"))
			self.assertIn("Forgotten umlaut", dialog.resultField.GetValue())
			self.press(wx.WXK_RETURN)
		for _number in range(2):
			dialog.answerField.SetValue("Aerztin")
			self.press(wx.WXK_NUMPAD_ENTER)
			self.assertEqual((label.GetLabel(), dialog.proceedButton.GetLabel()), ("&Answer in German:", "&Next"))
			self.press(wx.WXK_NUMPAD_ENTER)
		summary = self.window
		self.assertIsInstance(summary, windows.SummaryDialog)
		self.assertEqual(summary.hardWordsList.GetStrings(), ["die Ärztin - лікарка, 1 mistake"])
		self.assertIs(summary.GetDefaultItem(), summary.practiseButton)
		self.click(summary.practiseButton)
		self.assertIsInstance(self.window, windows.TrainingDialog)

	def test_voices_continue_when_the_mistakes_are_practised(self):
		speaker, voices = module("speaker"), []

		def find(_folder, _setId, _wordId, _kind, voice, _text):
			voices.append(voice)
			return []

		with patch.object(speaker, "findRecordings", find):
			self.startTraining(exercises.DE_TO_UK, newWords=1)
			trained = self.window
			self.press(wx.WXK_RETURN)
			for _number in range(2):
				trained.answerField.SetValue(trained._trainer._session.word.translations[0])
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
		ukrainian, german, belarusian = map(loadTranslations, ("uk", "de", "be"))
		for close, translate in (
			("&Close", str),
			("&Закрити", lambda text: ukrainian.get(text, text)),
			("&Schließen", lambda text: german.get(text, text)),
			("&Close", lambda text: belarusian.get(text, text)),
			("&Закрыть", lambda text: belarusian.get(text, text)),
		):
			translations = types.SimpleNamespace(gettext=translate, ngettext=lambda one, many, count: one if count == 1 else many)
			with patch.object(sys.modules["addonHandler"].getCodeAddon(), "getTranslationsInstance", lambda translations=translations: translations):
				self.browse()
				self.assertUniqueAccessKeys(close)
				self.window.Close()
				self.assertUniqueAccessKeys(close)
				self.window.Close()
				self.startTraining(newWords=1)
				self.assertUniqueAccessKeys(close)
				self.press(wx.WXK_RETURN)
				# The label of the answer field has changed, then the button Check becomes Next
				self.assertUniqueAccessKeys(close)
				self.answerRight(isNext=False)
				self.assertUniqueAccessKeys(close)
				self.window._closeWith(self.window._onFinished)
				self.assertTrue(self.window.practiseButton)
				self.assertUniqueAccessKeys(close)
				self.window.Close()
				for wordId in ("arzt", "aerztin"):
					self.setCard(wordId, "uk2de", 1)
				with patch.object(windows, "getOption", lambda name: 1 if name == "dailyLimit" else options[name]):
					self.startDaily()
					self.press(wx.WXK_RETURN)
					self.window._closeWith(self.window._onFinished)
				self.assertTrue(self.window.practiseButton and self.window.continueButton)
				self.assertUniqueAccessKeys(close)
				self.window.Close()
				self.assertTrue(self.showStatistics().practiseButton)
				self.assertUniqueAccessKeys(close)
				self.window.Close()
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

	def test_correction_is_an_option(self):
		options["correctMistakes"] = False
		self.startTraining()
		self.press(wx.WXK_RETURN)
		self.assertEqual((self.window.resultField.GetValue(), self.window.proceedButton.GetLabel()), ("The right answer: der Arzt", "&Next"))
		self.press(wx.WXK_RETURN)
		self.assertEqual(self.window.questionField.GetValue(), "лікарка")

	def test_correction_with_buttons(self):
		"""The focus returns to the answer field, and nothing is told until NVDA has announced it."""
		self.startTraining(exercises.ARTICLE_BY_EAR)
		dialog, played = self.window, self.manager._audio.played
		for answer, label in (("x", "Chec&k"), ("", "Chec&k"), ("der Arzt", "&Next")):
			finishSpeaking()
			played.clear()
			dialog.answerField.SetValue(answer)
			self.click(dialog.proceedButton)
			self.assertIs(self.focus, dialog.answerField)
			self.assertEqual(played, [])
			runDelayed()
			finishSpeaking()
			self.assertEqual((played, dialog.proceedButton.GetLabel()), (["der Arzt"], label))

	def test_window_closed_in_the_middle_of_a_correction(self):
		self.startDaily(newWords=1)
		self.press(wx.WXK_RETURN)
		self.window.answerField.SetValue("x")
		self.press(wx.WXK_RETURN)
		self.window.Close()
		self.manager.open()
		self.assertEqual(self.window.dailyButton.GetLabel(), "&Today's training, to repeat: 1, new words: 1")

	def test_training_with_buttons(self):
		self.startTraining(exercises.ARTICLE_BY_EAR)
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
		self.startTraining(exercises.ARTICLE_BY_EAR)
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
		self.startTraining(exercises.ARTICLE_BY_EAR)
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

	def test_own_answer_works_in_the_next_training_and_is_listed(self):
		for change in (True, False):
			self.startTraining(exercises.DE_TO_UK, newWords=1)
			word = self.window._trainer._session.word
			self.window.answerField.SetValue("моє слово")
			self.press(wx.WXK_RETURN)
			if change:
				self.assertIn("Wrong.", self.window.resultField.GetValue())
				self.press(wx.WXK_F7)
			self.assertIn("Right.", self.window.resultField.GetValue())
			self.window.Close()
			for file in self.folder.rglob("progress*.json"):
				file.unlink()
		self.manager._browse(next(item for item in windows.loadWordSets(windows.WORDS_FOLDER)[0] if item.id == "a1/arzt"), exercises.DE_TO_UK)
		described = next(item for item in self.window._wordSet.words if item.id == word.id)
		self.assertIn("моє слово", described.translationsAlso)

	def test_lost_progress_is_restored_and_told_once(self):
		self.startTraining(newWords=1)
		self.press(wx.WXK_RETURN)
		self.window.Close()
		file = self.folder / "progress.json"
		saved = file.read_bytes()
		file.unlink()
		dialogs.clear()
		for _number in range(2):
			self.manager.open()
			self.window.Close()
		self.assertEqual(len(dialogs), 1)
		self.assertIn("restored from the copy", dialogs[0])
		self.assertEqual(file.read_bytes(), saved)

	def test_titles_are_in_the_language_of_nvda(self):
		wordSet = replace(windows.loadWordSets(windows.WORDS_FOLDER)[0][0], title={"uk": "У лікаря", "de": "Beim Arzt"})
		for language, title in (("uk", "У лікаря"), ("de", "Beim Arzt"), ("de_CH", "Beim Arzt"), ("en", "У лікаря")):
			state.language = language
			self.assertEqual(windows.getSetTitle(wordSet), title)
		options["language"], state.language = "be", "de"
		translated = windows.loadWordSets(windows.WORDS_FOLDER, "be")[0][0]
		self.assertEqual(windows.getSetTitle(translated), translated.title["be"])

	def test_words_are_in_the_chosen_language(self):
		options["language"] = "be"
		self.manager.open()
		self.assertEqual({item.language for item in self.window._wordSets}, {"be"})

	def test_translations_are_spoken_in_the_chosen_language(self):
		options["language"], state.voiceLanguage = "be", "en"
		self.startTraining()
		# The introduction is Belarusian too if the translations of the texts are compiled
		languages = {item.value for item in spoken[-1] if isinstance(item, LangChangeCommand)}
		self.assertEqual(languages, {"be", None})

	def test_texts_are_in_the_language_of_the_active_profile(self):
		"""The language may change without the settings panel, with the profile of NVDA."""
		translations = MagicMock()
		options["language"] = "be"
		with (
			patch.object(module("translation"), "_translations"),
			patch.object(module("configuration").gettext, "translation", return_value=translations),
		):
			self.assertTrue(self.manager._prepare())
			self.assertIs(module("translation")._translations, translations)

	def test_no_word_sets(self):
		with patch.object(windows, "WORDS_FOLDER", self.folder):
			self.manager.open()
		self.assertEqual((len(dialogs), self.shown), (1, []))
