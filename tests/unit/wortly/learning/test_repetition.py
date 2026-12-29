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
Card, Progress = repetition.Card, repetition.Progress
KEY = ("a1/test", "arzt", "uk2de")
exercises = module("exercises")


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


class TestSeveralMistakes(unittest.TestCase):
	"""A card with mistakes is repeated on several days in succession before it goes on."""

	def setUp(self):
		self.progress = Progress()

	def answer(self, right, today, hinted=False):
		card = self.progress.answer(KEY, right, hinted, today)
		return card.box, (card.due - today).days, card.mistakes

	def follow(self, start, count=5):
		"""Answer right on the days when the card is due."""
		today, results = start, []
		for _number in range(count):
			results.append(self.answer(True, today))
			today += timedelta(days=results[-1][1])
		return results

	def test_days_after_the_mistakes(self):
		for mistakes, expected in (
			(0, [(1, 1, 0), (2, 3, 0), (3, 7, 0)]),
			(1, [(1, 1, 1), (2, 3, 0), (3, 7, 0), (4, 14, 0)]),
			(2, [(1, 1, 2), (1, 1, 1), (2, 3, 0), (3, 7, 0)]),
			(3, [(1, 1, 3), (1, 1, 2), (1, 1, 1), (2, 3, 0), (3, 7, 0)]),
			(5, [(1, 1, 3), (1, 1, 2), (1, 1, 1), (2, 3, 0), (3, 7, 0)]),
		):
			self.progress = Progress()
			for number in range(1, mistakes + 1):
				self.assertEqual(self.answer(False, TODAY), (0, 0, min(number, 3)))
			self.assertEqual(self.follow(TODAY, len(expected)), expected)

	def test_more_recalls_on_the_same_day_change_nothing(self):
		self.answer(False, TODAY)
		self.answer(False, TODAY)
		for _number in range(3):
			self.assertEqual(self.answer(True, TODAY), (1, 1, 2))

	def test_not_recalled_on_the_day_of_the_mistakes(self):
		"""The window was closed, so the first right answer is on another day."""
		for mistakes, expected in ((1, [(1, 1, 0), (2, 3, 0)]), (2, [(1, 1, 1), (2, 3, 0)]), (3, [(1, 1, 2), (1, 1, 1), (2, 3, 0)])):
			self.progress = Progress()
			for _number in range(mistakes):
				self.answer(False, TODAY)
			self.assertEqual(self.follow(day(2), len(expected)), expected)

	def test_put_off(self):
		for _number in range(6):
			self.answer(False, TODAY)
		self.progress.postpone(KEY, TODAY)
		self.assertEqual(self.progress.cards[KEY], Card(0, day(1), TODAY, 3))
		self.progress.postpone(KEY, TODAY)
		self.assertEqual(self.follow(day(1), 4), [(1, 1, 2), (1, 1, 1), (2, 3, 0), (3, 7, 0)])

	def test_well_known_word_is_put_off(self):
		def putOff():
			self.progress.cards[KEY] = Card(8, TODAY, day(-240))
			self.answer(False, TODAY)
			for _number in range(5):
				self.progress.countMistake(KEY)
			self.progress.postpone(KEY, TODAY)

		putOff()
		self.assertEqual(self.answer(False, day(1)), (0, 0, 3))
		self.assertEqual(self.follow(day(1), 4), [(1, 1, 3), (1, 1, 2), (1, 1, 1), (2, 3, 0)])
		putOff()
		self.assertEqual(self.follow(day(1), 3), [(5, 1, 2), (5, 1, 1), (6, 60, 0)])
		# After a single mistake, recalled on the same day, it is still a slip
		self.progress.cards[KEY] = Card(8, TODAY, day(-240))
		self.answer(False, TODAY)
		self.answer(True, TODAY)
		self.assertEqual(self.answer(False, day(1)), (2, 0, 2))

	def test_only_a_due_card_is_put_off(self):
		self.progress.cards[KEY] = card = Card(3, day(5), TODAY)
		self.progress.postpone(KEY, TODAY)
		self.progress.postpone(("s", "absent", "uk2de"), TODAY)
		self.assertEqual(self.progress.cards, {KEY: card})

	def test_mistake_in_a_copy(self):
		self.progress.cards[KEY] = card = Card(5, TODAY, TODAY, 1)
		for mistakes in (2, 3, 3):
			self.progress.countMistake(KEY)
			self.assertEqual(self.progress.cards[KEY], replace(card, mistakes=mistakes))
		self.progress.countMistake(("s", "absent", "uk2de"))
		self.assertEqual(list(self.progress.cards), [KEY])

	def test_well_known_word_goes_on_from_its_box(self):
		self.progress.cards[KEY] = Card(8, TODAY, day(-240))
		self.assertEqual(self.answer(False, TODAY), (5, 0, 1))
		self.progress.countMistake(KEY)
		self.assertEqual(self.follow(TODAY, 3), [(5, 1, 2), (5, 1, 1), (6, 60, 0)])

	def test_new_mistake_on_a_later_day(self):
		for _number in range(2):
			self.answer(False, TODAY)
		self.follow(TODAY, 2)
		self.assertEqual(self.answer(False, day(2)), (0, 0, 2))

	def test_hint_does_not_replace_a_right_answer(self):
		for mistakes in (1, 2, 3):
			self.progress.cards[KEY] = Card(1, TODAY, day(-1), mistakes)
			self.assertEqual(self.answer(True, TODAY, hinted=True), (1, 1, mistakes))

	def test_extra_practice_changes_nothing(self):
		self.progress.cards[KEY] = Card(1, day(1), day(-1), 2)
		self.assertEqual(self.answer(True, TODAY), (1, 1, 2))


