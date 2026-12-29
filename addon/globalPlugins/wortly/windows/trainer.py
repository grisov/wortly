# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Speaks the questions, checks the answers and plays the words; the training window only passes the actions."""

from collections.abc import Callable
from functools import partial
from typing import Protocol

import api
import core

from ..configuration import ADDON_VERSION
from ..learning.exercises import Exercise
from ..learning.letters import Message, spell
from ..learning.ownanswers import OwnChange
from ..learning.pronunciation import Pronunciation
from ..learning.repetition import Progress
from ..learning.session import Outcome, Session
from ..sound.speaker import Speaker
from ..storage import Storage
from ..texts.feedback import (
	getFeedback,
	getHint,
	getIntroduction,
	getOwnChange,
	getReport,
	getRightAnswer,
	getSessionProgress,
)
from ..translation import _

# The time for NVDA to announce the new window or the new focus before the trainer speaks, in milliseconds
FOCUS_DELAY = 500


class TrainingView(Protocol):
	"""The training window as the trainer sees it."""

	def showQuestion(self, question: str, answerLabel: str) -> None:
		"""Show a new question with the label of the answer field and clear the answer and the result."""
		...

	def setChecked(self, isChecked: bool) -> None:
		"""Show whether the next action is checking the answer or going to the next question."""
		...

	def showResult(self, result: str) -> None:
		"""Show the result of the checked answer."""
		...

	def setAnswerLabel(self, answerLabel: str) -> bool:
		"""Change the label of the answer field, return whether it was another one."""
		...

	def setAnswer(self, answer: str) -> None:
		"""Change the text of the answer field."""
		...

	def getAnswer(self) -> str:
		"""Get the typed answer."""
		...

	def finish(self) -> None:
		"""Close the window: there are no more words."""
		...


