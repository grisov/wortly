# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The common parts of the windows."""

from collections.abc import Callable, Sequence
from typing import Any, cast

import gui
import languageHandler
import queueHandler
import wx
from gui import guiHelper

from ..configuration import getChosenLanguage
from ..learning.wordsets import WordSet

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
	"""Get the title of a word set in the language of the add-on, or in that of the translations if there is no title in it.

	:param wordSet: the word set
	:return: the title, e.g. "Beim Arzt"
	"""
	language = getChosenLanguage() or languageHandler.getLanguage().split("_")[0]
	return wordSet.title.get(language, wordSet.title[wordSet.language])


class BaseDialog(wx.Dialog):
	"""A window of the add-on. A subclass adds the controls in their order and then calls _complete()."""

	def __init__(self, parent: wx.Window | None, title: str, onClosed: Callable[[], None]) -> None:
		"""Create an empty window.

		:param parent: the parent window
		:param title: the title of the window
		:param onClosed: called when the user closes the window
		"""
		super().__init__(parent, title=title, style=DIALOG_STYLE)
		self._onClosed = onClosed
		self._helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.Bind(wx.EVT_CLOSE, self.onClose)

	def _addText(self, text: str) -> wx.StaticText:
		"""Add a text, NVDA reads it when the window is opened."""
		return self._helper.addItem(wx.StaticText(self, label=text))

	def _addReadOnlyField(self, label: str, size: tuple[int, int], text: str = "") -> wx.TextCtrl:
		"""Add a field in which a text can only be read. It is multi-line,
		because NVDA reads single-line read-only fields as a part of the text of the dialog.

		:param label: the label
		:param size: the size in pixels
		:param text: the text
		:return: the field
		"""
		return self._helper.addLabeledControl(
			label,
			wx.TextCtrl,
			value=text,
			style=wx.TE_MULTILINE | wx.TE_READONLY,
			size=self.FromDIP(wx.Size(*size)),
		)

	def _addButtonRow(self) -> guiHelper.ButtonHelper:
		"""Add the last row of buttons, they are to be added to it."""
		return self._helper.addDialogDismissButtons(guiHelper.ButtonHelper(wx.HORIZONTAL))

	def _addButton(
		self,
		row: guiHelper.ButtonHelper,
		label: str,
		action: Callable[[], object],
		buttonId: int = wx.ID_ANY,
	) -> wx.Button:
		"""Add a button.

		:param row: the row of buttons
		:param label: the label, empty for the standard one
		:param action: called when the button is pressed
		:param buttonId: the identifier of the button
		:return: the button
		"""
		button: wx.Button = row.addButton(self, id=buttonId, label=label)
		button.Bind(wx.EVT_BUTTON, lambda event: action())
		return button

	def _addCloseButton(
		self,
		row: guiHelper.ButtonHelper,
		label: str = "",
		buttonId: int = wx.ID_CLOSE,
	) -> wx.Button:
		"""Add the button that closes the window, Escape does the same.

		:param row: the row of buttons
		:param label: the label, the standard one by default
		:param buttonId: the identifier of the button
		:return: the button
		"""
		button = self._addButton(row, label, self.Close, buttonId)
		self.SetEscapeId(buttonId)
		return button

	def _complete(self, focused: wx.Window) -> None:
		"""Lay out the window when all controls are added.

		:param focused: the control that gets the focus
		"""
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(self._helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(sizer)
		self.CentreOnScreen()
		focused.SetFocus()

	def _replaceWith(self, openNext: Callable[[], None]) -> None:
		"""Destroy the window after the next one is shown."""
		openNext()
		self.Destroy()

	def _answer(self, action: Callable[[], None]) -> None:
		"""Destroy the window before an action: the window must not become the owner of the next one,
		or Windows would destroy both."""
		self.Destroy()
		action()

	def onClose(self, event: wx.CloseEvent) -> None:
		"""Destroy the window.

		:param event: the closing event
		"""
		self._replaceWith(self._onClosed)


class ActionDialog(BaseDialog):
	"""A window whose actions have both function keys and buttons."""

	def __init__(self, parent: wx.Window | None, title: str, onClosed: Callable[[], None]) -> None:
		"""Create an empty window.

		:param parent: the parent window
		:param title: the title of the window
		:param onClosed: called when the user closes the window
		"""
		super().__init__(parent, title, onClosed)
		self._isClosed = False
		self._keyActions: dict[int, Callable[[], None]] = {}
		self.Bind(wx.EVT_CHAR_HOOK, self.onCharHook)

	def _addActions(
		self,
		actions: Sequence[tuple[int, str, Callable[[], None]]],
	) -> list[wx.Button]:
		"""Add a row of buttons.

		:param actions: the key code, the label with the name of the key and the action of each button
		:return: the buttons
		"""
		row = guiHelper.ButtonHelper(wx.HORIZONTAL)
		buttons: list[wx.Button] = []
		for key, label, action in actions:
			self._keyActions[key] = action
			buttons.append(self._addActionButton(row, label, action))
		self._helper.addItem(row)
		return buttons

	def _addActionButton(
		self,
		row: guiHelper.ButtonHelper,
		label: str,
		action: Callable[[], None],
	) -> wx.Button:
		return self._addButton(row, label, lambda: self._queueAction(action))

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
