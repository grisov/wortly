# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The settings panel of the add-on."""

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import ClassVar, cast, override

import languageHandler
import wx
from gui import guiHelper, nvdaControls
from gui.settingsDialogs import SettingsPanel

from ..background.downloader import describeState
from ..configuration import (
	ADDON_SUMMARY,
	ALTERNATE_VOICES,
	MAX_DAILY_LIMIT,
	MAX_NEW_WORDS,
	MIN_DAILY_LIMIT,
	MIN_NEW_WORDS,
	WORDS_FOLDER,
	DownloadMode,
	ReminderInterval,
	ReminderKind,
	getAddonConfig,
	getDefaultRecordingsFolder,
	getOption,
	getRecordingsFolder,
	loadInterfaceTranslations,
)
from ..learning.wordsets import findLanguages
from ..sound.recordings import RecordingVoice
from ..sound.voice import getGermanVoices
from ..translation import _


class WortlySettingsPanel(SettingsPanel):
	"""The options of the add-on in the NVDA settings dialog."""

	title: str = ADDON_SUMMARY
	# Downloads the recordings, the argument is whether to tell that there is nothing to download.
	# Set while the add-on works: NVDA creates the panel itself
	onDownload: ClassVar[Callable[[bool], None] | None] = None

	@override
	def makeSettings(self, sizer: wx.BoxSizer) -> None:
		"""Create the controls.

		:param sizer: the sizer of the panel
		"""
		self._panelHelper = self._createHelper(self, sizer)
		# The lists by the names of their options, with the value of the option for each item
		self._choices: dict[str, tuple[wx.Choice, list[str]]] = {}
		# Translators: The name of a group of options in the settings panel: the language and the updates
		self._addGroup(_("General"))
		self._addLanguage()
		self._addUpdates()
		# Translators: The name of a group of options in the settings panel: the voices and the recordings of words
		self._addGroup(_("Pronunciation"))
		self._addVoices()
		self._addRecordings()
		# Translators: The name of a group of options in the settings panel: the numbers of words and the corrections
		self._addGroup(_("Training"))
		self._addTraining()
		# Translators: The name of a group of options in the settings panel: how often and in what way to remind
		self._addGroup(_("Reminders"))
		self._addReminder()

	@staticmethod
	def _createHelper(parent: wx.Window, sizer: wx.BoxSizer) -> guiHelper.BoxSizerHelper:
		# BoxSizerHelper works with any window, NVDA annotates its parent as a dialog
		return guiHelper.BoxSizerHelper(cast(wx.Dialog, parent), sizer=sizer)

	def _addGroup(self, label: str) -> None:
		"""Begin a group of options: NVDA tells its name when the focus moves into it.

		:param label: the name of the group
		"""
		sizer = wx.StaticBoxSizer(wx.VERTICAL, self, label=label)
		# The parent of the controls of the group
		self._box: wx.StaticBox = sizer.GetStaticBox()
		self._helper = self._createHelper(self._box, sizer)
		self._panelHelper.addItem(self._helper)

	def _addChoice(self, option: str, label: str, items: Mapping[str, str]) -> wx.Choice:
		"""Add a list with the values of an option.

		:param option: the name of the option
		:param label: the label of the list
		:param items: the texts by the values of the option, the current value is among them
		:return: the list
		"""
		choice = self._helper.addLabeledControl(label, wx.Choice, choices=list(items.values()))
		# Plain strings instead of the members of an enumeration, they are written to the configuration
		values = [str(value) for value in items]
		choice.SetSelection(values.index(getOption(option)))
		self._choices[option] = choice, values
		return choice

	def _addLanguage(self) -> None:
		# Translators: The first item in the list of languages of the add-on: the same language as in NVDA
		languages = {"": _("Automatic, as in NVDA")}
		for code in findLanguages(WORDS_FOLDER):
			description: str | None = languageHandler.getLanguageDescription(code)
			languages[code] = description or code
		# The chosen language that the add-on does not have any more
		chosen: str = getOption("language")
		languages.setdefault(chosen, chosen)
		self.languageChoice = self._addChoice(
			"language",
			# Translators: The label of the list in the settings panel with the languages of the add-on:
			# its texts and the translations of the words
			_("Lan&guage of Wortly and of the translations:"),
			languages,
		)

	def _addUpdates(self) -> None:
		self.updatesCheckBox: wx.CheckBox = self._helper.addItem(
			# Translators: A check box in the settings panel
			wx.CheckBox(self._box, label=_("Check for &updates once a day")),
		)
		self.updatesCheckBox.SetValue(getOption("checkUpdates"))

	def _addVoices(self) -> None:
		self.recordingVoiceChoice = self._addChoice(
			"recordingVoice",
			# Translators: The label of the list of voices of the recordings in the settings panel
			_("V&oice of the recordings:"),
			{
				# Translators: An item in the list of voices of the recordings: the female and the male voice take turns
				ALTERNATE_VOICES: _("Alternate"),
				# Translators: An item in the list of voices of the recordings
				RecordingVoice.FEMALE: _("Female"),
				# Translators: An item in the list of voices of the recordings
				RecordingVoice.MALE: _("Male"),
			},
		)
		# Translators: The first item in the list of German voices: the add-on chooses the voice itself
		voices = {"": _("Automatic")}
		voices.update(getGermanVoices())
		# Translators: The chosen German voice that is not installed now
		voices.setdefault(getOption("voice"), _("The chosen voice is not installed"))
		self.voiceChoice = self._addChoice(
			"voice",
			# Translators: The label of the list of German voices in the settings panel
			_("German &voice for the words without recordings:"),
			voices,
		)

	def _addRecordings(self) -> None:
		self.folderField = self._helper.addLabeledControl(
			# Translators: The label of the field with the path to the folder with recordings in the settings panel
			_("Folder with &recordings of words:"),
			wx.TextCtrl,
			value=str(getRecordingsFolder()),
			size=self.FromDIP(wx.Size(400, -1)),
		)
		# Translators: The button in the settings panel that opens the choice of the folder with recordings
		browseButton = self._helper.addItem(wx.Button(self._box, label=_("&Browse...")))
		browseButton.Bind(wx.EVT_BUTTON, self.onBrowseButton)
		self.downloadCheckBox: wx.CheckBox = self._helper.addItem(
			# Translators: A check box in the settings panel
			wx.CheckBox(self._box, label=_("&Download the recordings of words automatically")),
		)
		self.downloadCheckBox.SetValue(getOption("downloadRecordings") == DownloadMode.YES.value)
		# Translators: The button in the settings panel that downloads the absent and changed recordings at once
		self.downloadButton: wx.Button = self._helper.addItem(
			wx.Button(self._box, label=_("Download the recordings no&w")),
		)
		self.downloadButton.Bind(wx.EVT_BUTTON, self.onDownloadButton)
		self.stateField = self._helper.addLabeledControl(
			# Translators: The label of the read-only field in the settings panel with the times of the last check and update
			_("State of the recordings:"),
			wx.TextCtrl,
			value=describeState(),
			# Multi-line, because the Tab key skips single-line read-only fields
			style=wx.TE_MULTILINE | wx.TE_READONLY,
			size=self.FromDIP(wx.Size(400, 40)),
		)
		self.stateField.Bind(wx.EVT_SET_FOCUS, self.onStateFocus)

	def _addTraining(self) -> None:
		self.newWordsField = self._helper.addLabeledControl(
			# Translators: The label of a number in the settings panel
			_("The largest number of &new words in a training:"),
			nvdaControls.SelectOnFocusSpinCtrl,
			min=MIN_NEW_WORDS,
			max=MAX_NEW_WORDS,
			initial=getOption("newWords"),
		)
		self.dailyLimitField = self._helper.addLabeledControl(
			# Translators: The label of a number in the settings panel
			_("The largest number of &questions in today's training:"),
			nvdaControls.SelectOnFocusSpinCtrl,
			min=MIN_DAILY_LIMIT,
			max=MAX_DAILY_LIMIT,
			initial=getOption("dailyLimit"),
		)
		self.correctionCheckBox: wx.CheckBox = self._helper.addItem(
			# Translators: A check box in the settings panel
			wx.CheckBox(self._box, label=_("&Type the right answer after a mistake")),
		)
		self.correctionCheckBox.SetValue(getOption("correctMistakes"))

	def _addReminder(self) -> None:
		self.reminderIntervalChoice = self._addChoice(
			"reminderInterval",
			# Translators: The label of the list in the settings panel that tells how often to remind of the training
			_("Re&mind of the training:"),
			{
				# Translators: An item in the list that tells how often to remind of the training
				ReminderInterval.NEVER: _("Never"),
				# Translators: An item in the list that tells how often to remind of the training
				ReminderInterval.THREE_HOURS: _("Every 3 hours"),
				# Translators: An item in the list that tells how often to remind of the training
				ReminderInterval.SIX_HOURS: _("Every 6 hours"),
				# Translators: An item in the list that tells how often to remind of the training
				ReminderInterval.DAY: _("Once a day"),
				# Translators: An item in the list that tells how often to remind of the training
				ReminderInterval.TWO_DAYS: _("Every 2 days"),
				# Translators: An item in the list that tells how often to remind of the training
				ReminderInterval.THREE_DAYS: _("Every 3 days"),
				# Translators: An item in the list that tells how often to remind of the training
				ReminderInterval.WEEK: _("Once a week"),
			},
		)
		self.reminderKindChoice = self._addChoice(
			"reminderKind",
			# Translators: The label of the list in the settings panel that tells in what way to remind of the training
			_("&Kind of the reminder:"),
			{
				# Translators: An item in the list that tells in what way to remind of the training
				ReminderKind.VOICE: _("By voice, when NVDA is silent"),
				# Translators: An item in the list that tells in what way to remind of the training
				ReminderKind.WINDOW: _("With a window"),
			},
		)

	def onDownloadButton(self, event: wx.CommandEvent) -> None:
		"""Download the recordings in the background.

		:param event: the event of the button
		"""
		self._download(isAnswerExpected=True)

	def onStateFocus(self, event: wx.FocusEvent) -> None:
		"""Show the current state: the recordings may have been downloaded while the panel is open.

		:param event: the event of the field
		"""
		event.Skip()
		state = describeState()
		if state != self.stateField.GetValue():
			self.stateField.ChangeValue(state)

	@classmethod
	def _download(cls, isAnswerExpected: bool) -> None:
		if cls.onDownload is not None:
			cls.onDownload(isAnswerExpected)

	def onBrowseButton(self, event: wx.CommandEvent) -> None:
		"""Choose the folder with recordings.

		:param event: the event of the button
		"""
		with wx.DirDialog(
			self,
			# Translators: The title of the dialog in which the folder with recordings is chosen
			_("Folder with recordings of words"),
			defaultPath=self.folderField.GetValue(),
		) as dialog:
			if dialog.ShowModal() == wx.ID_OK:
				self.folderField.SetValue(dialog.GetPath())

	@override
	def onSave(self) -> None:
		"""Save the options."""
		options = getAddonConfig()
		for option, (choice, values) in self._choices.items():
			options[option] = values[choice.GetSelection()]
		loadInterfaceTranslations()
		folder: str = self.folderField.GetValue().strip()
		options["recordingsFolder"] = "" if Path(folder) == getDefaultRecordingsFolder() else folder
		options["newWords"] = self.newWordsField.GetValue()
		options["dailyLimit"] = self.dailyLimitField.GetValue()
		options["correctMistakes"] = self.correctionCheckBox.GetValue()
		options["checkUpdates"] = self.updatesCheckBox.GetValue()
		isChecked: bool = self.downloadCheckBox.GetValue()
		if isChecked != (getOption("downloadRecordings") == DownloadMode.YES.value):
			# Otherwise it stays the same: the user may have not been asked yet
			options["downloadRecordings"] = (DownloadMode.YES if isChecked else DownloadMode.NO).value
			if isChecked:
				self._download(isAnswerExpected=False)
