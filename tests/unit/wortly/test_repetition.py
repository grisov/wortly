# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Leitner boxes and the choice of words."""

import unittest
from dataclasses import replace
from datetime import timedelta
from itertools import pairwise, product

from wortlySupport import module
from wortlySupport.case import ARZT, FIEBER, GEHEN, HELFEN, KOEPFE, TODAY, WORDS

repetition = module("repetition")
Card, Progress, Skill = repetition.Card, repetition.Progress, repetition.Skill
KEY = ("a1/test", "arzt", Skill.UK_TO_DE)
Exercise = module("exercises").Exercise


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
		for _number in range(9):
			result = self.answer(True, today)
			results.append(result)
			today += timedelta(days=result[1])
		self.assertEqual(results, [(1, 1), (2, 3), (3, 7), (4, 14), (5, 30), (6, 60), (7, 120), (8, 240), (8, 240)])

	def test_mistake_returns_to_the_first_box(self):
		self.progress.cards[KEY] = Card(4, TODAY, day(-14))
		self.assertEqual(self.answer(False, TODAY), (0, 0))

	def test_repaired_card_stays_in_box_one_that_day(self):
		self.progress.cards[KEY] = Card(4, TODAY, day(-14))
		self.answer(False, TODAY)
		for _number in range(3):
			self.assertEqual(self.answer(True, TODAY), (1, 1))

	def test_slip_in_a_well_known_word(self):
		for box, lower in ((4, 0), (5, 2), (6, 3), (7, 4), (8, 5)):
			for due in (0, 9):
				self.progress.cards[KEY] = Card(box, day(due), day(-1))
				self.assertEqual(self.answer(False, TODAY), (lower, 0))
				# Corrected in the same training, asked tomorrow, then it goes on from there
				self.assertEqual(self.answer(True, TODAY), (max(lower, 1), 1))
				self.assertEqual(self.answer(True, day(1))[0], max(lower, 1) + 1)

	def test_slip_corrected_on_another_day_or_with_a_hint(self):
		for hinted, today in ((False, day(3)), (True, TODAY), (True, day(3))):
			self.progress.cards[KEY] = Card(8, TODAY, day(-240))
			self.answer(False, TODAY)
			self.assertEqual(self.answer(True, today, hinted), (5, 1))

	def test_second_mistake_in_succession_returns_to_the_first_box(self):
		self.progress.cards[KEY] = Card(8, TODAY, day(-240))
		self.answer(False, TODAY)
		self.assertEqual(self.answer(False, TODAY), (0, 0))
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

	def test_hinted_new_word_is_due_tomorrow(self):
		self.assertEqual(self.answer(True, TODAY, hinted=True), (0, 1))

	def test_mistake_corrected_with_a_hint_is_due_tomorrow(self):
		self.assertEqual(self.answer(False, TODAY), (0, 0))
		self.assertEqual(self.answer(True, TODAY, hinted=True), (0, 1))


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
		for bad in ({"uk2de": {**good, "box": 9}}, {"uk2de": {**good, "due": "x"}}, {"x": good}, {"uk2de": 1}, []):
			loaded, valid = Progress.fromData({"a1/test": {"arzt": {"uk2de": good}, "kopf": bad}})
			self.assertFalse(valid, bad)
			self.assertEqual(list(loaded.cards), [KEY], bad)