class TestData(unittest.TestCase):
	def test_mistakes_are_saved_only_if_there_are_any(self):
		progress = Progress()
		progress.cards[KEY] = Card(1, day(1), TODAY)
		saved = {"box": 1, "due": day(1).isoformat(), "last": TODAY.isoformat()}
		self.assertEqual(progress.toData(), {"a1/test": {"arzt": {"uk2de": saved}}})
		self.assertEqual(Progress.fromData(progress.toData())[0].cards, progress.cards)
		progress.cards[KEY] = card = Card(1, day(1), TODAY, 2)
		data = progress.toData()
		self.assertEqual(data, {"a1/test": {"arzt": {"uk2de": {**saved, "mistakes": 2}}}})
		loaded, valid = Progress.fromData(data)
		self.assertEqual((loaded.cards, valid), ({KEY: card}, True))

	def test_round_trip(self):
		progress = Progress()
		progress.answer(KEY, True, False, TODAY)
		progress.answer(("a1/test", "arzt", "article"), False, False, TODAY)
		loaded, valid = Progress.fromData(progress.toData())
		self.assertTrue(valid)
		self.assertEqual(loaded.cards, progress.cards)

	def test_damaged_cards_are_skipped(self):
		progress = Progress()
		progress.answer(KEY, True, False, TODAY)
		good = progress.toData()["a1/test"]["arzt"]["uk2de"]
		for bad in ({"uk2de": {**good, "box": 9}}, {"uk2de": {**good, "due": "x"}}, *({"uk2de": {**good, "mistakes": wrong}} for wrong in (4, -1, "1", True, 1.0, None)), {"x": good}, {"uk2de": 1}, []):
			loaded, valid = Progress.fromData({"a1/test": {"arzt": {"uk2de": good}, "kopf": bad}})
			self.assertFalse(valid, bad)
			self.assertEqual(list(loaded.cards), [KEY], bad)


class TestSelection(unittest.TestCase):
	def setUp(self):
		self.progress = Progress()

	def setCard(self, word, due, skill="uk2de"):
		self.progress.cards["s", word.id, skill] = Card(1, due, day(-9))

	def select(self, newLimit=7, exercise=exercises.UK_TO_DE):
		questions = repetition.selectQuestions(self.progress, exercise.ask("s", WORDS), TODAY, newLimit, lambda items: None)
		return [question.word for question in questions]

	def test_due_words_are_counted_without_new_ones(self):
		self.setCard(HELFEN, day(-5))
		self.setCard(FIEBER, TODAY)
		self.setCard(KOEPFE, day(1))
		self.assertEqual(repetition.countDueQuestions(self.progress, exercises.UK_TO_DE.ask("s", WORDS), TODAY), 2)
		self.assertEqual(repetition.countDueQuestions(self.progress, exercises.UK_TO_DE.ask("other", WORDS), TODAY), 0)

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
		extra = repetition.selectExtraQuestions(self.progress, exercises.UK_TO_DE.ask("s", WORDS), lambda items: None)
		self.assertEqual(len(extra), len(WORDS))
		self.assertIs(extra[0].word, FIEBER)

	def test_a_word_is_due_if_one_of_its_skills_is(self):
		for word in WORDS:
			self.setCard(word, day(5), "article")
			self.setCard(word, day(5), "dictation")
		self.assertEqual(self.select(exercise=exercises.ARTICLE_BY_EAR), [])
		self.setCard(ARZT, TODAY, "article")
		self.assertEqual(self.select(exercise=exercises.ARTICLE_BY_EAR), [ARZT])

	def test_other_skills_and_sets_do_not_matter(self):
		self.setCard(ARZT, day(5), "de2uk")
		self.progress.cards["other", "arzt", "uk2de"] = Card(1, day(5), TODAY)
		self.assertIn(ARZT, self.select())

	def test_new_forms_are_about_different_verbs(self):
		"""The persons of one verb in a row would be only copied from each other."""
		verbs = [replace(GEHEN, id=wordId) for wordId in ("a", "b", "c")]
		questions = exercises.CONJUGATION_PRESENT.ask("s", verbs)

		def select(newLimit):
			chosen = repetition.selectQuestions(self.progress, questions, TODAY, newLimit)
			return [(question.word.id, question.variant) for question in chosen]

		self.assertEqual([wordId for wordId, _person in select(7)], ["a", "b", "c", "a", "b", "c", "a"])
		self.assertEqual(len(set(select(18))), 18)
		self.assertGreater(len({select(1)[0][1] for _number in range(100)}), 1)
		self.progress.cards["s", "a", "present2"] = Card(1, TODAY, day(-1))
		self.progress.cards["s", "b", "present3"] = Card(1, day(2), day(-1))
		chosen = select(3)
		self.assertEqual(chosen[0], ("a", 1))
		self.assertEqual([wordId for wordId, _person in chosen[1:]], ["c", "a", "b"])


class TestSpreadWords(unittest.TestCase):
	def spread(self, ids):
		questions = [exercises.CONJUGATION_PRESENT.ask("s", [replace(GEHEN, id=wordId)])[number % 6] for number, wordId in enumerate(ids)]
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
		session = module("session").Session(exercises.CONJUGATION_PRESENT.ask("s", verbs), Progress())
		order = [session.word.id]
		while session.check(session.question.answer) and session.next():
			order.append(session.word.id)
		self.assertEqual(order, ["a", "b"] * 6)
