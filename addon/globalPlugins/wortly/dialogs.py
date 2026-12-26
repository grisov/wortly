# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The windows of the add-on: the choice of an exercise, the training and its summary."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, cast, override

import addonHandler
import gui
import languageHandler
import queueHandler
import wx
from gui import guiHelper
from gui.message import DialogType, MessageDialog, ReturnCode
from logHandler import log

from .audio import GermanAudio
from .configuration import ADDON_SUMMARY, getAddonConfig, getDataFolder, getOption
from .daily import DailyPlan
from .exercises import Exercise, Question
from .messages import (
	describeProgress,
	describeWord,
	getDailyLabel,
	getExerciseName,
	getHardWords,
	getOverview,
	getSetStatistics,
	getLeftCount,
	getSummary,
	getWordTitle,
	spell,
)
from .overview import HARD_WORDS_DAYS, Overview, readHistory
from .recordings import RecordingKind, RecordingVoice
from .repetition import Progress, countDueQuestions, selectExtraQuestions, selectQuestions
from .session import Session
from .speaker import Speaker
from .storage import Storage
from .trainer import Trainer
from .wordsets import Word, WordSet, loadWordSets

try:
	addonHandler.initTranslation()
except addonHandler.AddonError:
	log.warning("Unable to init translations. This may be because the addon is running from NVDA scratchpad.")
_: Callable[[str], str]
ngettext: Callable[[str, str, int], str]

WORDS_FOLDER = Path(__file__).with_name("words")
TEXT_FIELD_SIZE = (500, 60)
DETAILS_FIELD_SIZE = (500, 200)
# The main window of NVDA is hidden, so wxWidgets makes the active window the owner of a new dialog instead.
# It would be the previous window of the add-on, and Windows would destroy the new one together with it.
DIALOG_STYLE = wx.DEFAULT_DIALOG_STYLE | wx.DIALOG_NO_PARENT


def getMainFrame() -> Any:
	"""Get the main window of NVDA, the parent of all dialogs.
	NVDA declares it as None until the GUI is initialized, which is done before the plugins are loaded.

	:return: gui.mainFrame
	"""
	return cast(Any, gui).mainFrame


def getSetTitle(wordSet: WordSet) -> str:
	"""Get the title of a word set in the language of NVDA, in Ukrainian if there is no title in it.

	:param wordSet: the word set
	:return: the title, e.g. "Beim Arzt"
	"""
	language = languageHandler.getLanguage().split("_")[0]
	return wordSet.title.get(language, wordSet.title["uk"])


def _describeWordSet(wordSet: WordSet, dueCount: int | None) -> str:
	count = len(wordSet.words)
	# Translators: A word set in the list, e.g. "At the doctor, A1, 25 words".
	# The title is the first, so it can be found by pressing its first letter
	text = ngettext("{title}, {level}, {count} word", "{title}, {level}, {count} words", count)
	text = text.format(level=wordSet.level, title=getSetTitle(wordSet), count=count)
	if dueCount is None:
		# Translators: Added to a word set in the list if the chosen exercise can't be done with it,
		# e.g. it is about nouns and the set has only verbs
		text += ", " + _("not for this exercise")
	elif dueCount:
		# Translators: Added to a word set in the list if some of its words are to be repeated today
		text += ", " + _("to repeat: {count}").format(count=dueCount)
	return text


