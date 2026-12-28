# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The flow of a training session."""

import unittest
from unittest.mock import patch

from wortlySupport import module
from wortlySupport.case import ARZT, FIEBER, GEHEN, HELFEN, JOGHURT, KOEPFE, STRASSE, WORDS, Clock, makeWord

Session, exercises = module("session").Session, module("exercises")
Progress = module("repetition").Progress


class SessionTestCase(unittest.TestCase):
	def setUp(self):
		self.progress = Progress()
		self.clock = Clock()

	def start(self, exercise, *words):
		return Session(exercise.ask("s", words), self.progress, self.clock)

	def box(self, word, skill):
		card = self.progress.cards.get(("s", word.id, skill))
		return card and card.box


class TestSession(SessionTestCase):
	def test_mistaken_word_comes_back_after_three_others(self):
		session = self.start(exercises.UK_TO_DE, ARZT, KOEPFE, FIEBER, STRASSE, JOGHURT)
		session.check("falsch")
		order = []
		while session.next():
			order.append(session.word.id)
			session.check(session.word.de)
		self.assertEqual(order, ["koepfe", "fieber", "strasse", "arzt", "joghurt"])
		self.assertEqual(self.box(ARZT, "uk2de"), 1)

	def test_keyboard_layout_is_changed_once(self):
		german = exercises.UK_TO_DE.ask("s", [ARZT, FIEBER])
		ukrainian = exercises.DE_TO_UK.ask("s", [KOEPFE, HELFEN, STRASSE, JOGHURT, GEHEN])
		session = Session([ukrainian[0], german[0], *ukrainian[1:], german[1]], self.progress, self.clock)
		order, mistaken = [], {"arzt", "fieber", "koepfe", "gehen"}
		while True:
			word = session.word
			order.append(word.id)
			isWrong = word.id in mistaken
			mistaken.discard(word.id)
			session.check("x" if isWrong else word.uk[0] if session.exercise is exercises.DE_TO_UK else word.de)
			if not session.next():
				break
		self.assertEqual(
			order, ["arzt", "fieber", "arzt", "fieber", "koepfe", "helfen", "strasse", "joghurt", "koepfe", "gehen", "gehen"],
		)

	def test_the_last_word_is_asked_until_it_is_right(self):
		session = self.start(exercises.UK_TO_DE, ARZT)
		for _number in range(3):
			session.check("")
			self.assertTrue(session.next())
			self.assertIs(session.word, ARZT)
		session.check("Arzt")
		self.assertFalse(session.next())

	def test_summary(self):
		session = self.start(exercises.UK_TO_DE, ARZT, HELFEN, FIEBER)
		self.assertEqual(session.remaining, 3)
		for answer in ("x", "x", "Fieber", "x", "Arzt", "helfen"):
			if session.outcome:
				session.next()
			# The order: arzt, helfen, fieber, arzt, helfen, arzt
			session.check(session.word.de if answer != "x" else "x")
		self.assertFalse(session.next())
		self.assertEqual((session.rightCount, session.mistakeCount, session.remaining), (1, 3, 0))
		self.assertEqual([(question.word.id, count) for question, count in session.hardQuestions], [("arzt", 2), ("helfen", 1)])

	def test_article_and_word_are_separate(self):
		session = self.start(exercises.ARTICLE_BY_EAR, ARZT)
		self.assertFalse(session.check("die Arzt").right)
		self.assertEqual((self.box(ARZT, "article"), self.box(ARZT, "dictation")), (0, 1))
		session = self.start(exercises.ARTICLE_TRANSLATION, FIEBER)
		self.assertFalse(session.check("das Fiber").right)
		self.assertEqual((self.box(FIEBER, "article"), self.box(FIEBER, "dictation")), (1, 0))

	def test_synonym_with_an_article(self):
		for answer, article in (("der Doktor", 1), ("die Doktor", 0), ("Doktor", 0)):
			self.progress = Progress()
			session = self.start(exercises.ARTICLE_TRANSLATION, ARZT)
			self.assertEqual(session.check(answer).right, article == 1, answer)
			self.assertEqual((self.box(ARZT, "article"), self.box(ARZT, "dictation")), (article, 1), answer)
		self.assertFalse(self.start(exercises.ARTICLE_BY_EAR, ARZT).check("der Doktor").right)

	def test_wrong_article_does_not_matter_in_translation(self):
		outcome = self.start(exercises.UK_TO_DE, ARZT).check("die Arzt")
		self.assertTrue(outcome.right)
		self.assertFalse(outcome.article.right)
		self.assertIsNone(self.box(ARZT, "article"))

	def test_word_with_gaps(self):
		with patch.object(module("exercises.words"), "chooseGaps", side_effect=[(1, 3), (2,)]):
			session = self.start(exercises.MISSING_LETTERS, ARZT)
			self.assertEqual([session.text.braille] * 2, ["лікар. A_z_", session.text.braille])
			self.assertEqual([session.hint() for _number in range(3)], [("Arz_", False), ("Arzt", True), ("Arzt", True)])
			# The hints do not change the question
			self.assertEqual(session.text.braille, "лікар. A_z_")
			outcome = session.check("Arzt")
			self.assertEqual((outcome.right, outcome.revealed), (False, ("missingLetters",)))
			self.assertTrue(session.next())
			self.assertEqual(session.text.braille, "лікар. Ar_t")
			self.assertFalse(session.check("Doktor").right)

	def test_dictation_of_any_word(self):
		self.assertTrue(self.start(exercises.WORD_BY_EAR, HELFEN).check("helfen").right)
		self.assertTrue(self.start(exercises.WORD_BY_EAR, ARZT).check("der Arzt").right)
		self.assertFalse(self.start(exercises.WORD_BY_EAR, ARZT).check("Doktor").right)
		self.assertEqual((self.box(ARZT, "wordByEar"), self.box(ARZT, "dictation")), (0, None))

	def test_plural(self):
		balkon = makeWord("b", "Balkon", "балкон", article=("der",), plural="Balkone", pluralAlso=("Balkons",))
		for answer, right in (
			("Balkone", True), ("die Balkone", True), ("Balkons", True), ("der Balkone", True), ("Balkon", False), ("", False),
		):
			self.assertEqual(self.start(exercises.PLURAL, balkon).check(answer).right, right, answer)
		session = self.start(exercises.PLURAL, balkon)
		self.assertEqual((session.hint(), session.hint()), (("B", False), ("Ba", False)))

	def test_plural_equal_to_the_singular(self):
		enkel = makeWord("e", "Enkel", "онук", article=("der",), plural="Enkel")
		for answer, right in (("der Enkel", False), ("das enkel", False), ("Enkel", True), ("die Enkel", True)):
			self.progress = Progress()
			outcome = self.start(exercises.PLURAL, enkel).check(answer)
			self.assertEqual((outcome.right, self.box(enkel, "plural")), (right, int(right)), answer)
		arzt = makeWord("arzt", "Arzt", "лікар", article=("der",), plural="Ärzte")
		outcome = self.start(exercises.PLURAL, arzt).check("der Ärzte")
		self.assertTrue(outcome.right)
		self.assertFalse(outcome.article.right)

	def test_hint_letter_by_letter(self):
		session = self.start(exercises.UK_TO_DE, ARZT)
		hints = [session.hint() for _number in range(5)]
		self.assertEqual(hints, [("A", False), ("Ar", False), ("Arz", False), ("Arzt", True), ("Arzt", True)])

	def test_every_hint_reveals_a_letter(self):
		for exercise, word, count in (
			(exercises.DE_TO_UK, makeWord("w", "Termin", "запис на прийом", article=("der",)), 13),
			(exercises.ARTICLE_TRANSLATION, makeWord("w", "Rotes Kreuz", "x", article=("das",)), 11),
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
		session = self.start(exercises.UK_TO_DE, ARZT, HELFEN)
		for _number in range(3):
			session.hint()
		outcome = session.check("Arzt")
		self.assertTrue(outcome.right)
		self.assertEqual((outcome.revealed, self.box(ARZT, "uk2de")), ((), 0))
		session.next()
		self.assertEqual(session.remaining, 1)
		session.check("helfen")
		self.assertEqual(self.box(HELFEN, "uk2de"), 1)

	def test_wholly_revealed_answer_is_a_mistake(self):
		for exercise, skill, answer in (
			(exercises.UK_TO_DE, "uk2de", "Arzt"),
			(exercises.DE_TO_UK, "de2uk", "лікар"),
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
		session = self.start(exercises.UK_TO_DE, ARZT)
		while not session.hint()[1]:
			pass
		outcome = session.check("Azt")
		self.assertEqual((outcome.right, outcome.typedRight, outcome.revealed), (False, False, ()))

	def test_hint_reveals_the_article_and_the_word_separately(self):
		due = self.clock.today
		for hints, revealed, boxes in (
			(0, (), (2, 2)),
			(1, ("article",), (0, 2)),
			(2, ("article",), (0, 1)),
			(4, ("article",), (0, 1)),
			(5, ("article", "dictation"), (0, 0)),
		):
			self.progress = Progress()
			self.clock.today = due
			for skill in ("article", "dictation"):
				self.progress.answer(("s", "arzt", skill), True, False, due)
			self.clock.advance(1)
			session = self.start(exercises.ARTICLE_BY_EAR, ARZT)
			for _number in range(hints):
				session.hint()
			outcome = session.check("der Arzt")
			self.assertEqual((outcome.right, outcome.revealed), (not hints, revealed), hints)
			self.assertEqual((self.box(ARZT, "article"), self.box(ARZT, "dictation")), boxes, hints)

	def test_hint_text_with_an_article(self):
		session = self.start(exercises.ARTICLE_BY_EAR, FIEBER)
		self.assertEqual([session.hint(), session.hint()], [("das", False), ("das F", False)])

	def test_midnight_during_a_session(self):
		session = self.start(exercises.UK_TO_DE, ARZT)
		session.check("x")
		session.next()
		self.clock.advance(1)
		session.check("Arzt")
		self.assertEqual((self.progress.cards["s", "arzt", "uk2de"].due - self.clock.today).days, 1)


class TestVerbs(SessionTestCase):
	def test_every_person_has_its_own_progress(self):
		questions = exercises.CONJUGATION_PRETERITE.ask("s", [GEHEN, ARZT])
		self.assertEqual([item.fullAnswer for item in questions], ["ich ging", "du gingst", "er ging", "wir gingen", "ihr gingt", "sie gingen"])
		session = Session(questions, self.progress, self.clock)
		self.assertTrue(session.check("ging").right)
		session.next()
		self.assertFalse(session.check("ging").right)
		self.assertEqual((self.box(GEHEN, "preterite1"), self.box(GEHEN, "preterite2")), (1, 0))
		self.assertEqual((session.rightCount, session.mistakeCount, session.remaining), (1, 1, 5))
		self.assertEqual(session.hardQuestions, [(questions[1], 1)])

	def test_impersonal_verb_is_not_conjugated(self):
		regnen = makeWord("regnen", "regnen", "йти (про дощ)", forms=GEHEN.forms)
		self.assertEqual(exercises.CONJUGATION_PRESENT.ask("s", [regnen]), [])
		self.assertEqual(len(exercises.VERB_FORMS.ask("s", [regnen])), 1)

	def test_hints_reveal_the_forms_one_by_one(self):
		session = self.start(exercises.VERB_FORMS, GEHEN)
		self.assertEqual([session.hint() for _number in range(3)], [("geht", False), ("geht, ging", False), ("geht, ging, ist gegangen", True)])
		self.assertFalse(session.check("geht, ging, ist gegangen").right)

	def test_hints_for_a_compound_tense(self):
		session = self.start(exercises.CONJUGATION_PERFECT, GEHEN)
		hints = [session.hint()[0] for _number in range(4)]
		self.assertEqual(hints, ["b", "bi", "bin", "bin g"])
