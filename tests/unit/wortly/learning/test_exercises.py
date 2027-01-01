# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The exercises: their words and skills, and how a new one is added."""

import unittest
from dataclasses import replace
from datetime import timedelta

from unit.wortly.windows.test_manager import WindowTestCase
from unit.wortly.windows.test_trainer import TrainerTestCase
from wortlySupport import REAL_WX, WORDS_DIR, module, options, runDelayed
from wortlySupport.case import ARZT, GEHEN, HELFEN, TODAY, WORDS, makeWord

if REAL_WX:
	import wx

exercises, Message = module("exercises"), module("letters").Message
answers, words = module("answers"), module("texts.words")
Storage = module("storage").Storage
KOMMEN = makeWord("kommen", "kommen", "приходити", example={"de": "Der Arzt kommt gleich.", "translation": "Лікар зараз прийде."})


class TestExercises(unittest.TestCase):
	def test_only_nouns_for_articles(self):
		self.assertNotIn(HELFEN, exercises.ARTICLE_BY_EAR.getWords(WORDS))
		self.assertIn(HELFEN, exercises.UK_TO_DE.getWords(WORDS))

	def test_nouns_used_only_in_the_plural_have_no_article_to_learn(self):
		eltern = makeWord("eltern", "Eltern", "батьки", article=("die",), plural="Eltern", pluralOnly=True)
		for exercise in (exercises.DE_TO_UK, exercises.MISSING_LETTERS, exercises.UK_TO_DE, exercises.WORD_BY_EAR):
			self.assertEqual(exercise.getWords([eltern]), [eltern])
		for exercise in (
			exercises.ARTICLE_BY_EAR, exercises.ARTICLE_TRANSLATION, exercises.PLURAL, exercises.VERB_FORMS,
			exercises.CONJUGATION_PRESENT, exercises.CONJUGATION_FUTURE, exercises.CONJUGATION_PERFECT, exercises.CONJUGATION_PRETERITE,
		):
			self.assertEqual(exercise.getWords([eltern]), [])

	def test_only_nouns_with_a_plural(self):
		milch = makeWord("milch", "Milch", "молоко", article=("die",))
		arzt = makeWord("arzt", "Arzt", "лікар", article=("der",), plural="Ärzte")
		self.assertEqual(exercises.PLURAL.getWords([milch, arzt, HELFEN]), [arzt])

	def test_every_exercise_has_its_skill(self):
		"""The exercises that share their skills, e.g. those with articles, say so."""
		wordSets = module("wordsets").loadWordSets(WORDS_DIR)[0]
		known = set()
		for exercise in exercises.EXERCISES:
			with self.subTest(exercise=exercise.id):
				asked = {skill for item in wordSets for question in exercise.ask(item.id, item.words) for skill in question.skills}
				self.assertEqual(asked, set(exercise.skills))
				self.assertEqual(asked & known, asked if exercise.isProgressShared else set())
				known |= asked
		self.assertTrue(exercises.ARTICLE_TRANSLATION.isProgressShared)
		self.assertEqual(exercises.ARTICLE_TRANSLATION.skills, exercises.ARTICLE_BY_EAR.skills)

	def test_saved_names_are_never_changed(self):
		"""They are in the files of the users: the history, the options and the progress."""
		tenses = ("present", "future", "perfect", "preterite")
		self.assertEqual(
			[exercise.id for exercise in exercises.EXERCISES], [
				"de2uk", "numberByEar", "missingLetters", "uk2de", "wordByEar", "articleByEar", "articleTranslation", "plural",
				*(f"conjugation{tense.capitalize()}" for tense in tenses), "verbForms",
				"sentenceGap", "preposition", "sentenceFromWords", "sentenceByEar",
			],
		)
		self.assertEqual(
			{skill for exercise in exercises.EXERCISES for skill in exercise.skills}, {
				"de2uk", "numberByEar", "missingLetters", "uk2de", "wordByEar", "article", "dictation", "plural", "verbForms",
				"sentenceGap", "preposition", "sentenceFromWords", "sentenceByEar",
				*(f"{tense}{person}" for tense in tenses for person in range(1, 7)),
			},
		)

	def test_only_numbers_in_digits(self):
		number = makeWord("drei", "drei", "три", number="3")
		self.assertEqual(exercises.NUMBER_BY_EAR.getWords([number, HELFEN]), [number])
		self.assertEqual([exercises.NUMBER_BY_EAR.isInPath(word) for word in (number, HELFEN)], [True, False])
		# The same is asked once: a number in digits, another word as a translation
		self.assertEqual([exercises.DE_TO_UK.isInPath(word) for word in (number, HELFEN)], [False, True])

	def test_digits_are_a_translation_of_a_number(self):
		price = makeWord("p", "zwei Euro fünfzig", "2 євро 50 центів", number="2,50")
		(question,) = exercises.DE_TO_UK.ask("s", [price])
		for answer, right in (("2,50", True), ("2 євро 50 центів", True), ("2,15", False), ("", False)):
			match = exercises.DE_TO_UK.check(question, answer).match
			self.assertEqual((match.right, match.expected), (right, "2 євро 50 центів"), answer)

	def test_gaps(self):
		for text, count in (("Krankenhaus", 4), ("neu", 1), ("Ei", 1), ("E-Mail", 2), ("Guten Tag", 3)):
			for _number in range(50):
				gaps = module("exercises.words").chooseGaps(text)
				self.assertEqual(len(gaps), count, text)
				self.assertEqual(list(gaps), sorted(set(gaps)))
				self.assertTrue(all(index and text[index].isalpha() and text[index - 1].isalpha() for index in gaps))

	def test_every_bundled_word_has_gaps(self):
		for wordSet in module("wordsets").loadWordSets(WORDS_DIR)[0]:
			for word in wordSet.words:
				self.assertTrue(module("exercises.words").chooseGaps(word.de), word.de)


