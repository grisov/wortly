# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Checking of the typed answers."""

import unittest
from unittest.mock import patch

from wortlySupport import module
from wortlySupport.case import ARZT, FIEBER, HELFEN, JOGHURT, KOEPFE, STRASSE, Synonym, makeWord

answers = module("answers")
Flaw, ArticleFlaw = answers.Flaw, answers.ArticleFlaw


class TestGerman(unittest.TestCase):
	def check(self, answer, word, **kwargs):
		return answers.checkGerman(answer, word, **kwargs)

	def assertRight(self, answer, word):
		self.assertTrue(self.check(answer, word)[0].right, answer)

	def assertEdits(self, answer, word, *expected):
		match, _article = self.check(answer, word)
		self.assertFalse(match.right)
		self.assertEqual([(e.flaw, e.position, e.typed, e.expected) for e in match.edits], list(expected))

	def test_right_answers(self):
		for answer in ("Arzt", "der Arzt", "Der Arzt", "  der   Arzt ", "Arzt.", "der Arzt !", "ARZT", "Doktor"):
			self.assertRight(answer, ARZT)
		self.assertRight("helfen", HELFEN)

	def test_umlauts_typed_with_two_letters(self):
		for answer in ("Köpfe", "Koepfe", "KOEPFE", "Ko\u0308pfe", "die Koepfe"):
			self.assertRight(answer, KOEPFE)
		for answer in ("Straße", "Strasse", "STRASSE", "STRAẞE"):
			self.assertRight(answer, STRASSE)
		aerztin = makeWord("aerztin", "Ärztin", "лікарка", article=("die",))
		for answer in ("Ärztin", "Aerztin", "AErztin"):
			match = self.check(answer, aerztin)[0]
			self.assertTrue(match.right and not match.capitalMissing, answer)

	def test_an_unneeded_umlaut_is_a_mistake(self):
		steuer = makeWord("steuer", "Steuer", "податок", article=("die",))
		self.assertFalse(self.check("Steür", steuer)[0].right)

	def test_forgotten_umlaut(self):
		self.assertEdits("Kopfe", KOEPFE, (Flaw.UMLAUT, 2, "o", "ö"))
		self.assertEdits("arztin", makeWord("a", "Ärztin", "лікарка"), (Flaw.UMLAUT, 1, "a", "ä"))

	def test_one_wrong_letter(self):
		self.assertEdits("Fiber", FIEBER, (Flaw.MISSING, 3, "", "e"))
		self.assertEdits("Fieberr", FIEBER, (Flaw.EXTRA, 6, "r", ""))
		self.assertEdits("Fiefer", FIEBER, (Flaw.DIFFERENT, 4, "f", "b"))
		self.assertEdits("Feiber", FIEBER, (Flaw.SWAPPED, 2, "ei", "ie"))
		self.assertEdits("hel fen", HELFEN, (Flaw.EXTRA, 4, " ", ""))

	def test_two_mistakes_are_both_explained(self):
		krankenhaeuser = makeWord("k", "Krankenhäuser", "лікарні", article=("die",))
		self.assertEdits(
			"Krankenhausr", krankenhaeuser, (Flaw.UMLAUT, 9, "a", "ä"), (Flaw.MISSING, 12, "", "e"),
		)

	def test_another_word_is_not_explained(self):
		self.assertEdits("Zahn", ARZT)
		self.assertEdits("Kopfschmerzen", KOEPFE)

	def test_mistake_in_a_synonym(self):
		match, article = self.check("der Doktr", ARZT)
		self.assertEqual((match.right, match.expected, len(match.edits)), (False, "Doktor", 1))
		self.assertTrue(article.right)

	def test_synonyms_are_not_accepted_by_ear(self):
		self.assertFalse(self.check("Doktor", ARZT, synonyms=False)[0].right)

	def test_missing_capital_letter(self):
		match, _article = self.check("der arzt", ARZT)
		self.assertTrue(match.right and match.capitalMissing)
		self.assertFalse(self.check("Arzt", ARZT)[0].capitalMissing)
		self.assertFalse(self.check("helfen", HELFEN)[0].capitalMissing)
		# Together with another mistake it is not mentioned
		self.assertFalse(self.check("kopfe", KOEPFE)[0].capitalMissing)

	def test_article(self):
		for answer, flaw, typed in (
			("der Arzt", None, "der"),
			("die Arzt", ArticleFlaw.WRONG, "die"),
			("dre Arzt", ArticleFlaw.WRONG, "dre"),
			("Arzt", ArticleFlaw.MISSING, ""),
			("der Azt", None, "der"),
			("der", None, "der"),
			("", ArticleFlaw.MISSING, ""),
		):
			article = self.check(answer, ARZT)[1]
			self.assertEqual((article.flaw, article.typed), (flaw, typed), answer)

	def test_every_article_of_the_word_is_right(self):
		self.assertTrue(self.check("der Joghurt", JOGHURT)[1].right)
		self.assertTrue(self.check("das Joghurt", JOGHURT)[1].right)
		self.assertFalse(self.check("die Joghurt", JOGHURT)[1].right)

	def test_article_of_a_synonym(self):
		medikament = makeWord(
			"m", "Medikament", "ліки", article=("das",), deAlso=(Synonym("Arznei", ("die",)), Synonym("Pille", ("die",))),
		)
		for answer, flaw in (
			("die Arznei", None),
			("das Arznei", ArticleFlaw.WRONG),
			("Arznei", ArticleFlaw.MISSING),
			("das Medikament", None),
			("die Medikament", ArticleFlaw.WRONG),
		):
			match, article = self.check(answer, medikament)
			self.assertEqual((match.right, article.flaw), (True, flaw), answer)
			self.assertEqual(article.expected, ("die",) if "Arznei" in answer else ("das",))

	def test_verb_has_no_article(self):
		self.assertIsNone(self.check("helfen", HELFEN)[1])

	def test_only_a_similar_first_word_is_an_article(self):
		for answer, expected in (
			("Arz t", ""),
			("Ar zt", ""),
			("ein Arzt", "ein"),
			("Den Arzt", "den"),
			("einen Arzt", "einen"),
			("dr Arzt", "dr"),
			("dre Arzt", "dre"),
		):
			self.assertEqual(self.check(answer, ARZT)[1].typed, expected, answer)
		self.assertEdits("Arz t", ARZT, (Flaw.EXTRA, 4, " ", ""))

	def test_missing_space_after_the_article(self):
		space = (Flaw.SPACE, 4, "", " ")
		for answer, typed, right in (("derArzt", "der", True), ("DerArzt.", "der", True), ("diearzt", "die", False)):
			self.assertEdits(answer, ARZT, space)
			article = self.check(answer, ARZT)[1]
			self.assertEqual((article.typed, article.right), (typed, right), answer)
		self.assertEqual(self.check("derDoktor", ARZT)[0].expected, "Doktor")

	def test_words_that_begin_like_an_article(self):
		dienst = makeWord("w", "Dienst", "служба", article=("der",))
		self.assertRight("Dienst", dienst)
		self.assertEdits("Diens", dienst, (Flaw.MISSING, 6, "", "t"))
		self.assertEdits("derDienst", dienst, (Flaw.SPACE, 4, "", " "))
		for answer in ("Dienst", "Derby", "der", "die"):
			match, article = self.check(answer, ARZT)
			self.assertEqual((match.right, match.edits), (False, ()), answer)
			self.assertEqual(article.typed, answer if answer in ("der", "die") else "")
		verb = makeWord("w", "dienen", "служити")
		self.assertNotIn(Flaw.SPACE, [edit.flaw for edit in self.check("diedienen", verb)[0].edits])

	def test_cyrillic_letter(self):
		word = makeWord("w", "müde", "втомлений")
		self.assertEdits("мuede", word, (Flaw.CYRILLIC, 1, "м", "m"))

	def test_long_text_is_not_compared(self):
		def findShortEdits(typed, expected):
			self.assertLess(len(typed), 100, "too slow")
			return findEdits(typed, expected)

		findEdits = answers.findEdits
		with patch.object(answers, "findEdits", findShortEdits):
			self.assertFalse(self.check("Arzt " * 10000, ARZT)[0].right)
			self.assertFalse(answers.checkUkrainian("лікар" * 10000, ARZT).right)
			self.assertFalse(answers.checkUkrainian("лікар " * 5000 + "," + "x" * 5000, ARZT).right)
		self.assertRight("AEAEAE", makeWord("w", "äää", "x"))

	def test_only_an_article_or_nothing_is_wrong(self):
		for answer in ("der", "", "  ", "..."):
			self.assertFalse(self.check(answer, ARZT)[0].right)