class Trainer:
	"""Conducts a training session."""

	def __init__(
		self,
		session: Session,
		view: TrainingView,
		speaker: Speaker,
		storage: Storage,
		progress: Progress,
		toldExercise: Exercise | None,
	) -> None:
		"""Prepare the session, nothing is spoken until start().

		:param session: the training session
		:param view: the training window
		:param speaker: speaks the messages and plays German words
		:param storage: saves the progress
		:param progress: the progress updated by the session
		:param toldExercise: the exercise named by the title of the window, None if it changes during the session
		"""
		super().__init__()
		self._session = session
		self._view = view
		self._speaker = speaker
		self._storage = storage
		self._progress = progress
		self._isClosed = False
		# Whether the user may act: not while the trainer waits to speak after a change of the focus
		self.isReady = False
		self._isSaveFailureTold = False
		# The explanation of the last mistake until it is spoken to the end. Every key stops the speech of NVDA,
		# so Enter pressed twice would leave the user without it: then it is spoken again
		self._unheard: Message | None = None
		# Whether the progress and the own answers are saved, otherwise they are written again at the end
		self._isSaved = True
		# Whether the own answers of the user are changed and not saved yet
		self._isOwnChanged = False
		# The exercise is named when it changes and when the question is repeated
		self._isExerciseChanging = toldExercise is None
		self._toldExercise = toldExercise
		self._changeVoice()

	def start(self) -> None:
		"""Show the first question at once and ask it after NVDA has announced the window."""
		self._showQuestion()
		self._callAfterFocus(lambda: self._ask(getIntroduction(self._session.remaining)))

	def _callAfterFocus(self, action: Callable[[], None]) -> None:
		"""Speak after NVDA has announced the new focus. Until then the actions of the user are ignored,
		e.g. a key pressed twice does not check the answer to a question that is not asked yet.

		:param action: the action that speaks
		"""
		self.isReady = False

		def run() -> None:
			if not self._isClosed:
				self.isReady = True
				action()

		core.callLater(FOCUS_DELAY, run)

	def close(self) -> None:
		"""Stop the audio and keep a copy of the progress, the window is closed."""
		self._isClosed = True
		self._speaker.close()
		if not self._isSaved:
			# The files may have been locked only for a moment, e.g. by an antivirus program
			self._save()
		self._storage.backUp()

	def proceed(self, isFocusMoving: bool = False) -> None:
		"""Check the answer, or go to the next question if it is already checked and corrected.

		:param isFocusMoving: whether the focus has just moved to the answer field, so NVDA is going to announce it.
			Its announcement would be spoken over the German audio, so the trainer speaks later.
		"""
		# The audio waiting for the end of the old message would be played over the new one
		self._speaker.interrupt()
		if self._session.outcome is None or self._session.isCorrecting:
			if isFocusMoving:
				self._callAfterFocus(self._check)
			else:
				self._check()
		elif not self._session.next():
			self._view.finish()
		else:
			self._changeVoice()
			# At once, so the text typed while NVDA is announcing the focus is not erased
			self._showQuestion()
			if isFocusMoving:
				self._callAfterFocus(self._askNext)
			else:
				if self._session.exercise is not self._toldExercise:
					self._speaker.refreshBraille()
				self._askNext()

	def _changeVoice(self) -> None:
		self._speaker.changeVoice(self._session.question.setId, self._session.word.id)

	def _showQuestion(self) -> None:
		self._view.showQuestion(self._session.text.braille, self._session.exercise.answerLabel)

	def _askNext(self) -> None:
		self._view.setChecked(False)
		self._speaker.interrupt()
		self._ask()

	def repeatQuestion(self) -> None:
		"""Ask the current question again, with the exercise if the title of the window does not tell it."""
		self._speaker.interrupt()
		if self._isExerciseChanging:
			self._toldExercise = None
		self._ask()

	def pronounce(self) -> None:
		"""Play the German word, unless it gives away the answer. When asked again, it is played slowly."""
		isChecked = self._session.outcome is not None
		sound = self._getAnswerSound() if isChecked else self._session.sound
		if sound:
			self._speaker.pronounce(self._session.question.setId, self._session.word.id, sound)
		else:
			self._speaker.interrupt()
			# Translators: Spoken when the user asks to pronounce the German word too early
			self._speaker.say(_("The pronunciation is available after the answer is checked."))

	def hint(self) -> None:
		"""Reveal the next letter of the answer, or tell the right answer again while it is to be typed."""
		self._speaker.interrupt()
		if self._session.outcome is None:
			self._speaker.say(getHint(self._session.exercise, *self._session.hint()))
		elif self._session.isCorrecting:
			self._tellRightAnswer()
		else:
			# Translators: Spoken when the user asks for a hint after the answer is checked
			self._speaker.say(_("The answer is already checked."))

	def spellAnswer(self) -> None:
		"""Spell the right answer after it is checked."""
		self._speaker.interrupt()
		if self._session.outcome is None:
			# Translators: Spoken when the user asks to spell the right answer too early
			self._speaker.say(_("The right answer can be spelled after your answer is checked."))
			return
		question = self._session.question
		self._speaker.say(
			spell(question.fullAnswer if question.exercise.isAnswerInGerman else question.answer),
		)

	def reportProgress(self) -> None:
		"""Tell how the session goes."""
		self._speaker.interrupt()
		self._speaker.say(getSessionProgress(self._session))

	def _save(self) -> None:
		"""Save the progress, and the own answers of the user if they are changed."""
		isProgressSaved = self._storage.save(self._progress)
		if self._isOwnChanged:
			self._isOwnChanged = not self._storage.saveOwnAnswers(self._session.own)
		self._isSaved = isProgressSaved and not self._isOwnChanged

	def _check(self) -> None:
		self._speaker.interrupt()
		session = self._session
		if session.isCorrecting:
			self._correct()
			return
		outcome = session.check(self._view.getAnswer())
		self._save()
		self._storage.addToHistory(outcome)
		self._tellResult(outcome)

	def _correct(self) -> None:
		"""Check the right answer typed after a mistake. It is not remembered, so it is not in the history."""
		outcome = self._session.correct(self._view.getAnswer())
		if outcome.isEmpty:
			# The explanation of the mistake stays in the window
			self._view.setAnswer("")
			if self._unheard:
				self._sayResult(self._unheard)
			else:
				self._tellRightAnswer()
			return
		if not outcome.typedRight:
			self._save()
		self._tellResult(outcome)

	def _tellRightAnswer(self) -> None:
		"""Tell or play the right answer again while it is to be typed."""
		self._unheard = None
		question = self._session.question
		isAnswerPlayed = question.exercise.isAnswerInGerman
		self._say(
			getRightAnswer(question, isAnswerPlayed, isCorrecting=True),
			self._getAnswerSound() if isAnswerPlayed else None,
		)

	def changeOwnAnswer(self) -> None:
		"""Save the answer as a right translation, or take this back."""
		self._speaker.interrupt()
		session = self._session
		change = session.changeOwnAnswer()
		outcome = session.outcome
		text = getOwnChange(change, outcome.answer if outcome else "")
		if outcome is None or change not in (OwnChange.ADDED, OwnChange.REMOVED):
			self._speaker.say(text)
			return
		self._isOwnChanged = True
		self._save()
		self._storage.addToHistory(outcome, isCorrected=True)
		if self._view.getAnswer() != outcome.answer:
			# Instead of the right answer typed after the mistake: the first one is judged again
			self._view.setAnswer(outcome.answer)
		self._tellResult(outcome, text)

	def copyReport(self) -> None:
		"""Copy the word and the answer, so the user can tell the author about a mistake."""
		self._speaker.interrupt()
		outcome = self._session.outcome
		if outcome is None:
			# Translators: Spoken when the user wants to copy the word and the answer too early
			text = _("The word can be copied after the answer is checked.")
		elif api.copyToClip(getReport(self._session, outcome, ADDON_VERSION)):
			# Translators: Spoken when the word and the answer are copied to the clipboard
			text = _("The word and your answer are copied. Paste them into a letter and tell what is wrong.")
		else:
			# Translators: An error message
			text = _("The word could not be copied.")
		self._speaker.say(text)

	def _tellResult(self, outcome: Outcome, introduction: str = "") -> None:
		"""Show and speak the result of the answer.

		:param outcome: the result
		:param introduction: the text before the result
		"""
		session = self._session
		isAnswerPlayed, isCorrecting = session.exercise.isAnswerInGerman, session.isCorrecting
		# Told at the end of the correction
		isPostponed = session.isPostponed and not isCorrecting
		feedback = Message(
			*(
				f"{introduction} {text}".strip()
				for text in getFeedback(
					outcome,
					isAnswerPlayed,
					isCorrecting,
					isPostponed,
					session.isRecallHinted,
				)
			),
		)
		if not self._isSaved and not self._isSaveFailureTold:
			self._isSaveFailureTold = True
			# Translators: A warning spoken once before the result of an answer
			warning = _("Attention: the progress can't be saved.")
			feedback = Message(f"{warning} {feedback.speech}", f"{warning} {feedback.braille}")
		self._view.showResult(feedback.braille)
		self._view.setChecked(not isCorrecting)
		if isCorrecting:
			self._view.setAnswer("")
		exercise = session.exercise
		if self._view.setAnswerLabel(exercise.correctionLabel if isCorrecting else exercise.answerLabel):
			self._speaker.refreshBraille()
		self._unheard = feedback if isCorrecting else None
		self._sayResult(feedback)

	def _sayResult(self, feedback: Message) -> None:
		"""Speak the result of the answer and then play the German one."""
		sound = self._getAnswerSound() if self._session.exercise.isAnswerInGerman else None

		def onSpoken() -> None:
			self._unheard = None
			if sound:
				self._speaker.play(self._session.question.setId, self._session.word.id, sound)

		self._speaker.say(feedback, onSpoken)

	def _ask(self, introduction: str = "") -> None:
		"""Ask the current question.

		:param introduction: the text spoken before the question
		"""
		exercise = self._session.exercise
		if exercise is not self._toldExercise:
			self._toldExercise = exercise
			introduction = f"{introduction} {exercise.shortName}."
		message = Message(*(f"{introduction} {text}".strip() for text in self._session.text))
		self._say(message, self._session.sound)

	def _say(self, message: Message, sound: Pronunciation | None) -> None:
		"""Speak a message and then play a German text about the current word."""
		setId, wordId = self._session.question.setId, self._session.word.id
		self._speaker.say(message, partial(self._speaker.play, setId, wordId, sound) if sound else None)

	def _getAnswerSound(self) -> Pronunciation:
		return self._session.exercise.getAnswerSound(self._session.question)
