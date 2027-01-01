# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The order of the windows: what is opened, when and after which one."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta

import wx
from gui.message import DialogType, MessageDialog, ReturnCode
from logHandler import log

from ..configuration import (
	ADDON_SUMMARY,
	WORDS_FOLDER,
	getAddonConfig,
	getDataFolder,
	getOption,
	getTranslationLanguage,
	loadInterfaceTranslations,
)
from ..learning.daily import DailyPlan
from ..learning.exercises import EXERCISES, Exercise, Question
from ..learning.ownsets import Problem, loadOwnSets
from ..learning.overview import HARD_WORDS_DAYS, Overview, readHistory
from ..learning.repetition import Progress, countDueQuestions, selectExtraQuestions, selectQuestions
from ..learning.session import Session
from ..learning.wordsets import WordSet, loadWordSets
from ..sound.audio import GermanAudio
from ..sound.greeting import Greeting
from ..sound.recordings import RecordingVoice
from ..sound.speaker import Speaker
from ..storage import Storage
from ..texts.feedback import getLeftCount
from ..texts.words import getDailyLabel
from ..translation import _
from . import ownsets, transfer
from .base import getMainFrame, getSetTitle
from .start import StartDialog
from .statistics import StatisticsDialog
from .summary import SummaryDialog
from .trainer import Trainer
from .training import TrainingDialog
from .words import WordsDialog


class WindowManager:
	"""Opens the windows of the add-on, only one at a time, and keeps what they share."""

	def __init__(self) -> None:
		"""Nothing is loaded until the first window is opened."""
		super().__init__()
		self._window: wx.Dialog | None = None
		self._isTerminated = False
		# The dialog that chooses a file is above the window, which must not take the focus from it
		self._isFileDialogOpen = False
		self._audio: GermanAudio | None = None
		self._greeting = Greeting(getDataFolder())
		self._wordSets: Sequence[WordSet] = ()
		# The mistakes in the word sets of the user that were told last time
		self._toldProblems: list[Problem] = []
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
			if not self._isFileDialogOpen:
				self._window.Raise()
			return False
		# The profile of NVDA, and the language with it, may have changed
		loadInterfaceTranslations()
		wordSets, errors, problems = self._loadWordSets()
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
		# Only once, until the files change
		if problems and problems != self._toldProblems:
			ownsets.tellProblems(problems)
		self._toldProblems = problems
		return True

	def _loadWordSets(self) -> tuple[list[WordSet], list[str], list[Problem]]:
		"""Load the bundled word sets and after them those of the user.

		:return: the sets, the errors in the bundled ones and the skipped lines in the files of the user
		"""
		language = getTranslationLanguage()
		wordSets, errors = loadWordSets(WORDS_FOLDER, language)
		own, problems = loadOwnSets(self._storage.ownSetsFolder, language)
		return [*wordSets, *own] if wordSets else [], errors, problems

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
		"""Open the start dialog or bring the window that is already open to the front.
		The greeting is played before the first opening, the same command skips it.
		"""
		if not self._prepare():
			return
		if not self._greeting.isPlaying and self._greeting.play(self.open):
			return
		self._showStart()

	def _showStart(self) -> None:
		"""Show the start dialog with the current numbers of words."""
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
				lambda: ownsets.openFolder(self._storage.ownSetsFolder, self._window),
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
		wordSets, _errors, _problems = self._loadWordSets()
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
		self._greeting.stop()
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
		self._greeting.stop()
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
		"""Whether a window is open or will be opened after the greeting."""
		return bool(self._window) or self._greeting.isPlaying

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
		self._greeting.stop()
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
		options["wordSet"], options["exercise"] = wordSet.id, exercise.id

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

		def importProgress() -> None:
			if self._transfer(transfer.importProgress):
				self._showStatistics(wordSet, exercise)

		self._showBeforeStart(
			StatisticsDialog(
				getMainFrame(),
				overview,
				practise,
				lambda: self._transfer(transfer.exportProgress),
				importProgress,
				self._reopen,
			),
		)

	def _transfer[T](self, action: Callable[[Storage, wx.Window, Callable[[], bool]], T]) -> T | None:
		"""Export or import the progress, the current window is the parent of the dialogs."""
		if not self._window or self._isFileDialogOpen:
			return None
		self._isFileDialogOpen = True
		try:
			return action(self._storage, self._window, lambda: self._isTerminated)
		finally:
			self._isFileDialogOpen = False

	def _showBeforeStart(self, window: wx.Dialog) -> None:
		"""Replace the start dialog with a window after which it opens again with the same choice."""
		startDialog = self._window
		self.show(window)
		if startDialog:
			startDialog.Destroy()

	def _reopen(self) -> None:
		"""Open the start dialog again when another window is closed."""
		self._window = None
		if not self._isTerminated and self._prepare():
			self._showStart()

	def _createSpeaker(self) -> Speaker:
		if self._audio is None:
			self._audio = GermanAudio()
		return Speaker(self._audio, self._lastVoices, self._wordSets[0].language)

	def _suggestAnotherChoice(self, wordSet: WordSet, exercise: Exercise) -> str:
		"""Explain why a word set does not suit an exercise and what to choose instead."""
		text = exercise.unsuitableTemplate.format(exercise=exercise.name, wordSet=getSetTitle(wordSet))
		bestSet = max(self._wordSets, key=lambda item: len(exercise.getWords(item.words)))
		if exercise.getWords(bestSet.words):
			# Translators: Advice after a message that the word set does not suit the exercise
			advice = _("For this exercise choose another word set, for example “{wordSet}”.")
			text += " " + advice.format(wordSet=getSetTitle(bestSet))
		# The most special exercise, i.e. with the fewest words, e.g. about verbs for a set of verbs,
		# but not one for which only a few words of this set are suitable
		special = min(
			(item for item in EXERCISES if item.getWords(wordSet.words)),
			key=lambda item: (
				item.isSideline,
				len(item.getWords(wordSet.words)) * 2 < len(wordSet.words),
				sum(len(item.getWords(other.words)) for other in self._wordSets),
			),
		)
		# Translators: Advice after a message that the word set does not suit the exercise
		advice = _("For this word set choose another exercise, for example “{exercise}”.")
		return f"{text} {advice.format(exercise=special.name)}"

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
		session = Session(
			questions,
			progress,
			own=self._storage.loadOwnAnswers(),
			withCorrection=getOption("correctMistakes"),
		)
		speaker = self._createSpeaker()
		window = TrainingDialog(
			getMainFrame(),
			# Translators: The title of the window of today's training
			title or (exercise.name if exercise else _("Today's training")),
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
