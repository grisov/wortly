# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Checking of the typed answers."""

import unittest
from unittest.mock import patch

from wortlySupport import WORDS_DIR, module
from wortlySupport.case import ARZT, FIEBER, GEHEN, HELFEN, JOGHURT, KOEPFE, STRASSE, Synonym, makeWord

answers, conjugation = module("answers"), module("conjugation")
exercises = module("exercises")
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
			self.assertFalse(answers.checkTranslation("лікар" * 10000, ARZT).right)
			self.assertFalse(answers.checkTranslation("лікар " * 5000 + "," + "x" * 5000, ARZT).right)
		self.assertRight("AEAEAE", makeWord("w", "äää", "x"))

	def test_only_an_article_or_nothing_is_wrong(self):
		for answer in ("der", "", "  ", "..."):
			self.assertFalse(self.check(answer, ARZT)[0].right)


class TestUkrainian(unittest.TestCase):
	def test_any_translation_in_any_case(self):
		for answer in ("лікар", "Доктор", " ЛІКАР. ", "лі\u0301кар"):
			self.assertTrue(answers.checkTranslation(answer, ARZT).right, answer)

	def test_letters_with_marks_are_kept(self):
		word = makeWord("w", "Joghurt", "йогурт", "їжа")
		self.assertTrue(answers.checkTranslation("и\u0306огурт", word).right)
		self.assertFalse(answers.checkTranslation("иогурт", word).right)
		self.assertFalse(answers.checkTranslation("іжа", word).right)

	def test_apostrophes(self):
		word = makeWord("w", "Gesundheit", "здоров’я")
		for apostrophe in "'’ʼ‘`´":
			self.assertTrue(answers.checkTranslation(f"здоров{apostrophe}я", word).right, apostrophe)
		self.assertFalse(answers.checkTranslation("здоровя", word).right)

	def test_mistake_in_the_closest_translation(self):
		match = answers.checkTranslation("дктор", ARZT)
		self.assertEqual((match.expected, match.edits[0].flaw, match.edits[0].expected), ("доктор", Flaw.MISSING, "о"))

	def test_several_translations(self):
		for answer in ("лікар, доктор", "Доктор,лікар.", "лікар; доктор", "лікар / доктор", "лікар,"):
			self.assertTrue(answers.checkTranslation(answer, ARZT).right, answer)
		match = answers.checkTranslation("лікар, дктор", ARZT)
		self.assertEqual((match.right, match.expected, len(match.edits)), (False, "доктор", 1))
		self.assertFalse(answers.checkTranslation("лікар, стіл", ARZT).right)
		self.assertFalse(answers.checkTranslation("лікар, стіл, доктор", ARZT).right)
		self.assertFalse(answers.checkTranslation(",", ARZT).right)

	def test_clarification_in_brackets(self):
		"""The right answer is shown with it, so the user may type it too."""
		word = makeWord("w", "kennen", "знати", "бути знайомим", hint="людину, місце або річ")
		for answer in ("знати (людину, місце або річ)", "знати (людину, місце або річ), бути знайомим", "знати(людину)"):
			self.assertTrue(answers.checkTranslation(answer, word).right, answer)
		for answer in ("(знати)", "вміти (людину)"):
			self.assertFalse(answers.checkTranslation(answer, word).right, answer)

	def test_latin_letter(self):
		edits = answers.checkTranslation("лiкар", ARZT).edits
		self.assertEqual([(e.flaw, e.position, e.expected) for e in edits], [(Flaw.LATIN, 2, "і")])

	def test_rare_translation(self):
		word = makeWord("w", "Freund", "друг", translationsAlso=("товариш",))
		self.assertTrue(answers.checkTranslation("Товариш", word).right)
		self.assertTrue(answers.checkTranslation("друг, товариш", word).right)
		self.assertEqual(answers.checkTranslation("товарш", word).expected, "товариш")
		self.assertEqual(answers.checkTranslation("стіл", word).expected, "друг")


