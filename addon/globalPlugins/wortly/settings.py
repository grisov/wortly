# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The settings panel of the add-on."""

from collections.abc import Callable
from pathlib import Path
from typing import ClassVar, cast, override

import addonHandler
import wx
from gui import guiHelper, nvdaControls
from gui.settingsDialogs import SettingsPanel
from logHandler import log

from .configuration import (
	ADDON_SUMMARY,
	ALTERNATE_VOICES,
	MAX_DAILY_LIMIT,
	MAX_NEW_WORDS,
	MIN_DAILY_LIMIT,
	MIN_NEW_WORDS,
	DownloadMode,
	ReminderInterval,
	ReminderKind,
	getAddonConfig,
	getDefaultRecordingsFolder,
	getOption,
	getRecordingsFolder,
)
from .downloader import describeState
from .recordings import RecordingVoice
from .voice import getGermanVoices

try:
	addonHandler.initTranslation()
except addonHandler.AddonError:
	log.warning("Unable to init translations. This may be because the addon is running from NVDA scratchpad.")
_: Callable[[str], str]


class WortlySettingsPanel(SettingsPanel):
	"""The options of the add-on in the NVDA settings dialog."""

	title: str = ADDON_SUMMARY
	# Downloads the recordings, the argument is whether to tell that there is nothing to download. Set while the add-on works: NVDA creates the panel itself
	onDownload: ClassVar[Callable[[bool], None] | None] = None

	@override
	def makeSettings(self, sizer: wx.BoxSizer) -> None:
		"""Create the controls.

		:param sizer: the sizer of the panel
		"""
		# BoxSizerHelper works with any window, NVDA annotates its parent as a dialog
		helper = guiHelper.BoxSizerHelper(cast(wx.Dialog, self), sizer=sizer)
		recordingVoices = {
			# Translators: An item in the list of voices of the recordings: the female and the male voice take turns
			ALTERNATE_VOICES: _("Alternate"),
			# Translators: An item in the list of voices of the recordings
			RecordingVoice.FEMALE.value: _("Female"),
			# Translators: An item in the list of voices of the recordings
			RecordingVoice.MALE.value: _("Male"),
		}
		self._recordingVoiceIds = list(recordingVoices)
		self.recordingVoiceChoice = helper.addLabeledControl(
			# Translators: The label of the list of voices of the recordings in the settings panel
			_("V&oice of the recordings:"),
			wx.Choice,
			choices=list(recordingVoices.values()),
		)
		self.recordingVoiceChoice.SetSelection(
			self._recordingVoiceIds.index(getOption("recordingVoice")),
		)
		# Translators: The first item in the list of German voices: the add-on chooses the voice itself
		voices = [("", _("Automatic"))]
		voices += getGermanVoices()
		savedVoice: str = getOption("voice")
		if savedVoice not in [voiceId for voiceId, _name in voices]:
			# Translators: The chosen German voice that is not installed now
			voices.append((savedVoice, _("The chosen voice is not installed")))
		self._voiceIds = [voiceId for voiceId, _name in voices]
		self.voiceChoice = helper.addLabeledControl(
			# Translators: The label of the list of German voices in the settings panel
			_("German &voice for the words without recordings:"),
			wx.Choice,
			choices=[name for _voiceId, name in voices],
		)
		self.voiceChoice.SetSelection(self._voiceIds.index(savedVoice))
		self.folderField = helper.addLabeledControl(
			# Translators: The label of the field with the path to the folder with recordings in the settings panel
			_("Folder with &recordings of words:"),
			wx.TextCtrl,
			value=str(getRecordingsFolder()),
			size=self.FromDIP(wx.Size(400, -1)),
		)
		# Translators: The button in the settings panel that opens the choice of the folder with recordings
		browseButton = helper.addItem(wx.Button(self, label=_("&Browse...")))
		browseButton.Bind(wx.EVT_BUTTON, self.onBrowseButton)
		self.downloadCheckBox: wx.CheckBox = helper.addItem(
			# Translators: A check box in the settings panel
			wx.CheckBox(self, label=_("&Download the recordings of words automatically")),
		)
		self.downloadCheckBox.SetValue(getOption("downloadRecordings") == DownloadMode.YES.value)
		# Translators: The button in the settings panel that downloads the absent and changed recordings at once
		self.downloadButton: wx.Button = helper.addItem(
			wx.Button(self, label=_("Download the recordings no&w")),
		)
		self.downloadButton.Bind(wx.EVT_BUTTON, self.onDownloadButton)
		self.stateField = helper.addLabeledControl(
			# Translators: The label of the read-only field in the settings panel with the times of the last check and update
			_("State of the recordings:"),
			wx.TextCtrl,
			value=describeState(),
			# Multi-line, because the Tab key skips single-line read-only fields
			style=wx.TE_MULTILINE | wx.TE_READONLY,
			size=self.FromDIP(wx.Size(400, 40)),
		)
		self.stateField.Bind(wx.EVT_SET_FOCUS, self.onStateFocus)
		self.newWordsField = helper.addLabeledControl(
			# Translators: The label of a number in the settings panel
			_("The largest number of &new words in a training:"),
			nvdaControls.SelectOnFocusSpinCtrl,
			min=MIN_NEW_WORDS,
			max=MAX_NEW_WORDS,
			initial=getOption("newWords"),
		)
		self.dailyLimitField = helper.addLabeledControl(
			# Translators: The label of a number in the settings panel
			_("The largest number of &questions in today's training:"),
			nvdaControls.SelectOnFocusSpinCtrl,
			min=MIN_DAILY_LIMIT,
			max=MAX_DAILY_LIMIT,
			initial=getOption("dailyLimit"),
		)
		intervals = {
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
		}
		self._intervalIds = [interval.value for interval in intervals]
		self.reminderIntervalChoice = helper.addLabeledControl(
			# Translators: The label of the list in the settings panel that tells how often to remind of the training
			_("Re&mind of the training:"),
			wx.Choice,
			choices=list(intervals.values()),
		)
		self.reminderIntervalChoice.SetSelection(self._intervalIds.index(getOption("reminderInterval")))
		kinds = {
			# Translators: An item in the list that tells in what way to remind of the training
			ReminderKind.VOICE: _("By voice, when NVDA is silent"),
			# Translators: An item in the list that tells in what way to remind of the training
			ReminderKind.WINDOW: _("With a window"),
		}
		self._kindIds = [kind.value for kind in kinds]
		self.reminderKindChoice = helper.addLabeledControl(
			# Translators: The label of the list in the settings panel that tells in what way to remind of the training
			_("&Kind of the reminder:"),
			wx.Choice,
			choices=list(kinds.values()),
		)
		self.reminderKindChoice.SetSelection(self._kindIds.index(getOption("reminderKind")))
		self.updatesCheckBox: wx.CheckBox = helper.addItem(
			# Translators: A check box in the settings panel
			wx.CheckBox(self, label=_("Check for &updates once a day")),
		)
		self.updatesCheckBox.SetValue(getOption("checkUpdates"))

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
		folder: str = self.folderField.GetValue().strip()
		options = getAddonConfig()
		options["recordingVoice"] = self._recordingVoiceIds[self.recordingVoiceChoice.GetSelection()]
		options["voice"] = self._voiceIds[self.voiceChoice.GetSelection()]
		options["recordingsFolder"] = "" if Path(folder) == getDefaultRecordingsFolder() else folder
		isChecked: bool = self.downloadCheckBox.GetValue()
		isChanged = isChecked != (getOption("downloadRecordings") == DownloadMode.YES.value)
		if isChanged:
			# Otherwise it stays the same: the user may have not been asked yet
			options["downloadRecordings"] = (DownloadMode.YES if isChecked else DownloadMode.NO).value
		options["newWords"] = self.newWordsField.GetValue()
		options["dailyLimit"] = self.dailyLimitField.GetValue()
		options["reminderInterval"] = self._intervalIds[self.reminderIntervalChoice.GetSelection()]
		options["reminderKind"] = self._kindIds[self.reminderKindChoice.GetSelection()]
		options["checkUpdates"] = self.updatesCheckBox.GetValue()
		if isChanged and isChecked:
			self._download(isAnswerExpected=False)