class TestSelection(unittest.TestCase):
	def setUp(self):
		self.progress = Progress()

	def setCard(self, word, due, skill=Skill.UK_TO_DE):
		self.progress.cards["s", word.id, skill] = Card(1, due, day(-9))

	def select(self, newLimit=7, exercise=Exercise.UK_TO_DE):
		questions = repetition.selectQuestions(self.progress, exercise.ask("s", WORDS), TODAY, newLimit, lambda items: None)
		return [question.word for question in questions]

	def test_due_words_are_counted_without_new_ones(self):
		self.setCard(HELFEN, day(-5))
		self.setCard(FIEBER, TODAY)
		self.setCard(KOEPFE, day(1))
		self.assertEqual(repetition.countDueQuestions(self.progress, Exercise.UK_TO_DE.ask("s", WORDS), TODAY), 2)
		self.assertEqual(repetition.countDueQuestions(self.progress, Exercise.UK_TO_DE.ask("other", WORDS), TODAY), 0)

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
		extra = repetition.selectExtraQuestions(self.progress, Exercise.UK_TO_DE.ask("s", WORDS), lambda items: None)
		self.assertEqual(len(extra), len(WORDS))
		self.assertIs(extra[0].word, FIEBER)

	def test_a_word_is_due_if_one_of_its_skills_is(self):
		for word in WORDS:
			self.setCard(word, day(5), Skill.ARTICLE)
			self.setCard(word, day(5), Skill.DICTATION)
		self.assertEqual(self.select(exercise=Exercise.ARTICLE_BY_EAR), [])
		self.setCard(ARZT, TODAY, Skill.ARTICLE)
		self.assertEqual(self.select(exercise=Exercise.ARTICLE_BY_EAR), [ARZT])

	def test_other_skills_and_sets_do_not_matter(self):
		self.setCard(ARZT, day(5), Skill.DE_TO_UK)
		self.progress.cards["other", "arzt", Skill.UK_TO_DE] = Card(1, day(5), TODAY)
		self.assertIn(ARZT, self.select())

	def test_new_forms_are_about_different_verbs(self):
		"""The persons of one verb in a row would be only copied from each other."""
		verbs = [replace(GEHEN, id=wordId) for wordId in ("a", "b", "c")]
		questions = Exercise.CONJUGATION_PRESENT.ask("s", verbs)

		def select(newLimit):
			chosen = repetition.selectQuestions(self.progress, questions, TODAY, newLimit)
			return [(question.word.id, question.person) for question in chosen]

		self.assertEqual([wordId for wordId, _person in select(7)], ["a", "b", "c", "a", "b", "c", "a"])
		self.assertEqual(len(set(select(18))), 18)
		self.assertGreater(len({select(1)[0][1] for _number in range(100)}), 1)
		self.progress.cards["s", "a", Skill("present2")] = Card(1, TODAY, day(-1))
		self.progress.cards["s", "b", Skill("present3")] = Card(1, day(2), day(-1))
		chosen = select(3)
		self.assertEqual(chosen[0], ("a", 1))
		self.assertEqual([wordId for wordId, _person in chosen[1:]], ["c", "a", "b"])


class TestSpreadWords(unittest.TestCase):
	def spread(self, ids):
		questions = [Exercise.CONJUGATION_PRESENT.ask("s", [replace(GEHEN, id=wordId)])[number % 6] for number, wordId in enumerate(ids)]
		result = repetition.spreadWords(questions)
		self.assertEqual(sorted(map(id, result)), sorted(map(id, questions)))
		return "".join(question.word.id for question in result)

	def test_order_changes_only_if_needed(self):
		for ids, expected in (
			("", ""), ("a", "a"), ("abcd", "abcd"), ("abab", "abab"), ("aabb", "abab"), ("aabcd", "abacd"), ("bcaaa", "abaca"),
			# Impossible, but the others are not wasted together
			("aaaab", "abaaa"), ("aaa", "aaa"),
		):
			self.assertEqual(self.spread(ids), expected)

	def test_neighbours_are_different_whenever_possible(self):
		for ids in product("abc", repeat=7):
			result = self.spread(ids)
			isPossible = max(map(ids.count, ids)) <= 4
			self.assertEqual(not any(first == second for first, second in pairwise(result)), isPossible, ids)

	def test_session_uses_it(self):
		verbs = [replace(GEHEN, id=wordId) for wordId in "ab"]
		session = module("session").Session(Exercise.CONJUGATION_PRESENT.ask("s", verbs), Progress())
		order = [session.word.id]
		while session.check(session.question.answer) and session.next():
			order.append(session.word.id)
		self.assertEqual(order, ["a", "b"] * 6)
