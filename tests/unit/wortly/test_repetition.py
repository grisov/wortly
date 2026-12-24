# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Leitner boxes and the choice of words."""

import unittest
from datetime import timedelta

from wortlySupport import module
from wortlySupport.case import ARZT, FIEBER, HELFEN, KOEPFE, TODAY, WORDS

repetition = module("repetition")
Card, Progress, Skill = repetition.Card, repetition.Progress, repetition.Skill
KEY = ("a1/test", "arzt", Skill.UK_TO_DE)
SKILLS = (Skill.UK_TO_DE,)


def day(number):
	return TODAY + timedelta(days=number)


class TestBoxes(unittest.TestCase):
	def setUp(self):
		self.progress = Progress()

	def answer(self, right, today, hinted=False):
		card = self.progress.answer(KEY, right, hinted, today)
		return card.box, (card.due - today).days

	def test_right_answers_climb_to_the_last_box(self):
		today = TODAY
		results = []
		for _number in range(6):
			result = self.answer(True, today)
			results.append(result)
			today += timedelta(days=result[1])
		self.assertEqual(results, [(1, 1), (2, 3), (3, 7), (4, 14), (5, 30), (5, 30)])

	def test_mistake_returns_to_the_first_box(self):
		self.progress.cards[KEY] = Card(4, TODAY, day(-14))
		self.assertEqual(self.answer(False, TODAY), (0, 0))

	def test_repaired_card_stays_in_box_one_that_day(self):
		self.progress.cards[KEY] = Card(4, TODAY, day(-14))
		self.answer(False, TODAY)
		for _number in range(3):
			self.assertEqual(self.answer(True, TODAY), (1, 1))

	def test_extra_practice_does_not_raise(self):
		self.progress.cards[KEY] = Card(2, day(2), day(-1))
		self.assertEqual(self.answer(True, TODAY), (2, 2))
		self.assertEqual(self.answer(True, day(2)), (3, 7))

	def test_mistake_in_extra_practice_counts(self):
		self.progress.cards[KEY] = Card(2, day(2), day(-1))
		self.assertEqual(self.answer(False, TODAY), (0, 0))

	def test_hinted_answer_does_not_climb(self):
		self.progress.cards[KEY] = Card(2, TODAY, day(-3))
		self.assertEqual(self.answer(True, TODAY, hinted=True), (2, 3))

	def test_hinted_new_word_stays_due(self):
		self.assertEqual(self.answer(True, TODAY, hinted=True), (0, 0))


class TestData(unittest.TestCase):
	def test_round_trip(self):
		progress = Progress()
		progress.answer(KEY, True, False, TODAY)
		progress.answer(("a1/test", "arzt", Skill.ARTICLE), False, False, TODAY)
		loaded, valid = Progress.fromData(progress.toData())
		self.assertTrue(valid)
		self.assertEqual(loaded.cards, progress.cards)

	def test_damaged_cards_are_skipped(self):
		progress = Progress()
		progress.answer(KEY, True, False, TODAY)
		good = progress.toData()["a1/test"]["arzt"]["uk2de"]
		for bad in ({"uk2de": {**good, "box": 6}}, {"uk2de": {**good, "due": "x"}}, {"x": good}, {"uk2de": 1}, []):
			loaded, valid = Progress.fromData({"a1/test": {"arzt": {"uk2de": good}, "kopf": bad}})
			self.assertFalse(valid, bad)
			self.assertEqual(list(loaded.cards), [KEY], bad)


class TestSelection(unittest.TestCase):
	def setUp(self):
		self.progress = Progress()

	def setCard(self, word, due, skill=Skill.UK_TO_DE):
		self.progress.cards["s", word.id, skill] = Card(1, due, day(-9))

	def select(self, newLimit=7, skills=SKILLS):
		return repetition.selectWords(self.progress, "s", WORDS, skills, TODAY, newLimit, lambda words: None)

	def test_due_words_are_counted_without_new_ones(self):
		self.setCard(HELFEN, day(-5))
		self.setCard(FIEBER, TODAY)
		self.setCard(KOEPFE, day(1))
		self.assertEqual(repetition.countDueWords(self.progress, "s", WORDS, SKILLS, TODAY), 2)
		self.assertEqual(repetition.countDueWords(self.progress, "other", WORDS, SKILLS, TODAY), 0)

	def test_due_words_first_then_new_ones(self):
		self.setCard(HELFEN, day(-5))
		self.setCard(FIEBER, TODAY)
		self.setCard(KOEPFE, day(1))
		self.assertEqual([word.id for word in self.select(newLimit=2)], ["helfen", "fieber", "arzt", "strasse"])

	def test_nothing_is_due(self):
		for word in WORDS:
			self.setCard(word, day(3))
		self.setCard(FIEBER, day(1))
		self.assertEqual(self.select(), [])
		extra = repetition.selectExtraWords(self.progress, "s", WORDS, SKILLS, lambda words: None)
		self.assertEqual(len(extra), len(WORDS))
		self.assertIs(extra[0], FIEBER)

	def test_a_word_is_due_if_one_of_its_skills_is(self):
		skills = (Skill.ARTICLE, Skill.DICTATION)
		for word in WORDS:
			self.setCard(word, day(5), Skill.ARTICLE)
			self.setCard(word, day(5), Skill.DICTATION)
		self.assertEqual(self.select(skills=skills), [])
		self.setCard(ARZT, TODAY, Skill.ARTICLE)
		self.assertEqual(self.select(skills=skills), [ARZT])

	def test_other_skills_and_sets_do_not_matter(self):
		self.setCard(ARZT, day(5), Skill.DE_TO_UK)
		self.progress.cards["other", "arzt", Skill.UK_TO_DE] = Card(1, day(5), TODAY)
		self.assertIn(ARZT, self.select())