class TestVerbs(unittest.TestCase):
	EINSTEIGEN = makeWord(
		"einsteigen",
		"einsteigen",
		"сідати",
		forms={"present3": "steigt ein", "preterite": "stieg ein", "participle": "eingestiegen", "auxiliary": "sein"},
	)
	FAHREN = makeWord(
		"fahren",
		"fahren",
		"їхати",
		forms={"present3": "fährt", "preterite": "fuhr", "participle": "gefahren", "auxiliary": "sein"},
	)

	def wrongParts(self, answer, word):
		"""The names of the parts that are wrong, None if the answer is right."""
		match, parts = answers.checkVerbForms(answer, conjugation.getPrincipalParts(word), "right")
		return None if match.right else [part.part.name for part in parts if not part.match.right]

	def test_right_forms(self):
		for answer in (
			"geht, ging, ist gegangen", "geht ging ist gegangen", "geht, ging, gegangen", "geht ging gegangen", "geht,ging,gegangen,",
			"er geht, er ging, er ist gegangen", "Geht, ging; ist gegangen.", "geht ging, ist gegangen", "geht, ging ist, gegangen",
		):
			self.assertIsNone(self.wrongParts(answer, GEHEN), answer)
		for answer in ("steigt ein, stieg ein, ist eingestiegen", "steigt ein stieg ein eingestiegen"):
			self.assertIsNone(self.wrongParts(answer, self.EINSTEIGEN), answer)
		self.assertIsNone(self.wrongParts("faehrt fuhr gefahren", self.FAHREN))

	def test_wrong_forms(self):
		for answer, expected in (
			("geht, gehte, ist gegangen", ["PRETERITE"]),
			("geht gingt gegangen", ["PRETERITE"]),
			("geht, ging, hat gegangen", ["AUXILIARY"]),
			("geht ging hat gegangen", ["AUXILIARY"]),
			("geht, , ist gegangen", ["PRETERITE"]),
			("geht, ist gegangen", ["PRETERITE"]),
			("geht ist gegangen", ["PRETERITE"]),
			("geht, ist, gegangen", ["PRETERITE"]),
			("geht hat gegangen", ["PRETERITE", "AUXILIARY"]),
			# The commas tell which form is meant
			("ging, , ist gegangen", ["PRESENT", "PRETERITE"]),
			("geht, ging", ["PARTICIPLE"]),
			("geht, ging, ist gegangt", ["PARTICIPLE"]),
			("ging, geht, gegangen", ["PRESENT", "PRETERITE"]),
			("", []),
			("щось інше", []),
			("geht " * 200, []),
		):
			self.assertEqual(self.wrongParts(answer, GEHEN), expected, answer)
		for answer, expected in (
			("steigt, stieg ein, ist eingestiegen", ["PRESENT"]),
			("steigt ein stieg eingestiegen", ["PRETERITE"]),
			("steigt ein, ist eingestiegen", ["PRETERITE"]),
			("steigt ein hat eingestiegen", ["PRETERITE", "AUXILIARY"]),
			("einsteigt, stieg ein, eingestiegen", ["PRESENT"]),
		):
			self.assertEqual(self.wrongParts(answer, self.EINSTEIGEN), expected, answer)
		self.assertEqual(self.wrongParts("fahrt, fuhr, ist gefahren", self.FAHREN), ["PRESENT"])

	def test_skipped_preterite_is_missing(self):
		"""The auxiliary verb must not be taken for the preterite."""
		for wordSet in module("wordsets").loadWordSets(WORDS_DIR)[0]:
			for word in exercises.VERB_FORMS.getWords(wordSet.words):
				if word.de in ("haben", "sein"):
					# Their present or preterite looks like the auxiliary verb
					continue
				right = {"haben": "hat", "sein": "ist"}[word.forms["auxiliary"]]
				for auxiliary in ("hat", "ist"):
					for separator in (" ", ", "):
						answer = f"{word.forms['present3']}{separator}{auxiliary} {word.forms['participle']}"
						_match, parts = answers.checkVerbForms(answer, conjugation.getPrincipalParts(word), "right")
						self.assertEqual([part.typed for part in parts][1:3], ["", auxiliary], answer)
						self.assertEqual(parts[2].match.right, auxiliary == right)

	def test_wrong_pronoun_is_a_mistake_of_its_own(self):
		Tense = conjugation.Tense
		for tense, person, answer, expected in (
			(Tense.PRETERITE, 1, "er gingst", [("PRONOUN", "er", "du")]),
			(Tense.PRETERITE, 5, "wir gingen", [("PRONOUN", "wir", "sie/Sie")]),
			(Tense.PRETERITE, 2, "ihr ging", [("PRONOUN", "ihr", "er/sie/es")]),
			(Tense.PERFECT, 1, "er bist gegangen", [("PRONOUN", "er", "du")]),
			(Tense.PERFECT, 1, "er ist gegangen", [("PRONOUN", "er", "du"), ("AUXILIARY", "ist", "bist")]),
			(Tense.PRETERITE, 1, "er wohnte", [("PRONOUN", "er", "du")]),
			(Tense.PRETERITE, 1, "du gingst", []),
		):
			match, parts = answers.checkConjugation(answer, conjugation.conjugate(GEHEN, tense, person), person, "right")
			wrong = [(item.part.name, item.typed, item.match.expected) for item in parts if not item.match.right]
			self.assertEqual((match.right, wrong), (not expected, expected), answer)

	def test_every_bundled_verb(self):
		for wordSet in module("wordsets").loadWordSets(WORDS_DIR)[0]:
			for exercise in (
				exercises.CONJUGATION_PRESENT, exercises.CONJUGATION_FUTURE, exercises.CONJUGATION_PERFECT,
				exercises.CONJUGATION_PRETERITE, exercises.VERB_FORMS,
			):
				for question in exercise.ask(wordSet.id, wordSet.words):
					for answer in (question.answer, question.fullAnswer):
						session = module("session").Session([question], module("repetition").Progress())
						self.assertTrue(session.check(answer).right, answer)

	def test_conjugation(self):
		Tense = conjugation.Tense
		for tense, person, answer, isRight in (
			(Tense.PRESENT, 0, "gehe", True), (Tense.PRESENT, 0, "ich gehe", True), (Tense.PRESENT, 0, "geht", False),
			(Tense.PRETERITE, 1, "gingst", True), (Tense.PRETERITE, 1, "Du gingst", True), (Tense.PRETERITE, 1, "er gingst", False),
			(Tense.PRETERITE, 2, "es ging", True), (Tense.PRETERITE, 2, "er/sie/es ging", True), (Tense.PRETERITE, 2, "ihr ging", False),
			(Tense.PERFECT, 3, "wir sind gegangen", True), (Tense.PERFECT, 3, "gegangen", False), (Tense.PERFECT, 3, "haben gegangen", False),
			(Tense.PERFECT, 5, "Sie sind gegangen", True), (Tense.FUTURE, 4, "ihr werdet gehen", True), (Tense.FUTURE, 4, "gehen werdet", False),
			(Tense.FUTURE, 4, "", False), (Tense.FUTURE, 4, "ihr", False),
		):
			parts = conjugation.conjugate(GEHEN, tense, person)
			self.assertEqual(answers.checkConjugation(answer, parts, person, "right")[0].right, isRight, (tense, person, answer))
