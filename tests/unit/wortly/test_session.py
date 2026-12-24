# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The flow of a training session."""

import unittest

from wortlySupport import module
from wortlySupport.case import ARZT, FIEBER, HELFEN, JOGHURT, KOEPFE, STRASSE, WORDS, Clock, makeWord

Session, Exercise = module("session").Session, module("session").Exercise
Progress, Skill = module("repetition").Progress, module("repetition").Skill


class TestSession(unittest.TestCase):
	def setUp(self):
		self.progress = Progress()
		self.clock = Clock()

	def start(self, exercise, *words):
		return Session("s", exercise, words, self.progress, self.clock)

	def box(self, word, skill):
		card = self.progress.cards.get(("s", word.id, skill))
		return card and card.box

	def test_mistaken_word_comes_back_after_three_others(self):
		session = self.start(Exercise.UK_TO_DE, ARZT, KOEPFE, FIEBER, STRASSE, JOGHURT)
		session.check("falsch")
		order = []
		while session.next():
			order.append(session.word.id)
			session.check(session.word.de)
		self.assertEqual(order, ["koepfe", "fieber", "strasse", "arzt", "joghurt"])
		self.assertEqual(self.box(ARZT, Skill.UK_TO_DE), 1)

	def test_the_last_word_is_asked_until_it_is_right(self):
		session = self.start(Exercise.UK_TO_DE, ARZT)
		for _number in range(3):
			session.check("")
			self.assertTrue(session.next())
			self.assertIs(session.word, ARZT)
		session.check("Arzt")
		self.assertFalse(session.next())

	def test_summary(self):
		session = self.start(Exercise.UK_TO_DE, ARZT, HELFEN, FIEBER)
		self.assertEqual(session.remaining, 3)
		for answer in ("x", "x", "Fieber", "x", "Arzt", "helfen"):
			if session.outcome:
				session.next()
			# The order: arzt, helfen, fieber, arzt, helfen, arzt
			session.check(session.word.de if answer != "x" else "x")
		self.assertFalse(session.next())
		self.assertEqual((session.rightCount, session.mistakeCount, session.remaining), (1, 3, 0))
		self.assertEqual([(word.id, count) for word, count in session.hardWords], [("arzt", 2), ("helfen", 1)])

	def test_article_and_word_are_separate(self):
		session = self.start(Exercise.ARTICLE_BY_EAR, ARZT)
		self.assertFalse(session.check("die Arzt").right)
		self.assertEqual((self.box(ARZT, Skill.ARTICLE), self.box(ARZT, Skill.DICTATION)), (0, 1))
		session = self.start(Exercise.ARTICLE_TRANSLATION, FIEBER)
		self.assertFalse(session.check("das Fiber").right)
		self.assertEqual((self.box(FIEBER, Skill.ARTICLE), self.box(FIEBER, Skill.DICTATION)), (1, 0))

	def test_synonym_with_an_article(self):
		for answer, article in (("der Doktor", 1), ("die Doktor", 0), ("Doktor", 0)):
			self.progress = Progress()
			session = self.start(Exercise.ARTICLE_TRANSLATION, ARZT)
			self.assertEqual(session.check(answer).right, article == 1, answer)
			self.assertEqual((self.box(ARZT, Skill.ARTICLE), self.box(ARZT, Skill.DICTATION)), (article, 1), answer)
		self.assertFalse(self.start(Exercise.ARTICLE_BY_EAR, ARZT).check("der Doktor").right)

	def test_wrong_article_does_not_matter_in_translation(self):
		outcome = self.start(Exercise.UK_TO_DE, ARZT).check("die Arzt")
		self.assertTrue(outcome.right)
		self.assertFalse(outcome.article.right)
		self.assertIsNone(self.box(ARZT, Skill.ARTICLE))

	def test_only_nouns_for_articles(self):
		self.assertNotIn(HELFEN, Exercise.ARTICLE_BY_EAR.getWords(WORDS))
		self.assertIn(HELFEN, Exercise.UK_TO_DE.getWords(WORDS))

	def test_nouns_used_only_in_the_plural_have_no_article_to_learn(self):
		eltern = makeWord("eltern", "Eltern", "батьки", article=("die",), plural="Eltern", pluralOnly=True)
		for exercise in Exercise:
			self.assertEqual(exercise.getWords([eltern]), [] if exercise.withArticle else [eltern])

	def test_hint_letter_by_letter(self):
		session = self.start(Exercise.UK_TO_DE, ARZT)
		hints = [session.hint() for _number in range(5)]
		self.assertEqual(hints, [("A", False), ("Ar", False), ("Arz", False), ("Arzt", True), ("Arzt", True)])

	def test_every_hint_reveals_a_letter(self):
		for exercise, word, count in (
			(Exercise.DE_TO_UK, makeWord("w", "Termin", "запис на прийом", article=("der",)), 13),
			(Exercise.ARTICLE_TRANSLATION, makeWord("w", "Rotes Kreuz", "x", article=("das",)), 11),
		):
			self.progress = Progress()
			session = self.start(exercise, word)
			hints = [session.hint()]
			while not hints[-1][1]:
				hints.append(session.hint())
			self.assertEqual(len({text.replace(" ", "") for text, _isWhole in hints}), count)
			self.assertEqual(len(hints), count)
			self.assertEqual(session.hint(), hints[-1])
			self.assertTrue(session.check(hints[-1][0]).revealed)

	def test_partial_hint_only_keeps_the_interval(self):
		session = self.start(Exercise.UK_TO_DE, ARZT, HELFEN)
		for _number in range(3):
			session.hint()
		outcome = session.check("Arzt")
		self.assertTrue(outcome.right)
		self.assertEqual((outcome.revealed, self.box(ARZT, Skill.UK_TO_DE)), ((), 0))
		session.next()
		self.assertEqual(session.remaining, 1)
		session.check("helfen")
		self.assertEqual(self.box(HELFEN, Skill.UK_TO_DE), 1)

	def test_wholly_revealed_answer_is_a_mistake(self):
		for exercise, skill, answer in (
			(Exercise.UK_TO_DE, Skill.UK_TO_DE, "Arzt"),
			(Exercise.DE_TO_UK, Skill.DE_TO_UK, "лікар"),
		):
			self.progress = Progress()
			self.progress.answer(("s", "arzt", skill), True, False, self.clock.today)
			self.clock.advance(1)
			session = self.start(exercise, ARZT)
			while not session.hint()[1]:
				pass
			outcome = session.check(answer)
			self.assertEqual((outcome.right, outcome.typedRight, outcome.revealed), (False, True, (skill,)))
			self.assertEqual((self.box(ARZT, skill), session.mistakeCount, session.rightCount), (0, 1, 0))
			# It comes back, and the hints begin again
			self.assertTrue(session.next())
			self.assertFalse(session.hint()[1])

	def test_wrong_answer_after_all_hints_is_only_a_mistake(self):
		session = self.start(Exercise.UK_TO_DE, ARZT)
		while not session.hint()[1]:
			pass
		outcome = session.check("Azt")
		self.assertEqual((outcome.right, outcome.typedRight, outcome.revealed), (False, False, ()))

	def test_hint_reveals_the_article_and_the_word_separately(self):
		due = self.clock.today
		for hints, revealed, boxes in (
			(0, (), (2, 2)),
			(1, (Skill.ARTICLE,), (0, 2)),
			(2, (Skill.ARTICLE,), (0, 1)),
			(4, (Skill.ARTICLE,), (0, 1)),
			(5, (Skill.ARTICLE, Skill.DICTATION), (0, 0)),
		):
			self.progress = Progress()
			self.clock.today = due
			for skill in (Skill.ARTICLE, Skill.DICTATION):
				self.progress.answer(("s", "arzt", skill), True, False, due)
			self.clock.advance(1)
			session = self.start(Exercise.ARTICLE_BY_EAR, ARZT)
			for _number in range(hints):
				session.hint()
			outcome = session.check("der Arzt")
			self.assertEqual((outcome.right, outcome.revealed), (not hints, revealed), hints)
			self.assertEqual((self.box(ARZT, Skill.ARTICLE), self.box(ARZT, Skill.DICTATION)), boxes, hints)

	def test_hint_text_with_an_article(self):
		session = self.start(Exercise.ARTICLE_BY_EAR, FIEBER)
		self.assertEqual([session.hint(), session.hint()], [("das", False), ("das F", False)])

	def test_midnight_during_a_session(self):
		session = self.start(Exercise.UK_TO_DE, ARZT)
		session.check("x")
		session.next()
		self.clock.advance(1)
		session.check("Arzt")
		self.assertEqual((self.progress.cards["s", "arzt", Skill.UK_TO_DE].due - self.clock.today).days, 1)
