# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The window with the statistics of learning."""

from collections.abc import Callable

import wx

from ..learning.overview import Overview
from ..texts.words import getHardWords, getOverview, getSetStatistics
from ..translation import _
from .base import BaseDialog, getSetTitle


class StatisticsDialog(BaseDialog):
	"""How many words are learned, the recent answers and the hardest words."""

	def __init__(
		self,
		parent: wx.Window | None,
		overview: Overview,
		onPractise: Callable[[], None],
		onExport: Callable[[], None],
		onImport: Callable[[], None],
		onClosed: Callable[[], None],
	) -> None:
		"""Create the dialog.

		:param parent: the parent window
		:param overview: the statistics
		:param onPractise: called to practise the hardest words, instead of onClosed
		:param onExport: called to save the progress into a file; the dialog stays open
		:param onImport: called to add the progress from a file; the dialog stays open
		:param onClosed: called when the user closes the dialog
		"""
		# Translators: The title of the window with the statistics of learning
		super().__init__(parent, _("Statistics"), onClosed)
		self._addText(getOverview(overview))
		self.setsList = self._helper.addLabeledControl(
			# Translators: The label of the list of word sets in the statistics
			_("&Word sets:"),
			wx.ListBox,
			choices=[getSetStatistics(getSetTitle(wordSet), count) for wordSet, count in overview.sets],
		)
		self.setsList.SetSelection(0)
		if overview.hardest:
			self.hardWordsList = self._helper.addLabeledControl(
				# Translators: The label of the list of words with the largest number of mistakes
				_("&Hard words of the last 30 days:"),
				wx.ListBox,
				choices=getHardWords(overview.hardest),
			)
			self.hardWordsList.SetSelection(0)
		buttons = self._addButtonRow()
		if overview.hardest:
			self.practiseButton = self._addButton(
				buttons,
				# Translators: The button that starts the training with the hardest words
				_("&Practise the hard words"),
				lambda: self._replaceWith(onPractise),
			)
		self.exportButton = self._addButton(
			buttons,
			# Translators: The button that saves the progress into a file, to continue on another computer
			_("&Export the progress..."),
			onExport,
		)
		self.importButton = self._addButton(
			buttons,
			# Translators: The button that adds the progress from a file saved on another computer
			_("&Import progress..."),
			onImport,
		)
		self._addCloseButton(buttons).SetDefault()
		self._complete(self.setsList)
