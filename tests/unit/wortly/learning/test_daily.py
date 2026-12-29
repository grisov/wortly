# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The choice of questions for today's training."""

import unittest
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

from wortlySupport import WORDS_DIR, module
from wortlySupport.case import ARZT, GEHEN, TODAY, Clock, makeWord

daily, repetition = module("daily"), module("repetition")
exercises, Card = module("exercises"), repetition.Card
WordSet, Session = module("wordsets").WordSet, module("session").Session
NOUN = replace(ARZT, plural="Ärzte")
NEU = makeWord("neu", "neu", "новий")
# The rules are tested with these exercises, the new ones do not matter
KNOWN = [
	exercises.DE_TO_UK, exercises.MISSING_LETTERS, exercises.UK_TO_DE, exercises.WORD_BY_EAR,
	exercises.ARTICLE_BY_EAR, exercises.ARTICLE_TRANSLATION, exercises.PLURAL,
	exercises.CONJUGATION_PRESENT, exercises.CONJUGATION_FUTURE, exercises.CONJUGATION_PERFECT, exercises.CONJUGATION_PRETERITE,
	exercises.VERB_FORMS,
]


def makeSet(setId, *words):
	return WordSet(id=setId, version=1, level="A1", title={"uk": setId}, words=words)


class DailyTestCase(unittest.TestCase):
	def setUp(self):
		self.enterContext(patch.object(daily, "EXERCISES", KNOWN))


class TestPath(DailyTestCase):
	def test_path(self):
		first = [exercises.DE_TO_UK, exercises.MISSING_LETTERS, exercises.UK_TO_DE]
		wohnen = makeWord(
			"w", "wohnen", "жити", forms={"present3": "wohnt", "preterite": "wohnte", "participle": "gewohnt", "auxiliary": "haben"},
		)
		eltern = makeWord("e", "Eltern", "батьки", article=("die",), plural="Eltern", pluralOnly=True)
		for word, others in (
			(NOUN, [exercises.ARTICLE_BY_EAR, exercises.PLURAL]), (ARZT, [exercises.ARTICLE_BY_EAR]), (eltern, [exercises.WORD_BY_EAR]),
			(NEU, [exercises.WORD_BY_EAR]), (GEHEN, [exercises.WORD_BY_EAR, exercises.VERB_FORMS]), (wohnen, [exercises.WORD_BY_EAR]),
		):
			self.assertEqual(list(daily.getPath(word)), first + others, word.de)

	def test_irregular_verbs(self):
		verbs = {
			word.de: word for wordSet in module("wordsets").loadWordSets(WORDS_DIR)[0] for word in wordSet.words if word.forms
		}
		for name in ("arbeiten", "wandern", "ausfüllen", "anmelden", "telefonieren", "regnen"):
			self.assertFalse(module("verbs").isIrregular(verbs[name]), name)
		for name in ("sein", "haben", "bringen", "müssen", "wissen", "schneiden", "einladen", "tun", "kennen", "wollen", "sollen"):
			self.assertTrue(module("verbs").isIrregular(verbs[name]), name)