# The ids and the skills begin with "test", so a real exercise will never have the same ones
class GapInSentence(exercises.Exercise):
	"""A sentence with a gap: the answer is not the word itself, but its form in the example."""

	id = "testGapInSentence"
	skills = ("testSentence",)
	name = "Sentences with a gap"
	shortName = "Sentence"
	answerLabel = "&Missing word:"

	def getWords(self, items):
		return [word for word in items if self.findForm(word)]

	@staticmethod
	def findForm(word):
		"""Find the word in its example by the beginning."""
		parts = word.example.get("de", "").strip(".?!").split() if word.example else []
		return next((part for part in parts if part.lower().startswith(word.de[:4].lower())), "")

	def isInPath(self, word):
		return bool(self.findForm(word))

	def getText(self, question, puzzle):
		sentence = question.word.example["de"]
		return Message(question.word.example["translation"], sentence.replace(self.getAnswer(question), "..."))

	def getAnswer(self, question):
		return self.findForm(question.word)

	def getFullAnswer(self, question):
		return question.word.example["de"]

	def check(self, question, answer):
		form = replace(question.word, de=self.getAnswer(question), article=())
		return super().check(replace(question, word=form), answer)


class TimeByEar(exercises.Exercise):
	"""A time is played in German and typed in digits, they are the translation in the word set."""

	id = "testTimeByEar"
	skills = ("testTime",)
	name = shortName = "Time"
	isAnswerInGerman = False

	def getText(self, question, puzzle):
		return Message("", "Listen and type the time.")

	def getSound(self, question, puzzle):
		return module("pronunciation").Pronunciation(question.word.de)

	def getAnswer(self, question):
		return question.word.translations[0]

	def getRightAnswer(self, question):
		return question.word.translations[0]

	def check(self, question, answer):
		return module("exercises.base").Check(answers.checkTranslation(answer, question.word))


class RegisteredMixin:
	def register(self, exercise):
		exercises.EXERCISES.append(exercise)
		self.addCleanup(exercises.EXERCISES.remove, exercise)
		return exercise


