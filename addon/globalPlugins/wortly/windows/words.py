# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The window with the words of a set."""

from collections.abc import Callable
from datetime import date
from typing import override

import wx

from ..learning.conjugation import joinPrincipalParts
from ..learning.letters import spell
from ..learning.pronunciation import Pronunciation, RecordingKind
from ..learning.repetition import Progress
from ..learning.wordsets import Word, WordSet
from ..sound.speaker import Speaker
from ..texts.words import describeProgress, describeWord, getWordTitle
from ..translation import _
from .base import DETAILS_FIELD_SIZE, ActionDialog, getSetTitle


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
		super().__init__(parent, title.format(wordSet=getSetTitle(wordSet)), onClosed)
		self._wordSet = wordSet
		self._progress = progress
		self._speaker = speaker
		self.wordsList = self._helper.addLabeledControl(
			# Translators: The label of the list of words
			_("&Words:"),
			wx.ListBox,
			choices=[getWordTitle(word) for word in wordSet.words],
		)
		self.wordsList.SetSelection(0)
		self.wordsList.Bind(wx.EVT_LISTBOX, self.onWordChoice)
		self.detailsField = self._addReadOnlyField(
			# Translators: The label of the read-only field with everything about the selected word
			_("&About the word:"),
			DETAILS_FIELD_SIZE,
		)
		pronounceButton, *_others = self._addActions(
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
		buttons = self._addButtonRow()
		self._addCloseButton(buttons)
		pronounceButton.SetDefault()
		self._showDetails()
		self._complete(self.wordsList)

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
		self._play(Pronunciation(self._word.full, kind), isVoiceChanging=True)

	def pronounceForms(self) -> None:
		"""Play the plural of a noun or the three forms of a verb."""
		word = self._word
		if word.forms:
			self._play(Pronunciation(joinPrincipalParts(word), RecordingKind.FORMS))
		elif word.plural and not word.pluralOnly:
			self._play(Pronunciation(word.fullPlural, RecordingKind.PLURAL))
		else:
			self._speaker.interrupt()
			# Translators: Spoken when the user asks for the plural or the verb forms of a word without them
			self._speaker.say(_("There are no plural or verb forms for this word."))

	def pronounceExample(self) -> None:
		"""Play the German example."""
		if self._word.example:
			self._play(Pronunciation(self._word.example["de"], RecordingKind.SENTENCE))
		else:
			self._speaker.interrupt()
			# Translators: Spoken when the user asks for the example sentence of a word without it
			self._speaker.say(_("There is no example for this word."))

	def _play(self, sound: Pronunciation, isVoiceChanging: bool = False) -> None:
		self._speaker.pronounce(self._wordSet.id, self._word.id, sound, isVoiceChanging)

	def spell(self) -> None:
		"""Spell the word with its article."""
		self._speaker.interrupt()
		self._speaker.say(spell(self._word.full))

	@override
	def onClose(self, event: wx.CloseEvent) -> None:
		"""Stop the audio and destroy the window.

		:param event: the closing event
		"""
		self._isClosed = True
		self._speaker.close()
		super().onClose(event)
