# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The window of the training."""

from collections.abc import Callable
from typing import cast, override

import wx
from gui import guiHelper

from ..translation import _
from .base import TEXT_FIELD_SIZE, ActionDialog
from .trainer import Trainer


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
		super().__init__(parent, title, onClosed)
		self._onFinished = onFinished
		self._trainer = createTrainer(self)
		self.questionField = self._addReadOnlyField(
			# Translators: The label of the read-only field with the question
			_("&Question:"),
			TEXT_FIELD_SIZE,
		)
		# The label depends on the exercise and is set together with the question
		self.answerField = self._helper.addLabeledControl("", wx.TextCtrl)
		self._answerLabel = cast(wx.StaticText, self.answerField.GetPrevSibling())
		checkButtons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		self.proceedButton = self._addActionButton(checkButtons, self._getProceedLabel(False), self.proceed)
		self._helper.addItem(checkButtons)
		self.resultField = self._addReadOnlyField(
			# Translators: The label of the read-only field with the result of the checked answer
			_("&Result:"),
			TEXT_FIELD_SIZE,
		)
		trainer = self._trainer
		self._addActions(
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
			(
				# Translators: A button of the training window, F7 is its key
				(wx.WXK_F7, _("My answer is right too (F7)"), trainer.changeOwnAnswer),
				# Translators: A button of the training window, F8 is its key
				(wx.WXK_F8, _("Copy the word and my answer (F8)"), trainer.copyReport),
			),
		)
		buttons = self._addButtonRow()
		self._addCloseButton(buttons)
		self.proceedButton.SetDefault()
		self._complete(self.answerField)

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
		self.setAnswerLabel(answerLabel)
		self.questionField.ChangeValue(question)
		self.resultField.ChangeValue("")
		self.setAnswer("")

	def setAnswerLabel(self, answerLabel: str) -> bool:
		"""Change the label of the answer field.

		:param answerLabel: the label, it tells what to type
		:return: whether it was another one
		"""
		if answerLabel == self._answerLabel.GetLabel():
			return False
		self._answerLabel.SetLabel(answerLabel)
		self.Fit()
		return True

	def setAnswer(self, answer: str) -> None:
		"""Change the text of the answer field.

		:param answer: the text, empty to clear the field
		"""
		self.answerField.ChangeValue(answer)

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

	@override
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