class TestUkrainian(unittest.TestCase):
	def test_any_translation_in_any_case(self):
		for answer in ("лікар", "Доктор", " ЛІКАР. ", "лі\u0301кар"):
			self.assertTrue(answers.checkUkrainian(answer, ARZT).right, answer)

	def test_letters_with_marks_are_kept(self):
		word = makeWord("w", "Joghurt", "йогурт", "їжа")
		self.assertTrue(answers.checkUkrainian("и\u0306огурт", word).right)
		self.assertFalse(answers.checkUkrainian("иогурт", word).right)
		self.assertFalse(answers.checkUkrainian("іжа", word).right)

	def test_apostrophes(self):
		word = makeWord("w", "Gesundheit", "здоров’я")
		for apostrophe in "'’ʼ‘`´":
			self.assertTrue(answers.checkUkrainian(f"здоров{apostrophe}я", word).right, apostrophe)
		self.assertFalse(answers.checkUkrainian("здоровя", word).right)

	def test_mistake_in_the_closest_translation(self):
		match = answers.checkUkrainian("дктор", ARZT)
		self.assertEqual((match.expected, match.edits[0].flaw, match.edits[0].expected), ("доктор", Flaw.MISSING, "о"))

	def test_several_translations(self):
		for answer in ("лікар, доктор", "Доктор,лікар.", "лікар; доктор", "лікар / доктор", "лікар,"):
			self.assertTrue(answers.checkUkrainian(answer, ARZT).right, answer)
		match = answers.checkUkrainian("лікар, дктор", ARZT)
		self.assertEqual((match.right, match.expected, len(match.edits)), (False, "доктор", 1))
		self.assertFalse(answers.checkUkrainian("лікар, стіл", ARZT).right)
		self.assertFalse(answers.checkUkrainian("лікар, стіл, доктор", ARZT).right)
		self.assertFalse(answers.checkUkrainian(",", ARZT).right)

	def test_latin_letter(self):
		edits = answers.checkUkrainian("лiкар", ARZT).edits
		self.assertEqual([(e.flaw, e.position, e.expected) for e in edits], [(Flaw.LATIN, 2, "і")])

	def test_rare_translation(self):
		word = makeWord("w", "Freund", "друг", ukAlso=("товариш",))
		self.assertTrue(answers.checkUkrainian("Товариш", word).right)
		self.assertTrue(answers.checkUkrainian("друг, товариш", word).right)
		self.assertEqual(answers.checkUkrainian("товарш", word).expected, "товариш")
		self.assertEqual(answers.checkUkrainian("стіл", word).expected, "друг")