class StartDialog(wx.Dialog):
	"""The choice of the word set and the exercise."""

	def __init__(
		self,
		parent: wx.Window | None,
		wordSets: Sequence[WordSet],
		lastChoice: tuple[str, str],
		countDue: Callable[[WordSet, Exercise], int | None],
		describeDaily: Callable[[WordSet], str],
		onDaily: Callable[[WordSet], None],
		onStart: Callable[[WordSet, Exercise], None],
		onBrowse: Callable[[WordSet, Exercise], None],
		onStatistics: Callable[[WordSet, Exercise], None],
		onClosed: Callable[[], None],
	) -> None:
		"""Create the dialog.

		:param parent: the parent window
		:param wordSets: the word sets, at least one
		:param lastChoice: the id of the word set and the value of the exercise to select, if they exist
		:param countDue: counts what is to be repeated today in an exercise, None if the set has no suitable words
		:param describeDaily: gets the label of the button of today's training with the new words of a set
		:param onDaily: called with the chosen set to start today's training; the dialog stays open
		:param onStart: called with the chosen set and exercise; the dialog stays open
		:param onBrowse: called with the same to show the words of the set; the dialog stays open
		:param onStatistics: called with the same to show the statistics; the dialog stays open
		:param onClosed: called when the user closes the dialog
		"""
		super().__init__(parent, title=ADDON_SUMMARY, style=DIALOG_STYLE)
		self._wordSets = wordSets
		self._countDue = countDue
		self._describeDaily = describeDaily
		self._onStart = onStart
		self._onBrowse = onBrowse
		self._onClosed = onClosed
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		lastSetId, lastExercise = lastChoice
		setIds = [wordSet.id for wordSet in wordSets]
		lastIndex = setIds.index(lastSetId) if lastSetId in setIds else 0
		# The first control and the first focus: Enter begins the most useful training
		self.dailyButton: wx.Button = helper.addItem(
			wx.Button(self, label=describeDaily(wordSets[lastIndex])),
		)
		self.dailyButton.Bind(wx.EVT_BUTTON, lambda event: onDaily(self._getWordSet()))
		self.wordSetChoice = helper.addLabeledControl(
			# Translators: The label of the list of word sets
			_("&Word set:"),
			wx.Choice,
			choices=[_describeWordSet(wordSet, 0) for wordSet in wordSets],
		)
		self.wordSetChoice.SetSelection(lastIndex)
		self.wordSetChoice.Bind(wx.EVT_CHOICE, self.onWordSetChoice)
		self.exerciseChoice = helper.addLabeledControl(
			# Translators: The label of the list of exercises
			_("&Exercise:"),
			wx.Choice,
			choices=[getExerciseName(exercise) for exercise in Exercise],
		)
		exercises = [exercise.value for exercise in Exercise]
		self.exerciseChoice.SetSelection(exercises.index(lastExercise) if lastExercise in exercises else 0)
		self.exerciseChoice.Bind(wx.EVT_CHOICE, self.onExerciseChoice)
		self._showDueCounts()
		buttons = helper.addDialogDismissButtons(guiHelper.ButtonHelper(wx.HORIZONTAL))
		# Translators: The button that starts the training
		self.startButton: wx.Button = buttons.addButton(self, label=_("&Start"))
		self.startButton.Bind(wx.EVT_BUTTON, self.onStartButton)
		self.startButton.SetDefault()
		# Translators: The button that shows the words of the chosen set
		self.browseButton: wx.Button = buttons.addButton(self, label=_("&Get to know the words"))
		self.browseButton.Bind(wx.EVT_BUTTON, self.onBrowseButton)
		# Translators: The button that shows the statistics of learning
		self.statisticsButton: wx.Button = buttons.addButton(self, label=_("St&atistics"))
		self.statisticsButton.Bind(
			wx.EVT_BUTTON,
			lambda event: onStatistics(self._getWordSet(), self._getExercise()),
		)
		closeButton: wx.Button = buttons.addButton(self, id=wx.ID_CLOSE)
		closeButton.Bind(wx.EVT_BUTTON, lambda event: self.Close())
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		mainSizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(mainSizer)
		self.CentreOnScreen()
		self.dailyButton.SetFocus()

	def _getWordSet(self) -> WordSet:
		return self._wordSets[self.wordSetChoice.GetSelection()]

	def _getExercise(self) -> Exercise:
		return list(Exercise)[self.exerciseChoice.GetSelection()]

	def _showDueCounts(self) -> None:
		"""Tell in the list of word sets how much is to be repeated today in the chosen exercise."""
		for index, wordSet in enumerate(self._wordSets):
			text = _describeWordSet(wordSet, self._countDue(wordSet, self._getExercise()))
			if text != self.wordSetChoice.GetString(index):
				self.wordSetChoice.SetString(index, text)

	def onWordSetChoice(self, event: wx.CommandEvent) -> None:
		"""Update the number of new words in today's training.

		:param event: the event of the list of word sets
		"""
		self.dailyButton.SetLabel(self._describeDaily(self._getWordSet()))

	def onExerciseChoice(self, event: wx.CommandEvent) -> None:
		"""Update the list of word sets for another exercise.

		:param event: the event of the list of exercises
		"""
		self._showDueCounts()

	def onStartButton(self, event: wx.CommandEvent) -> None:
		"""Start the training.

		:param event: the event of the button
		"""
		self._onStart(self._getWordSet(), self._getExercise())

	def onBrowseButton(self, event: wx.CommandEvent) -> None:
		"""Show the words of the chosen set.

		:param event: the event of the button
		"""
		self._onBrowse(self._getWordSet(), self._getExercise())

	def onClose(self, event: wx.CloseEvent) -> None:
		"""Destroy the dialog.

		:param event: the closing event
		"""
		self._onClosed()
		self.Destroy()


class ActionDialog(wx.Dialog):
	"""A window whose actions have both function keys and buttons."""

	def __init__(self, parent: wx.Window | None, title: str) -> None:
		"""Create an empty window.

		:param parent: the parent window
		:param title: the title of the window
		"""
		super().__init__(parent, title=title, style=DIALOG_STYLE)
		self._isClosed = False
		self._keyActions: dict[int, Callable[[], None]] = {}
		self.Bind(wx.EVT_CHAR_HOOK, self.onCharHook)

	def _addActions(
		self,
		helper: guiHelper.BoxSizerHelper,
		actions: Sequence[tuple[int, str, Callable[[], None]]],
	) -> list[wx.Button]:
		"""Add a row of buttons.

		:param helper: the contents of the window
		:param actions: the key code, the label with the name of the key and the action of each button
		:return: the buttons
		"""
		row = guiHelper.ButtonHelper(wx.HORIZONTAL)
		buttons: list[wx.Button] = []
		for key, label, action in actions:
			self._keyActions[key] = action
			buttons.append(self._addButton(row, label, action))
		helper.addItem(row)
		return buttons

	def _addButton(
		self,
		buttons: guiHelper.ButtonHelper,
		label: str,
		action: Callable[[], None],
	) -> wx.Button:
		button: wx.Button = buttons.addButton(self, label=label)
		button.Bind(wx.EVT_BUTTON, lambda event: self._queueAction(action))
		return button

	def _isReady(self) -> bool:
		"""Whether the user may act now."""
		return not self._isClosed

	def _queueAction(self, action: Callable[[], None]) -> None:
		"""Run an action after NVDA has handled the pressed key: the key cancels speech,
		so a message spoken immediately would be interrupted.

		:param action: the action
		"""

		def run() -> None:
			if self._isReady():
				action()

		queueHandler.queueFunction(queueHandler.eventQueue, run)

	def onCharHook(self, event: wx.KeyEvent) -> None:
		"""Handle the function keys.

		:param event: the event of the pressed key
		"""
		action = self._keyActions.get(event.GetKeyCode())
		if action is None or event.GetModifiers() != wx.MOD_NONE:
			event.Skip()
		elif not event.IsAutoRepeat():
			self._queueAction(action)


