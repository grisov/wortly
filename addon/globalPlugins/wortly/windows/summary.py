# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The window with the result of the training."""

from collections.abc import Callable

import wx

from ..learning.session import Session
from ..texts.feedback import getSummary
from ..texts.words import getHardWords
from ..translation import _
from .base import BaseDialog


class SummaryDialog(BaseDialog):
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
		super().__init__(parent, _("Result of the training"), onClosed)
		self._addText(f"{getSummary(session)} {remark}".strip())
		hardWords = getHardWords(session.hardQuestions)
		if hardWords:
			self.hardWordsList = self._helper.addLabeledControl(
				# Translators: The label of the list of words with mistakes
				_("&Hard words:"),
				wx.ListBox,
				choices=hardWords,
			)
			self.hardWordsList.SetSelection(0)
		buttons = self._addButtonRow()
		defaultButton: wx.Button | None = None
		if onContinue:
			self.continueButton = self._addButton(
				buttons,
				# Translators: The button that begins the next part of today's training
				_("Con&tinue the training"),
				lambda: self._replaceWith(onContinue),
			)
			defaultButton = self.continueButton
		if hardWords:
			self.practiseButton = self._addButton(
				buttons,
				# Translators: The button that starts the training with the words in which the user made mistakes
				_("&Practise the mistakes again"),
				lambda: self._replaceWith(onPractise),
			)
			defaultButton = defaultButton or self.practiseButton
		self.closeButton = self._addCloseButton(buttons)
		defaultButton = defaultButton or self.closeButton
		defaultButton.SetDefault()
		self._complete(defaultButton)