class TestPlan(DailyTestCase):
	def setUp(self):
		super().setUp()
		self.progress = repetition.Progress()
		self.clock = Clock()

	def plan(self, *wordSets):
		return daily.DailyPlan.create(self.progress, wordSets, self.clock.today)

	def due(self, *wordSets):
		return [(question.setId, question.word.id, question.exercise) for question in self.plan(*wordSets).due]

	def card(self, setId, wordId, skill, box, due=0, last=-1):
		day = self.clock.today
		self.progress.cards[setId, wordId, skill] = Card(box, day + timedelta(days=due), day + timedelta(days=last))

	def test_new_word_goes_through_its_path(self):
		wordSet, asked = makeSet("s", NOUN), []
		for _day in range(8):
			questions = self.plan(wordSet).choose("s", 40, 7)
			session = Session(questions, self.progress, self.clock)
			asked.append(session.exercise)
			self.assertEqual(session.remaining, 1)
			self.assertTrue(session.check(session.question.fullAnswer if len(asked) > 1 else "лікар").right)
			# Once a day
			self.assertEqual(self.plan(wordSet).choose("s", 40, 7), [])
			self.clock.advance(1)
		self.assertEqual(
      asked, [
       exercises.DE_TO_UK, exercises.MISSING_LETTERS, exercises.UK_TO_DE, exercises.UK_TO_DE, exercises.ARTICLE_BY_EAR,
       exercises.ARTICLE_BY_EAR, exercises.UK_TO_DE, exercises.PLURAL,
      ],
  )

	def test_exercise_is_repeated_until_it_is_right(self):
		wordSet = makeSet("s", NOUN)
		self.card("s", "arzt", "missingLetters", 0, due=0, last=-3)
		self.assertEqual(self.due(wordSet), [("s", "arzt", exercises.MISSING_LETTERS)])
		# The mistake of today was not corrected: the window was closed
		self.card("s", "arzt", "missingLetters", 0, due=0, last=0)
		self.assertEqual(self.due(wordSet), [("s", "arzt", exercises.MISSING_LETTERS)])

	def test_preparation_is_replaced_by_the_next_exercise(self):
		wordSet = makeSet("s", NOUN)
		self.card("s", "arzt", "de2uk", 1)
		self.assertEqual(self.due(wordSet), [("s", "arzt", exercises.MISSING_LETTERS)])
		# A harder exercise trained separately makes the easier ones unnecessary
		self.card("s", "arzt", "uk2de", 2, due=2)
		self.assertEqual(self.due(wordSet), [("s", "arzt", exercises.ARTICLE_BY_EAR)])

	def test_word_known_in_another_set(self):
		first, second = makeSet("a", GEHEN), makeSet("b", replace(GEHEN, id="gehen2"), NEU)
		plan = self.plan(first, second)
		self.assertEqual((len(plan.new["a"]), len(plan.new["b"])), (1, 2))
		self.card("a", "gehen", "uk2de", 3, due=-1, last=-8)
		plan = self.plan(first, second)
		self.assertEqual([question.word.id for question in plan.new["b"]], ["neu"])
		self.assertNotIn("a", plan.new)
		self.assertEqual(self.due(first, second), [("a", "gehen", exercises.UK_TO_DE)])
		# The latest answer matters: the word was repeated in the other set
		self.card("b", "gehen2", "uk2de", 4, due=9, last=-5)
		self.assertEqual(self.due(first, second), [("b", "gehen2", exercises.WORD_BY_EAR)])
		self.card("b", "gehen2", "uk2de", 4, due=9, last=0)
		self.assertEqual(self.due(first, second), [])

	def test_every_started_exercise_is_repeated(self):
		wordSet = makeSet("s", NOUN)
		for skill in ("uk2de", "article", "dictation", "plural"):
			self.card("s", "arzt", skill, 3, due=5)
		self.assertEqual(self.due(wordSet), [])
		for skill, exercise in (("wordByEar", exercises.WORD_BY_EAR), ("article", exercises.ARTICLE_BY_EAR), ("plural", exercises.PLURAL)):
			self.card("s", "arzt", skill, 3, due=-3 if skill == "wordByEar" else -4 if skill == "article" else -5)
			self.assertEqual(self.due(wordSet), [("s", "arzt", exercise)])

	def test_other_exercises_of_a_word_wait_until_tomorrow(self):
		wordSet = makeSet("s", NOUN)
		self.card("s", "arzt", "uk2de", 4, due=9, last=0)
		for skill in ("article", "dictation"):
			self.card("s", "arzt", skill, 1, due=-2, last=-3)
		self.assertEqual(self.due(wordSet), [])
		self.clock.advance(1)
		self.assertEqual(self.due(wordSet), [("s", "arzt", exercises.ARTICLE_BY_EAR)])

	def test_conjugation_waits_for_the_word_itself(self):
		wordSet = makeSet("s", GEHEN)
		for skill in ("uk2de", "wordByEar", "verbForms"):
			self.card("s", "gehen", skill, 3, due=5)
		self.card("s", "gehen", "preterite2", 1, due=-9)
		self.card("s", "gehen", "present1", 1, due=-4)
		question, = self.plan(wordSet).due
		self.assertEqual(question.fullAnswer, "du gingst")
		self.card("s", "gehen", "verbForms", 3, due=0)
		self.assertEqual(self.due(wordSet), [("s", "gehen", exercises.VERB_FORMS)])

	def test_conjugated_verb_is_still_new(self):
		verbs = [replace(GEHEN, id=f"g{number}", de=f"gehen{number}") for number in range(20)]
		wordSet, other = makeSet("s", *verbs), makeSet("t", replace(verbs[0], id="same"), NEU)
		for verb in verbs:
			for person in range(1, 7):
				self.card("s", verb.id, f"present{person}", 1, due=-person)
		plan = self.plan(wordSet, other)
		self.assertEqual((len(plan.due), len(plan.new["s"]), len(plan.new["t"])), (20, 20, 2))
		chosen = plan.choose("s", 40, 7)
		# Each verb once: as a new word or in the conjugation
		self.assertEqual(len({question.word.id for question in chosen}), len(chosen))
		new = [question for question in chosen if question.exercise is exercises.DE_TO_UK]
		self.assertEqual((len(new), new), (7, chosen[-7:]))
		chosen = plan.choose("t", 40, 7)
		self.assertEqual(len({question.word.full for question in chosen}), len(chosen))
		self.assertEqual([question.word.id for question in chosen[-2:]], ["same", "neu"])

	def test_word_started_in_a_separate_exercise(self):
		"""It is not new, although the exercise is not on its path, and the path goes on day by day."""
		wohnen = makeWord(
			"w", "wohnen", "жити", forms={"present3": "wohnt", "preterite": "wohnte", "participle": "gewohnt", "auxiliary": "haben"},
		)
		for word, exercise in ((NOUN, exercises.WORD_BY_EAR), (wohnen, exercises.VERB_FORMS)):
			self.assertNotIn(exercise, daily.getPath(word))
			self.progress = repetition.Progress()
			wordSet, asked = makeSet("s", word), []
			session = Session(exercise.ask("s", [word]), self.progress, self.clock)
			self.assertTrue(session.check(session.question.answer).right)
			plan = self.plan(wordSet)
			self.assertEqual((plan.due, plan.new, plan.postponed), ((), {}, frozenset()))
			for _day in range(12):
				self.clock.advance(1)
				plan = self.plan(wordSet)
				self.assertEqual(plan.new, {})
				if plan.due:
					session = Session(plan.choose("s", 40, 7), self.progress, self.clock)
					asked.append(session.exercise)
					isUkrainian = session.exercise is exercises.DE_TO_UK
					self.assertTrue(session.check(word.translations[0] if isUkrainian else session.question.fullAnswer).right)
					self.assertEqual(self.plan(wordSet).due, ())
			self.assertEqual(asked[:3], [exercise, exercises.DE_TO_UK, exercises.MISSING_LETTERS])
			self.assertLessEqual({*daily.getPath(word), exercise}, {*asked})

	def test_new_word_is_not_asked_twice_a_day(self):
		first, second = makeSet("s", GEHEN), makeSet("t", replace(GEHEN, id="same"), NEU)
		self.card("s", "gehen", "present1", 1, due=1, last=0)
		plan = self.plan(first, second)
		self.assertEqual((plan.due, [question.word.id for question in plan.new["t"]]), ((), ["neu"]))
		self.assertEqual((plan.new.get("s"), plan.postponed), (None, {"s", "t"}))
		self.clock.advance(1)
		plan = self.plan(first, second)
		self.assertEqual((len(plan.new["s"]), len(plan.new["t"]), plan.postponed), (1, 2, frozenset()))

	def test_long_pause(self):
		words = [replace(NEU, id=f"n{number}", de=f"neu{number}") for number in range(100)]
		verbs = [replace(GEHEN, id=f"g{number}", de=f"gehen{number}") for number in range(50)]
		for number, word in enumerate(words):
			self.card("s", word.id, "uk2de", 2, due=-number)
		for number, verb in enumerate(verbs):
			for skill in ("uk2de", "wordByEar", "verbForms"):
				self.card("s", verb.id, skill, 4, due=9)
			self.card("s", verb.id, "present1", 1, due=-200 - number)
		plan = self.plan(makeSet("s", *words, *verbs), makeSet("new", ARZT))
		self.assertEqual(len(plan.due), 150)
		chosen = plan.choose("new", 40, 7)
		self.assertEqual(len(chosen), 40)
		tenses = [question.word.id for question in chosen if question.exercise.isSideline]
		self.assertEqual(tenses, [f"g{number}" for number in range(49, 39, -1)])
		self.assertEqual(sum(question.exercise.isSideline for question in plan.choose("new", 10, 7)), 2)
		others = [question.word.id for question in chosen if not question.exercise.isSideline]
		self.assertEqual(others, [f"n{number}" for number in range(99, 69, -1)])

	def test_right_answer_with_a_hint_is_enough_for_today(self):
		wordSet = makeSet("s", NEU)
		self.card("s", "neu", "uk2de", 2)
		session = Session(self.plan(wordSet).choose("s", 40, 7), self.progress, self.clock)
		session.check("x")
		session.next()
		session.hint()
		self.assertTrue(session.check("neu").right)
		self.assertEqual(self.due(wordSet), [])
		self.clock.advance(1)
		self.assertEqual(self.due(wordSet), [("s", "neu", exercises.UK_TO_DE)])

	def follow(self, wordSet, mistakes, days):
		"""Make mistakes in what is asked first, then answer right. Return what is asked on each day."""
		asked = []
		for _day in range(days):
			questions = self.plan(wordSet).choose("s", 40, 7)
			self.assertLessEqual(len(questions), 1)
			asked.append(questions[0].exercise if questions else None)
			if questions:
				session = Session(questions, self.progress, self.clock)
				while True:
					session.check("x" if mistakes > 0 else session.question.answer)
					mistakes -= 1
					if not session.next():
						break
				# Not twice a day
				self.assertEqual(self.plan(wordSet).choose("s", 40, 7), [])
			self.clock.advance(1)
		return asked

	def test_exercise_is_not_passed_while_there_are_mistakes(self):
		wordSet, first, second = makeSet("s", NEU), exercises.DE_TO_UK, exercises.MISSING_LETTERS
		for mistakes, count in ((0, 1), (1, 2), (2, 3), (3, 4), (5, 4)):
			self.progress = repetition.Progress()
			asked = self.follow(wordSet, mistakes, 7)
			self.assertEqual(asked[:count + 2], [first] * count + [second, exercises.UK_TO_DE], mistakes)
		self.progress = repetition.Progress()
		self.card("s", "neu", "de2uk", 1, due=1)
		self.assertEqual(self.follow(wordSet, 2, 4), [second] * 3 + [exercises.UK_TO_DE])

	def test_harder_exercise_replaces_an_easier_one_with_mistakes(self):
		wordSet = makeSet("s", NEU)
		self.progress.cards["s", "neu", "de2uk"] = Card(1, self.clock.today, self.clock.today - timedelta(days=1), 2)
		self.assertEqual(self.due(wordSet), [("s", "neu", exercises.DE_TO_UK)])
		self.card("s", "neu", "uk2de", 2, due=2)
		self.assertEqual(self.due(wordSet), [("s", "neu", exercises.WORD_BY_EAR)])

	def test_missing_word_with_mistakes_waits_for_the_repetitions(self):
		word = replace(NEU, example={"de": "Das ist neu.", "translation": "Це нове."})
		wordSet, gap = makeSet("s", word), exercises.SENTENCE_GAP
		self.enterContext(patch.object(daily, "EXERCISES", [*KNOWN, gap]))
		for skill in ("uk2de", "wordByEar"):
			self.card("s", "neu", skill, 4, due=2 if skill == "uk2de" else 9)
		asked = self.follow(wordSet, 2, 12)
		# The due repetition takes one of the days
		self.assertEqual(asked[:5], [gap, gap, exercises.UK_TO_DE, gap, None])
		self.assertNotIn(gap, asked[4:])

	def test_mistake_in_a_copy_does_not_stop_the_path(self):
		"""The noun was typed right and is due much later, only the copy had a mistake in it."""
		wordSet = makeSet("s", NOUN)
		self.card("s", "arzt", "uk2de", 5, due=9)
		self.card("s", "arzt", "article", 5, due=9)
		self.progress.cards["s", "arzt", "dictation"] = Card(5, self.clock.today + timedelta(days=30), self.clock.today - timedelta(days=1), 1)
		self.assertEqual(self.due(wordSet), [("s", "arzt", exercises.PLURAL)])

	def test_closed_in_the_middle_of_a_correction(self):
		wordSet = makeSet("s", NEU)
		self.card("s", "neu", "uk2de", 2)

		def start():
			questions = self.plan(wordSet).choose("s", 40, 7)
			return Session(questions, self.progress, self.clock, withCorrection=True)

		session = start()
		session.check("x")
		session.correct("x")
		self.assertTrue(session.isCorrecting)
		# The question is asked again on the same day, but not after too many mistakes
		session = start()
		self.assertEqual((session.word.id, session.isCorrecting), ("neu", False))
		session.check("x")
		for _number in range(5):
			session.correct("x")
		self.assertTrue(session.isCorrecting)
		self.assertEqual(self.due(wordSet), [])
		asked = []
		for _day in range(8):
			self.clock.advance(1)
			isDue = bool(self.due(wordSet))
			asked.append(isDue)
			if isDue:
				start().check("neu")
		# Three days in succession after three or more mistakes, then as usual
		self.assertEqual(asked[:4], [True] * 4)

	def test_new_words_after_the_others(self):
		words = [replace(NEU, id=f"n{number}", de=f"neu{number}") for number in range(20)]
		self.card("s", "n0", "de2uk", 0, due=-5)
		self.card("s", "n1", "uk2de", 1, due=-1)
		chosen = self.plan(makeSet("s", *words)).choose("s", 40, 3)
		self.assertEqual([question.word.id for question in chosen], ["n0", "n1", "n2", "n3", "n4"])
		for number in range(2, 20):
			self.card("s", f"n{number}", "uk2de", 1, due=-1)
		more = [replace(word, id=f"m{word.id}", de=f"m{word.de}") for word in words]
		many = [replace(NEU, id=f"x{number}", de=f"x{number}") for number in range(18)]
		for word in many:
			self.card("s", word.id, "uk2de", 1, due=-1)
		chosen = self.plan(makeSet("s", *words, *many), makeSet("t", *more)).choose("t", 40, 7)
		self.assertEqual((len(chosen), [question.setId for question in chosen][-3:]), (40, ["s", "t", "t"]))