class TrainingDialog(ActionDialog):
	"""The training window. The focus stays in the answer field, all actions have keys and buttons."""

	def __init__(
		self,
		parent: wx.Window | None,
		title: str,
		createTrainer: Callable[["TrainingDialog"], Trainer],
		onFinished: Callable[[], None],
		onClosed: Callable[[], None],
	) -> None:
		"""Create the window; start() begins the training after the window is shown.

		:param parent: the parent window
		:param title: the title of the window
		:param createTrainer: creates the trainer that uses this window
		:param onFinished: called when there are no more words, instead of onClosed
		:param onClosed: called when the user closes the window
		"""
		super().__init__(parent, title)
		self._onFinished = onFinished
		self._onClosed = onClosed
		self._trainer = createTrainer(self)
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Multi-line, because NVDA reads single-line read-only fields as a part of the text of the dialog
		readOnly = wx.TE_MULTILINE | wx.TE_READONLY
		self.questionField = helper.addLabeledControl(
			# Translators: The label of the read-only field with the question
			_("&Question:"),
			wx.TextCtrl,
			style=readOnly,
			size=self.FromDIP(wx.Size(*TEXT_FIELD_SIZE)),
		)
		# The label depends on the exercise and is set together with the question
		self.answerField = helper.addLabeledControl("", wx.TextCtrl)
		self._answerLabel = cast(wx.StaticText, self.answerField.GetPrevSibling())
		checkButtons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		self.proceedButton = self._addButton(checkButtons, self._getProceedLabel(False), self.proceed)
		helper.addItem(checkButtons)
		self.resultField = helper.addLabeledControl(
			# Translators: The label of the read-only field with the result of the checked answer
			_("&Result:"),
			wx.TextCtrl,
			style=readOnly,
			size=self.FromDIP(wx.Size(*TEXT_FIELD_SIZE)),
		)
		trainer = self._trainer
		self._addActions(
			helper,
			(
				# Translators: A button of the training window, F2 is its key
				(wx.WXK_F2, _("Repeat the question (F2)"), trainer.repeatQuestion),
				# Translators: A button of the training window, F3 is its key
				(wx.WXK_F3, _("Pronunciation (F3)"), trainer.pronounce),
				# Translators: A button of the training window, F4 is its key
				(wx.WXK_F4, _("Hint (F4)"), trainer.hint),
				# Translators: A button of the training window, F5 is its key
				(wx.WXK_F5, _("Spell the right answer (F5)"), trainer.spellAnswer),
				# Translators: A button of the training window, F6 is its key
				(wx.WXK_F6, _("Progress of the training (F6)"), trainer.reportProgress),
			),
		)
		self._addActions(
			helper,
			(
				# Translators: A button of the training window, F7 is its key
				(wx.WXK_F7, _("My answer is right too (F7)"), trainer.changeOwnAnswer),
				# Translators: A button of the training window, F8 is its key
				(wx.WXK_F8, _("Copy the word and my answer (F8)"), trainer.copyReport),
			),
		)
		buttons = helper.addDialogDismissButtons(guiHelper.ButtonHelper(wx.HORIZONTAL))
		closeButton: wx.Button = buttons.addButton(self, id=wx.ID_CLOSE)
		closeButton.Bind(wx.EVT_BUTTON, lambda event: self.Close())
		self.proceedButton.SetDefault()
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		mainSizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(mainSizer)
		self.CentreOnScreen()
		self.answerField.SetFocus()

	@staticmethod
	def _getProceedLabel(isChecked: bool) -> str:
		# Translators: The button that goes to the next question after the answer is checked
		# or finishes the training after the last one
		nextLabel = _("&Next")
		# Translators: The button that checks the typed answer
		return nextLabel if isChecked else _("Chec&k")

	def start(self) -> None:
		"""Begin the training, after the window is shown."""
		self._trainer.start()

	@override
	def _isReady(self) -> bool:
		return super()._isReady() and self._trainer.isReady

	@override
	def onCharHook(self, event: wx.KeyEvent) -> None:
		"""Handle Enter in addition to the function keys.

		:param event: the event of the pressed key
		"""
		isEnter = event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)
		if not isEnter or event.GetModifiers() != wx.MOD_NONE:
			super().onCharHook(event)
		elif event.IsAutoRepeat():
			# Ignored: Enter held down must not check the next answer while it is still empty
			pass
		elif isinstance(self.FindFocus(), wx.Button):
			event.Skip()
		else:
			self._queueAction(self.proceed)

	def proceed(self) -> None:
		"""Check the answer or go to the next question. The focus returns to the answer field."""
		isFocusMoving = self.FindFocus() is not self.answerField
		if isFocusMoving:
			self.answerField.SetFocus()
		self._trainer.proceed(isFocusMoving)

	def showQuestion(self, question: str, answerLabel: str) -> None:
		"""Show a new question.

		:param question: the text of the question, without the answer
		:param answerLabel: the label of the answer field, it tells what to type
		"""
		if answerLabel != self._answerLabel.GetLabel():
			self._answerLabel.SetLabel(answerLabel)
			self.Fit()
		self.questionField.ChangeValue(question)
		self.resultField.ChangeValue("")
		self.answerField.ChangeValue("")

	def setChecked(self, isChecked: bool) -> None:
		"""Change the button to the next action. NVDA announces a new label only if the button is focused.

		:param isChecked: whether the answer is checked
		"""
		self.proceedButton.SetLabel(self._getProceedLabel(isChecked))

	def showResult(self, result: str) -> None:
		"""Show the result of the checked answer.

		:param result: the text of the result
		"""
		self.resultField.ChangeValue(result)

	def getAnswer(self) -> str:
		"""Get the typed answer.

		:return: the text of the answer field
		"""
		return self.answerField.GetValue()

	def finish(self) -> None:
		"""Close the window: there are no more words."""
		self._closeWith(self._onFinished)

	def onClose(self, event: wx.CloseEvent) -> None:
		"""Stop the training.

		:param event: the closing event
		"""
		self._closeWith(self._onClosed)

	def _closeWith(self, callback: Callable[[], None]) -> None:
		if self._isClosed:
			return
		self._isClosed = True
		self._trainer.close()
		callback()
		self.Destroy()


