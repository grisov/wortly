# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The answers that the user has marked as right, and the copied report about a mistake."""

import json
from datetime import timedelta

from unit.wortly.test_trainer import TrainerTestCase
from wortlySupport import copied, errors, module, state
from wortlySupport.case import ARZT, FIEBER, HELFEN, TODAY, AddonTestCase, Clock, makeWord

ownanswers, overview = module("ownanswers"), module("overview")
OwnAnswers, OwnChange = ownanswers.OwnAnswers, ownanswers.OwnChange
Exercise, Session = module("exercises").Exercise, module("session").Session
Card, Progress, Skill = module("repetition").Card, module("repetition").Progress, module("repetition").Skill
Storage = module("storage").Storage


class TestSessionWithOwnAnswers(AddonTestCase):
	def setUp(self):
		super().setUp()
		self.own, self.progress = OwnAnswers(), Progress()

	def start(self, exercise, *words):
		return Session(exercise.ask("s", words), self.progress, Clock(), self.own)

	def change(self, exercise, answer, word=ARZT):
		"""Type an answer in a new session, press F7 and get what is done and whether the answer is right then."""
		session = self.start(exercise, word)
		session.check(answer)
		change = session.changeOwnAnswer()
		return change, session.outcome.typedRight

	def test_everything_is_judged_again(self):
		key = ("s", "arzt", Skill.UK_TO_DE)
		self.progress.cards[key] = card = Card(3, TODAY, TODAY - timedelta(days=7))
		session = self.start(Exercise.UK_TO_DE, ARZT, FIEBER)
		self.assertIs(session.changeOwnAnswer(), OwnChange.NOT_CHECKED)
		session.check("Mediziner")
		wrong = self.progress.cards[key]
		self.assertEqual((wrong.box, session.remaining, session.mistakeCount, session.rightCount), (0, 2, 1, 0))
		self.assertIs(session.changeOwnAnswer(), OwnChange.ADDED)
		self.assertTrue(session.outcome.right)
		self.assertEqual((self.progress.cards[key].box, session.remaining, session.mistakeCount, session.rightCount), (4, 1, 0, 1))
		self.assertEqual(session.hardQuestions, [])
		self.assertIs(session.changeOwnAnswer(), OwnChange.REMOVED)
		self.assertEqual((self.progress.cards[key], session.remaining, session.mistakeCount, session.rightCount), (wrong, 2, 1, 0))
		self.assertEqual(self.own.toData(), {})
		self.assertNotEqual(card, wrong)

	def test_new_word(self):
		session = self.start(Exercise.DE_TO_UK, ARZT)
		session.check("медик")
		session.changeOwnAnswer()
		self.assertEqual({card.box for card in self.progress.cards.values()}, {1})
		self.assertFalse(session.next())

	def test_hints_still_count(self):
		session = self.start(Exercise.UK_TO_DE, ARZT)
		for _letter in "Arzt":
			session.hint()
		session.check("Mediziner")
		session.changeOwnAnswer()
		self.assertTrue(session.outcome.typedRight)
		self.assertFalse(session.outcome.right)
		self.assertEqual(session.remaining, 1)

	def test_ukrainian(self):
		self.assertEqual(self.change(Exercise.DE_TO_UK, "лікар"), (OwnChange.ALREADY_RIGHT, True))
		self.assertEqual(self.change(Exercise.DE_TO_UK, "лікар, Медик; ескулап."), (OwnChange.ADDED, True))
		self.assertEqual(self.own.toData(), {"der Arzt": {"uk": ["Медик", "ескулап"]}})
		self.assertTrue(self.start(Exercise.DE_TO_UK, ARZT).check("медик").right)
		# Also in another set, and only one of the two is taken back
		self.assertEqual(self.change(Exercise.DE_TO_UK, "МЕДИК", makeWord("doc", "Arzt", "доктор", article=("der",))), (OwnChange.REMOVED, False))
		self.assertEqual(self.own.toData(), {"der Arzt": {"uk": ["ескулап"]}})

	def test_german_noun(self):
		self.assertEqual(self.change(Exercise.UK_TO_DE, "mediziner"), (OwnChange.ADDED, True))
		self.assertEqual(self.own.toData(), {"der Arzt": {"de": ["Mediziner"]}})
		# Without the article it does not suit the exercise with articles, it is replaced with the full one
		self.assertEqual(self.change(Exercise.ARTICLE_TRANSLATION, "Mediziner"), (OwnChange.ARTICLE_MISSING, False))
		self.assertEqual(self.change(Exercise.ARTICLE_TRANSLATION, "ein Mediziner"), (OwnChange.ARTICLE_MISSING, False))
		self.assertEqual(self.change(Exercise.ARTICLE_TRANSLATION, "der Mediziner"), (OwnChange.ADDED, True))
		self.assertEqual(self.own.toData(), {"der Arzt": {"de": ["der Mediziner"]}})
		outcome = self.start(Exercise.ARTICLE_TRANSLATION, ARZT).check("die Mediziner")
		self.assertEqual([mark.right for mark in outcome.marks], [False, True])
		self.assertTrue(self.start(Exercise.UK_TO_DE, ARZT).check("Mediziner").right)
		self.assertEqual(self.change(Exercise.UK_TO_DE, "der Mediziner"), (OwnChange.REMOVED, False))
		self.assertEqual(self.change(Exercise.ARTICLE_TRANSLATION, "die Arzt"), (OwnChange.UNSUITABLE, False))

	def test_german_verb(self):
		self.assertEqual(self.change(Exercise.UK_TO_DE, "beistehen", HELFEN), (OwnChange.ADDED, True))
		self.assertEqual(self.own.toData(), {"helfen": {"de": ["beistehen"]}})

	def test_unsuitable(self):
		for exercise, answer in (
			(Exercise.WORD_BY_EAR, "Mediziner"),
			(Exercise.ARTICLE_BY_EAR, "der Mediziner"),
			(Exercise.MISSING_LETTERS, "Mediziner"),
			(Exercise.UK_TO_DE, ""),
			(Exercise.UK_TO_DE, "der"),
			(Exercise.UK_TO_DE, "x" * 101),
			(Exercise.DE_TO_UK, " , "),
			(Exercise.DE_TO_UK, "я" * 101),
		):
			with self.subTest(exercise=exercise, answer=answer[:10]):
				self.assertEqual(self.change(exercise, answer), (OwnChange.UNSUITABLE, False))
		self.assertEqual(self.own.toData(), {})

	def test_saved_synonym_is_not_accepted_by_ear(self):
		self.change(Exercise.UK_TO_DE, "Mediziner")
		self.assertFalse(self.start(Exercise.WORD_BY_EAR, ARZT).check("Mediziner").right)


