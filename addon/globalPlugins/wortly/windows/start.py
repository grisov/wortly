# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The first window: the choice of a word set and an exercise."""

from collections.abc import Callable, Sequence

import wx

from ..configuration import ADDON_SUMMARY
from ..learning.exercises import EXERCISES, Exercise
from ..learning.wordsets import WordSet
from ..translation import _, ngettext
from .base import BaseDialog, getSetTitle


def _describeWordSet(wordSet: WordSet, dueCount: int | None) -> str:
	count = len(wordSet.words)
	# Translators: A word set in the list, e.g. "At the doctor, A1, 25 words".
	# The title is the first, so it can be found by pressing its first letter
	text = ngettext("{title}, {level}, {count} word", "{title}, {level}, {count} words", count)
	# Translators: Stands in the list instead of the level, e.g. A1, for a word set made by the user
	text = text.format(level=wordSet.level or _("own"), title=getSetTitle(wordSet), count=count)
	if dueCount is None:
		# Translators: Added to a word set in the list if the chosen exercise can't be done with it,
		# e.g. it is about nouns and the set has only verbs
		text += ", " + _("not for this exercise")
	elif dueCount:
		# Translators: Added to a word set in the list if some of its words are to be repeated today
		text += ", " + _("to repeat: {count}").format(count=dueCount)
	return text


class StartDialog(BaseDialog):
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
		onOwnSets: Callable[[], None],
		onClosed: Callable[[], None],
	) -> None:
		"""Create the dialog.

		:param parent: the parent window
		:param wordSets: the word sets, at least one
		:param lastChoice: the id of the word set and the id of the exercise to select, if they exist
		:param countDue: counts what is to be repeated today in an exercise, None if the set has no suitable words
		:param describeDaily: gets the label of the button of today's training with the new words of a set
		:param onDaily: called with the chosen set to start today's training; the dialog stays open
		:param onStart: called with the chosen set and exercise; the dialog stays open
		:param onBrowse: called with the same to show the words of the set; the dialog stays open
		:param onStatistics: called with the same to show the statistics; the dialog stays open
		:param onOwnSets: called to open the folder with the word sets of the user; the dialog stays open
		:param onClosed: called when the user closes the dialog
		"""
		super().__init__(parent, ADDON_SUMMARY, onClosed)
		self._wordSets = wordSets
		self._countDue = countDue
		self._describeDaily = describeDaily
		lastSetId, lastExercise = lastChoice
		setIds = [wordSet.id for wordSet in wordSets]
		lastIndex = setIds.index(lastSetId) if lastSetId in setIds else 0
		# The first control and the first focus: Enter begins the most useful training
		self.dailyButton: wx.Button = self._helper.addItem(
			wx.Button(self, label=describeDaily(wordSets[lastIndex])),
		)
		self.dailyButton.Bind(wx.EVT_BUTTON, lambda event: onDaily(self._getWordSet()))
		self.wordSetChoice = self._helper.addLabeledControl(
			# Translators: The label of the list of word sets
			_("&Word set:"),
			wx.Choice,
			choices=[_describeWordSet(wordSet, 0) for wordSet in wordSets],
		)
		self.wordSetChoice.SetSelection(lastIndex)
		self.wordSetChoice.Bind(wx.EVT_CHOICE, self.onWordSetChoice)
		self.exerciseChoice = self._helper.addLabeledControl(
			# Translators: The label of the list of exercises
			_("&Exercise:"),
			wx.Choice,
			choices=[exercise.name for exercise in EXERCISES],
		)
		exercises = [exercise.id for exercise in EXERCISES]
		self.exerciseChoice.SetSelection(exercises.index(lastExercise) if lastExercise in exercises else 0)
		self.exerciseChoice.Bind(wx.EVT_CHOICE, self.onExerciseChoice)
		self._showDueCounts()
		buttons = self._addButtonRow()
		self.startButton = self._addButton(
			buttons,
			# Translators: The button that starts the training
			_("&Start"),
			lambda: onStart(self._getWordSet(), self._getExercise()),
		)
		self.startButton.SetDefault()
		self.browseButton = self._addButton(
			buttons,
			# Translators: The button that shows the words of the chosen set
			_("&Get to know the words"),
			lambda: onBrowse(self._getWordSet(), self._getExercise()),
		)
		self.statisticsButton = self._addButton(
			buttons,
			# Translators: The button that shows the statistics of learning
			_("St&atistics"),
			lambda: onStatistics(self._getWordSet(), self._getExercise()),
		)
		self.ownSetsButton = self._addButton(
			buttons,
			# Translators: The button that opens the folder with the word sets made by the user
			_("&My word sets"),
			onOwnSets,
		)
		self._addCloseButton(buttons)
		self._complete(self.dailyButton)

	def _getWordSet(self) -> WordSet:
		return self._wordSets[self.wordSetChoice.GetSelection()]

	def _getExercise(self) -> Exercise:
		return EXERCISES[self.exerciseChoice.GetSelection()]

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