class WordsDialog(ActionDialog):
	"""The words of a set with everything about them, to get to know them before the training."""

	def __init__(
		self,
		parent: wx.Window | None,
		wordSet: WordSet,
		progress: Progress,
		speaker: Speaker,
		onClosed: Callable[[], None],
	) -> None:
		"""Create the window.

		:param parent: the parent window
		:param wordSet: the word set
		:param progress: the progress of all words
		:param speaker: speaks the messages and plays German words
		:param onClosed: called when the window is closed
		"""
		# Translators: The title of the window with the words of a set
		title = _("Getting to know the words: {wordSet}")
		super().__init__(parent, title.format(wordSet=getSetTitle(wordSet)))
		self._wordSet = wordSet
		self._progress = progress
		self._speaker = speaker
		self._onClosed = onClosed
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.wordsList = helper.addLabeledControl(
			# Translators: The label of the list of words
			_("&Words:"),
			wx.ListBox,
			choices=[getWordTitle(word) for word in wordSet.words],
		)
		self.wordsList.SetSelection(0)
		self.wordsList.Bind(wx.EVT_LISTBOX, self.onWordChoice)
		self.detailsField = helper.addLabeledControl(
			# Translators: The label of the read-only field with everything about the selected word
			_("&About the word:"),
			wx.TextCtrl,
			style=wx.TE_MULTILINE | wx.TE_READONLY,
			size=self.FromDIP(wx.Size(*DETAILS_FIELD_SIZE)),
		)
		pronounceButton, *_others = self._addActions(
			helper,
			(
				# Translators: A button of the window with words, F3 is its key
				(wx.WXK_F3, _("Pronunciation (F3)"), self.pronounce),
				# Translators: A button of the window with words, F4 is its key
				(wx.WXK_F4, _("Plural or verb forms (F4)"), self.pronounceForms),
				# Translators: A button of the window with words, F5 is its key
				(wx.WXK_F5, _("Spell the word (F5)"), self.spell),
				# Translators: A button of the window with words, F6 is its key
				(wx.WXK_F6, _("Example (F6)"), self.pronounceExample),
			),
		)
		buttons = helper.addDialogDismissButtons(guiHelper.ButtonHelper(wx.HORIZONTAL))
		closeButton: wx.Button = buttons.addButton(self, id=wx.ID_CLOSE)
		closeButton.Bind(wx.EVT_BUTTON, lambda event: self.Close())
		pronounceButton.SetDefault()
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		self._showDetails()
		mainSizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(mainSizer)
		self.CentreOnScreen()
		self.wordsList.SetFocus()

	@property
	def _word(self) -> Word:
		return self._wordSet.words[self.wordsList.GetSelection()]

	def _showDetails(self) -> None:
		progress = describeProgress(self._progress, self._wordSet.id, self._word, date.today())
		self.detailsField.ChangeValue(f"{describeWord(self._word)}\n{progress}")

	def onWordChoice(self, event: wx.CommandEvent) -> None:
		"""Show another word. The audio of the previous one stops, but not the speech: NVDA is reading the list.

		:param event: the event of the list
		"""
		self._speaker.stopAudio()
		self._showDetails()

	def pronounce(self) -> None:
		"""Play the word with its article, when asked again slowly.
		If the voices take turns, another one says it each next time."""
		kind = RecordingKind.ARTICLE if self._word.article else RecordingKind.WORD
		self._play(kind, self._word.full, isVoiceChanging=True)

	def pronounceForms(self) -> None:
		"""Play the plural of a noun or the three forms of a verb."""
		word = self._word
		if word.forms:
			self._play(RecordingKind.FORMS, Question(Exercise.VERB_FORMS, word).fullAnswer)
		elif word.plural and not word.pluralOnly:
			self._play(RecordingKind.PLURAL, word.fullPlural)
		else:
			self._speaker.interrupt()
			# Translators: Spoken when the user asks for the plural or the verb forms of a word without them
			self._speaker.say(_("There are no plural or verb forms for this word."))

	def pronounceExample(self) -> None:
		"""Play the German example, it is never recorded."""
		self._play(None, self._word.example["de"])

	def _play(self, kind: RecordingKind | None, text: str, isVoiceChanging: bool = False) -> None:
		self._speaker.pronounce(self._wordSet.id, self._word.id, kind, text, isVoiceChanging)

	def spell(self) -> None:
		"""Spell the word with its article."""
		self._speaker.interrupt()
		self._speaker.say(spell(self._word.full))

	def onClose(self, event: wx.CloseEvent) -> None:
		"""Stop the audio and destroy the window.

		:param event: the closing event
		"""
		self._isClosed = True
		self._speaker.close()
		self._onClosed()
		self.Destroy()