class TestNewExercise(RegisteredMixin, TrainerTestCase):
	"""An exercise is only a class in the list, no other module knows about it."""

	def test_sentence_with_a_gap(self):
		exercise = self.register(GapInSentence())
		self.start(exercise, KOMMEN, HELFEN, isDaily=True)
		self.assertEqual((self.view.label, self.view.question), ("&Missing word:", "Der Arzt ... gleich."))
		self.assertEqual(self.session.remaining, 1)
		self.assertIn("Sentence. Лікар зараз прийде.", self.speech())
		self.assertEqual(self.do(self.trainer.hint)[1], "Begins with: k")
		speech, braille, played = self.answer("komt")
		self.assertEqual(speech, "Wrong. Missing letter: m, letter 3. The right answer:")
		self.assertTrue(braille.endswith("The right answer: Der Arzt kommt gleich."))
		self.assertEqual(played, ["Der Arzt kommt gleich."])
		self.do(self.trainer.proceed)
		self.assertEqual(self.answer("kommt")[0], "Right.")
		# The progress and the history are saved and read like those of the other exercises
		storage = Storage(self.folder / "wortly")
		progress = storage.load()
		self.assertEqual([key[1:] for key in progress.cards], [("kommen", "testSentence")])
		self.assertIn("Sentences with a gap: level 1 of 8", words.describeProgress(progress, "a1/arzt", KOMMEN, TODAY))
		wordSet = module("wordsets").WordSet(id="a1/arzt", version=1, level="A1", title={"uk": "x"}, words=(KOMMEN,))
		overview = module("overview")
		today = module("daily").date.today()
		history = overview.readHistory(storage.historyFile, today)
		(question, count), = overview.Overview.create(progress, [wordSet], history, today).hardest
		self.assertEqual((question.exercise, count), (exercise, 1))

	def test_daily_training(self):
		exercise = self.register(GapInSentence())
		daily, repetition = module("daily"), module("repetition")
		self.assertIs(daily.getPath(KOMMEN)[-1], exercise)
		self.assertNotIn(exercise, daily.getPath(HELFEN))
		wordSet = module("wordsets").WordSet(id="s", version=1, level="A1", title={"uk": "x"}, words=(KOMMEN,))
		progress = repetition.Progress()
		progress.cards["s", "kommen", "testSentence"] = repetition.Card(1, TODAY, TODAY.replace(day=1))
		question, = daily.DailyPlan.create(progress, [wordSet], TODAY).due
		self.assertIs(question.exercise, exercise)

	def test_answer_in_digits(self):
		exercise = self.register(TimeByEar())
		time = makeWord("halb_acht", "halb acht", "7:30")
		self.start(exercise, time)
		speech, _braille, played = self.answer("8:30")
		self.assertTrue(speech.endswith("The right answer: 7:30"), speech)
		self.assertEqual(played, [])
		self.assertEqual(self.do(self.trainer.spellAnswer)[0], module("letters").spell("7:30").speech)
		self.assertEqual(self.do(self.trainer.pronounce)[2], ["halb acht"])
		self.do(self.trainer.proceed)
		self.assertEqual(self.answer("7:30")[0], "Right.")
		# After the answers in German
		questions = [exercise.ask("s", [time])[0], exercises.UK_TO_DE.ask("s", [ARZT])[0]]
		session = module("session").Session(questions, module("repetition").Progress())
		self.assertIs(session.exercise, exercises.UK_TO_DE)

	def test_numbers_by_ear(self):
		time = makeWord("halb_acht", "halb acht", "пів на восьму", number="7:30")
		self.start(exercises.NUMBER_BY_EAR, time)
		self.assertEqual((self.view.label, self.view.question), ("&Answer in digits:", "Listen and type it in digits."))
		speech, _braille, played = self.answer("8:30")
		self.assertEqual((speech, played), ("Wrong. The right answer: 7:30", []))
		self.assertEqual(self.do(self.trainer.pronounce)[2], ["halb acht"])
		self.do(self.trainer.proceed)
		self.assertEqual(self.answer("19.30")[0], "Right.")

	def test_word_set_with_numbers(self):
		"""The existing exercises are enough to learn numbers."""
		daily, repetition = module("daily"), module("repetition")
		number = module("wordsets").parseWord({"id": "47", "type": "other", "de": "siebenundvierzig", "uk": ["47"]}, "s")
		wordSet = module("wordsets").WordSet(id="s", version=1, level="A1", title={"uk": "x"}, words=(number,))
		progress = repetition.Progress()
		for exercise in (exercises.DE_TO_UK, exercises.MISSING_LETTERS, exercises.UK_TO_DE, exercises.WORD_BY_EAR):
			session = module("session").Session(exercise.ask("s", [number]), progress)
			self.assertTrue(session.check("47" if exercise is exercises.DE_TO_UK else "siebenundvierzig").right, exercise.id)
		due = daily.DailyPlan.create(progress, [wordSet], module("daily").date.today() + timedelta(days=30)).due
		self.assertEqual([question.word for question in due], [number])

	def test_unknown_skill_is_still_damage(self):
		data = {"s": {"kommen": {"testSentence": {"box": 1, "due": "2026-12-24", "last": "2026-12-24"}}}}
		fromData = module("repetition").Progress.fromData
		self.assertFalse(fromData(data)[1])
		self.register(GapInSentence())
		self.assertTrue(fromData(data)[1])


class TestNewExerciseInTheWindows(RegisteredMixin, WindowTestCase):
	def test_choice_and_training(self):
		exercise = self.register(GapInSentence())
		self.startTraining(exercise, newWords=1)
		self.assertEqual((self.window.GetTitle(), options["exercise"]), ("Sentences with a gap", "testGapInSentence"))
		self.assertIn("...", self.window.questionField.GetValue())
		self.press(wx.WXK_RETURN)
		self.press(wx.WXK_RETURN)
		self.window.answerField.SetValue(self.window._trainer._session.question.answer)
		self.press(wx.WXK_RETURN)
		self.assertEqual(self.window.resultField.GetValue(), "Right.")
		self.window.Close()
		runDelayed()
		self.manager.open()
		self.assertEqual(self.window.exerciseChoice.GetStringSelection(), "Sentences with a gap")

	def test_advice_does_not_depend_on_the_order(self):
		"""An exercise for any words is the last in the list, but the advice for verbs is still about verbs."""
		self.register(TimeByEar())
		self.manager.open()
		verbs = next(item for item in self.window._wordSets if item.id == "verben/a")
		self.assertIn("for example “Three forms of verbs”", self.manager._suggestAnotherChoice(verbs, exercises.PLURAL))