class TestFile(AddonTestCase):
	def setUp(self):
		super().setUp()
		self.storage = Storage(self.folder)
		self.file = self.folder / "answers.json"

	def test_damaged_answers_are_skipped(self):
		self.assertEqual(self.storage.loadOwnAnswers().toData(), {})
		good = {"der Arzt": {"uk": ["медик"]}}
		self.file.write_text(json.dumps({"format": 1, "answers": {**good, "x": {"uk": [1, ""], "fr": ["y"]}, "z": []}}), encoding="utf-8")
		self.assertEqual(self.storage.loadOwnAnswers().toData(), good)
		self.assertEqual(len(list(self.folder.glob("answers.damaged-*.json"))), 1)
		self.assertEqual(len(errors), 1)
		self.assertEqual(self.storage.loadOwnAnswers().toData(), good)
		self.assertEqual(len(errors), 1)


class TestTraining(TrainerTestCase):
	def test_answer_is_saved_and_taken_back(self):
		self.start(Exercise.DE_TO_UK, ARZT)
		self.assertIn("First check", self.do(self.trainer.changeOwnAnswer)[0])
		self.answer("медик")
		self.assertIn("Wrong.", self.view.result)
		speech = self.do(self.trainer.changeOwnAnswer)[0]
		self.assertEqual(speech, "Saved as a right answer: медик. Right.")
		self.assertEqual(self.view.result, speech)
		storage = Storage(self.folder / "wortly")
		self.assertEqual(storage.loadOwnAnswers().toData(), {"der Arzt": {"uk": ["медик"]}})
		self.assertEqual({card.box for card in storage.load().cards.values()}, {1})
		self.assertEqual(self.countAnswers(storage), (1, 1))
		self.assertTrue(self.do(self.trainer.changeOwnAnswer)[0].startswith("Not a right answer any more: медик. Wrong."))
		self.assertEqual(self.countAnswers(storage), (1, 0))
		self.do(self.trainer.changeOwnAnswer)
		self.assertEqual(self.countAnswers(storage), (1, 1))
		self.do(self.trainer.proceed)
		self.assertTrue(self.view.isFinished)

	def test_article_in_the_history(self):
		self.start(Exercise.ARTICLE_TRANSLATION, ARZT)
		self.answer("der Mediziner")
		speech, _braille, played = self.do(self.trainer.changeOwnAnswer)
		self.assertTrue(speech.startswith("Saved as a right answer: der Mediziner. Right. It is a synonym"), speech)
		self.assertEqual(played, ["der Arzt"])
		self.assertEqual(self.countAnswers(Storage(self.folder / "wortly")), (1, 1))

	@staticmethod
	def countAnswers(storage):
		history = overview.readHistory(storage.historyFile, TODAY - timedelta(days=9))
		answers = list(overview._joinAnswers(history))
		return len(answers), sum(map(overview._isRight, answers))

	def test_corrected_answer_does_not_hide_the_previous_one(self):
		self.start(Exercise.DE_TO_UK, ARZT, FIEBER)
		self.answer("x")
		self.do(self.trainer.proceed)
		self.answer("гарячка")
		self.do(self.trainer.changeOwnAnswer)
		self.assertEqual(self.countAnswers(Storage(self.folder / "wortly")), (2, 1))

	def test_report(self):
		self.start(Exercise.UK_TO_DE, FIEBER)
		self.assertIn("after the answer is checked", self.do(self.trainer.copyReport)[0])
		self.assertEqual(copied, [])
		self.answer("die Hitze")
		result = self.view.result
		self.assertIn("are copied", self.do(self.trainer.copyReport)[0])
		self.assertEqual(self.view.result, result)
		self.assertEqual(
			copied[0].split("\r\n"),
			[
				"Wortly 0.1.0, a1/arzt, fieber",
				"Word: das Fieber",
				"Exercise: From Ukrainian into German",
				"Question: температура (підвищена)",
				"Right answer: das Fieber",
				"My answer: die Hitze",
				"What is wrong: ",
			],
		)
		state.canCopy = False
		self.assertIn("could not be copied", self.do(self.trainer.copyReport)[0])

	def test_report_without_an_answer(self):
		self.start(Exercise.DE_TO_UK, ARZT)
		self.answer("")
		self.do(self.trainer.copyReport)
		self.assertIn("Right answer: лікар, доктор\r\nMy answer: -", copied[0])