class StatisticsDialog(wx.Dialog):
	"""How many words are learned, the recent answers and the hardest words."""

	def __init__(
		self,
		parent: wx.Window | None,
		overview: Overview,
		onPractise: Callable[[], None],
		onClosed: Callable[[], None],
	) -> None:
		"""Create the dialog.

		:param parent: the parent window
		:param overview: the statistics
		:param onPractise: called to practise the hardest words, instead of onClosed
		:param onClosed: called when the user closes the dialog
		"""
		# Translators: The title of the window with the statistics of learning
		super().__init__(parent, title=_("Statistics"), style=DIALOG_STYLE)
		self._onClosed = onClosed
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# NVDA reads this text when the dialog is opened
		helper.addItem(wx.StaticText(self, label=getOverview(overview)))
		self.setsList = helper.addLabeledControl(
			# Translators: The label of the list of word sets in the statistics
			_("&Word sets:"),
			wx.ListBox,
			choices=[getSetStatistics(getSetTitle(wordSet), count) for wordSet, count in overview.sets],
		)
		self.setsList.SetSelection(0)
		if overview.hardest:
			self.hardWordsList = helper.addLabeledControl(
				# Translators: The label of the list of words with the largest number of mistakes
				_("&Hard words of the last 30 days:"),
				wx.ListBox,
				choices=getHardWords(overview.hardest),
			)
			self.hardWordsList.SetSelection(0)
		buttons = helper.addDialogDismissButtons(guiHelper.ButtonHelper(wx.HORIZONTAL))
		if overview.hardest:
			# Translators: The button that starts the training with the hardest words
			self.practiseButton: wx.Button = buttons.addButton(self, label=_("&Practise the hard words"))
			self.practiseButton.Bind(wx.EVT_BUTTON, lambda event: self._practise(onPractise))
		closeButton: wx.Button = buttons.addButton(self, id=wx.ID_CLOSE)
		closeButton.Bind(wx.EVT_BUTTON, lambda event: self.Close())
		closeButton.SetDefault()
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		mainSizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(mainSizer)
		self.CentreOnScreen()
		self.setsList.SetFocus()

	def _practise(self, onPractise: Callable[[], None]) -> None:
		onPractise()
		self.Destroy()

	def onClose(self, event: wx.CloseEvent) -> None:
		"""Destroy the dialog.

		:param event: the closing event
		"""
		self._onClosed()
		self.Destroy()


class SummaryDialog(wx.Dialog):
	"""The result of the finished training."""

	def __init__(
		self,
		parent: wx.Window | None,
		session: Session,
		remark: str,
		onContinue: Callable[[], None] | None,
		onPractise: Callable[[], None],
		onClosed: Callable[[], None],
	) -> None:
		"""Create the dialog.

		:param parent: the parent window
		:param session: the finished session
		:param remark: told after the result, may be empty
		:param onContinue: called to begin the next training instead of onClosed, None if there is nothing to ask
		:param onPractise: called to practise the words with mistakes again, instead of onClosed
		:param onClosed: called when the user closes the dialog
		"""
		# Translators: The title of the window with the result of the training
		super().__init__(parent, title=_("Result of the training"), style=DIALOG_STYLE)
		self._onClosed = onClosed
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# NVDA reads this text when the dialog is opened
		helper.addItem(wx.StaticText(self, label=f"{getSummary(session)} {remark}".strip()))
		hardWords = getHardWords(session.hardQuestions)
		if hardWords:
			self.hardWordsList = helper.addLabeledControl(
				# Translators: The label of the list of words with mistakes
				_("&Hard words:"),
				wx.ListBox,
				choices=hardWords,
			)
			self.hardWordsList.SetSelection(0)
		buttons = helper.addDialogDismissButtons(guiHelper.ButtonHelper(wx.HORIZONTAL))
		defaultButton: wx.Button | None = None
		if onContinue:
			# Translators: The button that begins the next part of today's training
			self.continueButton: wx.Button = buttons.addButton(self, label=_("Con&tinue the training"))
			self.continueButton.Bind(wx.EVT_BUTTON, lambda event: self._replaceWith(onContinue))
			defaultButton = self.continueButton
		if hardWords:
			# Translators: The button that starts the training with the words in which the user made mistakes
			self.practiseButton: wx.Button = buttons.addButton(self, label=_("&Practise the mistakes again"))
			self.practiseButton.Bind(wx.EVT_BUTTON, lambda event: self._replaceWith(onPractise))
			defaultButton = defaultButton or self.practiseButton
		self.closeButton: wx.Button = buttons.addButton(self, id=wx.ID_CLOSE)
		self.closeButton.Bind(wx.EVT_BUTTON, lambda event: self.Close())
		defaultButton = defaultButton or self.closeButton
		defaultButton.SetDefault()
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		mainSizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(mainSizer)
		self.CentreOnScreen()
		defaultButton.SetFocus()

	def _replaceWith(self, openNext: Callable[[], None]) -> None:
		"""Destroy the dialog after the next window is shown."""
		openNext()
		self.Destroy()

	def onClose(self, event: wx.CloseEvent) -> None:
		"""Destroy the dialog.

		:param event: the closing event
		"""
		self._onClosed()
		self.Destroy()


class WindowManager:
	"""Opens the windows of the add-on, only one at a time, and keeps what they share."""

	def __init__(self) -> None:
		"""Nothing is loaded until the first window is opened."""
		super().__init__()
		self._window: wx.Dialog | None = None
		self._isTerminated = False
		self._audio: GermanAudio | None = None
		self._wordSets: Sequence[WordSet] = ()
		self._storage = Storage(getDataFolder())
		# The voices of the recordings continue to take turns in the next training
		self._lastVoices: dict[tuple[str, str], RecordingVoice] = {}

	def _prepare(self) -> bool:
		"""Load the word sets, or bring the window that is already open to the front.

		:return: whether a new window may be opened
		"""
		if MessageDialog.blockingInstancesExist():
			MessageDialog.focusBlockingInstances()
			return False
		if self._window:
			self._window.Raise()
			return False
		wordSets, errors = loadWordSets(WORDS_FOLDER)
		for error in errors:
			log.error(error)
		if not wordSets:
			MessageDialog.alert(
				# Translators: An error message
				_("There are no word sets. Please install the add-on again."),
				ADDON_SUMMARY,
			)
			return False
		self._wordSets = wordSets
		self._tellRestored()
		return True

	def _tellRestored(self) -> None:
		"""Tell if the progress or the answers of the user were lost and are restored from a copy."""
		self._storage.load()
		self._storage.loadOwnAnswers()
		day = self._storage.takeRestoredDay()
		if day:
			MessageDialog.alert(
				_(
					# Translators: Told when a file is restored from its daily copy, {date} is e.g. 24.12.2026
					"The file with your progress or your answers was absent or damaged. "
					"It is restored from the copy of {date}.",
				).format(date=date.fromisoformat(day).strftime("%d.%m.%Y")),
				ADDON_SUMMARY,
			)

	def open(self) -> None:
		"""Open the start dialog or bring the window that is already open to the front."""
		if not self._prepare():
			return
		progress = self._storage.load()
		plan = DailyPlan.create(progress, self._wordSets, date.today())

		def countDue(wordSet: WordSet, exercise: Exercise) -> int | None:
			questions = exercise.ask(wordSet.id, wordSet.words)
			return countDueQuestions(progress, questions, date.today()) if questions else None

		def describeDaily(wordSet: WordSet) -> str:
			return getDailyLabel(*self._countDaily(plan, wordSet))

		lastChoice = getOption("wordSet"), getOption("exercise")
		self.show(
			StartDialog(
				getMainFrame(),
				self._wordSets,
				lastChoice,
				countDue,
				describeDaily,
				self._onDaily,
				self._onStart,
				self._browse,
				self._showStatistics,
				self.release,
			),
		)

	@staticmethod
	def _countDaily(plan: DailyPlan, wordSet: WordSet) -> tuple[int, int]:
		"""Count the words to be repeated and the new ones in today's training with the new words of a set."""
		chosen = plan.choose(wordSet.id, getOption("dailyLimit"), getOption("newWords"))
		new = {question.word.full for question in set(chosen).difference(plan.due)}
		return sum(question.word.full not in new for question in plan.due), len(new)

	def _getLastWordSet(self, wordSets: Sequence[WordSet]) -> WordSet:
		"""Get the word set chosen last time, or the first one."""
		lastSetId: str = getOption("wordSet")
		return next((item for item in wordSets if item.id == lastSetId), wordSets[0])

	def countDaily(self) -> tuple[int, int]:
		"""Count what today's training contains, without opening a window.

		:return: the number of words to be repeated and of new ones
		"""
		wordSets, _errors = loadWordSets(WORDS_FOLDER)
		if not wordSets:
			return 0, 0
		plan = DailyPlan.create(self._storage.load(), wordSets, date.today())
		return self._countDaily(plan, self._getLastWordSet(wordSets))

	def getLastAnswerTime(self) -> float | None:
		"""Get when the user answered last time.

		:return: the time by time.time(), None if it was long ago or never
		"""
		try:
			history = readHistory(self._storage.historyFile, date.today() - timedelta(days=HARD_WORDS_DAYS))
			record = next(history, None)
			return datetime.fromisoformat(record.time).timestamp() if record else None
		except (OSError, ValueError, OverflowError):
			log.warning("Unable to read the time of the last answer", exc_info=True)
			return None

	def terminate(self) -> None:
		"""Close the window and stop the audio."""
		self._isTerminated = True
		if self._window:
			self._window.Close(force=True)
		self._window = None
		if self._audio is not None:
			self._audio.terminate()
			self._audio = None

	def show(self, window: wx.Dialog) -> None:
		"""Show a window instead of the previous one, which destroys itself.

		:param window: the new window
		"""
		self._window = window
		mainFrame = getMainFrame()
		mainFrame.prePopup()
		window.Show()
		window.Raise()
		mainFrame.postPopup()

	def occupy(self, window: wx.Dialog) -> None:
		"""Do not open other windows until release() is called.

		:param window: a window that is already shown
		"""
		self._window = window

	def release(self) -> None:
		"""Forget the window, it is closed."""
		self._window = None

	@property
	def isBusy(self) -> bool:
		"""Whether a window is open."""
		return bool(self._window)

	def _onStart(self, wordSet: WordSet, exercise: Exercise) -> None:
		"""Choose the questions and replace the start dialog with the training window."""
		startDialog = self._window
		questions = exercise.ask(wordSet.id, wordSet.words)
		if not questions:
			MessageDialog.alert(self._suggestAnotherChoice(wordSet, exercise), ADDON_SUMMARY, startDialog)
			return
		progress = self._storage.load()
		newLimit: int = getOption("newWords")
		chosen = selectQuestions(progress, questions, date.today(), newLimit)
		if not chosen:
			with MessageDialog(
				startDialog,
				_(
					# Translators: A question shown when all words are learned for now
					"There is nothing to repeat in this exercise today. Do you want to practise anyway? "
					"Right answers will not change the dates of the next repetitions.",
				),
				ADDON_SUMMARY,
				DialogType.STANDARD,
				buttons=None,
			) as dialog:
				# Translators: The button that starts an extra practice when there is nothing to repeat
				dialog.addButton(ReturnCode.OK, label=_("&Practise"), defaultFocus=True)
				dialog.addCancelButton()
				if dialog.ShowModal() != ReturnCode.OK:
					return
			chosen = selectExtraQuestions(progress, questions)
		self._rememberChoice(wordSet, exercise)
		self._startTraining(
			chosen,
			progress,
			lambda session: self._showSummary(session, exercise, progress),
			exercise,
		)
		if startDialog:
			startDialog.Destroy()

	def startDaily(self) -> None:
		"""Begin today's training at once with the last chosen word set, without the start dialog."""
		if self._prepare():
			self._onDaily(self._getLastWordSet(self._wordSets))

	def _onDaily(self, wordSet: WordSet) -> None:
		"""Choose the questions of today's training and show its window instead of the current one."""
		previous = self._window
		progress = self._storage.load()
		plan = DailyPlan.create(progress, self._wordSets, date.today())
		chosen = plan.choose(wordSet.id, getOption("dailyLimit"), getOption("newWords"))
		if not chosen:
			MessageDialog.alert(
				" ".join([_("There is nothing to repeat today."), self._suggestNewWords(wordSet, plan)]),
				ADDON_SUMMARY,
				previous,
			)
			return
		getAddonConfig()["wordSet"] = wordSet.id
		self._startTraining(
			chosen,
			progress,
			lambda session: self._showDailySummary(session, wordSet, progress),
		)
		if previous:
			previous.Destroy()

	def _suggestNewWords(self, wordSet: WordSet, plan: DailyPlan) -> str:
		"""Tell where to find new words if there are none in the chosen set, otherwise nothing."""
		if plan.new.get(wordSet.id):
			return ""
		others = [item for item in self._wordSets if plan.new.get(item.id)]
		postponed = [item for item in self._wordSets if item.id in plan.postponed]
		if postponed and (wordSet in postponed or not others):
			# Translators: Told when there are no new words in today's training
			template = _(
				"The remaining new words of the set “{wordSet}” were already asked today in another exercise. "
				"They will be offered tomorrow.",
			)
			return template.format(wordSet=getSetTitle(wordSet if wordSet in postponed else postponed[0]))
		if not others:
			# Translators: Told when there are no new words in today's training
			return _("All words of all sets are already started.")
		# The next one in the list, or the first one after the end of the list
		following = next(
			(item for item in others if self._wordSets.index(item) > self._wordSets.index(wordSet)),
			others[0],
		)
		return _(
			# Translators: Told when there are no new words in today's training
			"All words of the set “{wordSet}” are already started. For new words choose another set, "
			"for example “{another}”.",
		).format(wordSet=getSetTitle(wordSet), another=getSetTitle(following))

	@staticmethod
	def _rememberChoice(wordSet: WordSet, exercise: Exercise) -> None:
		options = getAddonConfig()
		options["wordSet"], options["exercise"] = wordSet.id, exercise.value

	def _browse(self, wordSet: WordSet, exercise: Exercise) -> None:
		"""Show the words of a set."""
		self._rememberChoice(wordSet, exercise)
		own = self._storage.loadOwnAnswers()
		wordSet = replace(wordSet, words=tuple(map(own.extend, wordSet.words)))
		self._showBeforeStart(
			WordsDialog(getMainFrame(), wordSet, self._storage.load(), self._createSpeaker(), self._reopen),
		)

	def _showStatistics(self, wordSet: WordSet, exercise: Exercise) -> None:
		"""Show the statistics of all sets."""
		self._rememberChoice(wordSet, exercise)
		progress, today = self._storage.load(), date.today()
		try:
			since = today - timedelta(days=HARD_WORDS_DAYS - 1)
			history = list(readHistory(self._storage.historyFile, since))
		except OSError:
			log.error("Unable to read the history of answers", exc_info=True)
			history = []
		overview = Overview.create(progress, self._wordSets, history, today)

		def practise() -> None:
			questions = [question for question, _count in overview.hardest]
			# Translators: The title of the window of the training with the hardest words
			title = _("Hard words")
			self._startTraining(
				questions,
				progress,
				lambda session: self._showSummary(session, None, progress, title=title),
				title=title,
			)

		self._showBeforeStart(StatisticsDialog(getMainFrame(), overview, practise, self._reopen))

	def _showBeforeStart(self, window: wx.Dialog) -> None:
		"""Replace the start dialog with a window after which it opens again with the same choice."""
		startDialog = self._window
		self.show(window)
		if startDialog:
			startDialog.Destroy()

	def _reopen(self) -> None:
		"""Open the start dialog again when another window is closed."""
		self._window = None
		if not self._isTerminated:
			self.open()

	def _createSpeaker(self) -> Speaker:
		if self._audio is None:
			self._audio = GermanAudio()
		return Speaker(self._audio, self._lastVoices)

	def _suggestAnotherChoice(self, wordSet: WordSet, exercise: Exercise) -> str:
		"""Explain why a word set does not suit an exercise and what to choose instead."""
		if exercise.withVerbs:
			# Translators: Shown when the word set has no suitable verbs for the exercise
			text = _("The exercise “{exercise}” needs verbs, but the word set “{wordSet}” has none.")
		else:
			# Translators: Shown when the word set has no suitable nouns for the exercise
			text = _("The exercise “{exercise}” needs nouns, but the word set “{wordSet}” has none.")
		text = text.format(exercise=getExerciseName(exercise), wordSet=getSetTitle(wordSet))
		bestSet = max(self._wordSets, key=lambda item: len(exercise.getWords(item.words)))
		if exercise.getWords(bestSet.words):
			# Translators: Advice after a message that the word set does not suit the exercise
			advice = _("For this exercise choose another word set, for example “{wordSet}”.")
			text += " " + advice.format(wordSet=getSetTitle(bestSet))
		suitable = [item for item in Exercise if item.getWords(wordSet.words)]
		# Translators: Advice after a message that the word set does not suit the exercise
		advice = _("For this word set choose another exercise, for example “{exercise}”.")
		# The last one is the most special, e.g. about verbs for a set of verbs
		return f"{text} {advice.format(exercise=getExerciseName(suitable[-1]))}"

	def _startTraining(
		self,
		questions: Sequence[Question],
		progress: Progress,
		showSummary: Callable[[Session], None],
		exercise: Exercise | None = None,
		title: str = "",
	) -> None:
		"""Show the training window.

		:param questions: the questions to ask
		:param progress: the progress updated by the answers
		:param showSummary: called when all questions are answered
		:param exercise: the only exercise, None if it may change with every question
		:param title: the title of the window if there is no only exercise, today's training by default
		"""
		session = Session(questions, progress, own=self._storage.loadOwnAnswers())
		speaker = self._createSpeaker()
		window = TrainingDialog(
			getMainFrame(),
			# Translators: The title of the window of today's training
			title or (getExerciseName(exercise) if exercise else _("Today's training")),
			lambda view: Trainer(session, view, speaker, self._storage, progress, exercise),
			lambda: showSummary(session),
			self.release,
		)
		self.show(window)
		window.start()

	def _showSummary(
		self,
		session: Session,
		exercise: Exercise | None,
		progress: Progress,
		remark: str = "",
		onContinue: Callable[[], None] | None = None,
		title: str = "",
	) -> None:
		questions = [question for question, _count in session.hardQuestions]

		def practise() -> None:
			self._startTraining(
				questions,
				progress,
				lambda finished: self._showSummary(finished, exercise, progress, remark, onContinue, title),
				exercise,
				title,
			)

		self.show(
			SummaryDialog(
				getMainFrame(),
				session,
				remark,
				onContinue,
				practise,
				self.release,
			),
		)

	def _showDailySummary(self, session: Session, wordSet: WordSet, progress: Progress) -> None:
		"""Show the result of today's training and how much is left because of the limit of its length."""
		plan = DailyPlan.create(progress, self._wordSets, date.today())
		remarks = [getLeftCount(len(plan.due)), self._suggestNewWords(wordSet, plan)]

		def proceed() -> None:
			self._window = None
			self._onDaily(wordSet)

		self._showSummary(
			session,
			None,
			progress,
			" ".join(filter(None, remarks)),
			proceed if plan.due else None,
		)
