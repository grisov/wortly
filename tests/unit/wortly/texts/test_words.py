# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The description of a word in the window with the words of a set."""

import unittest
from datetime import timedelta

from wortlySupport import module
from wortlySupport.case import GEHEN, TODAY, Synonym, makeWord

words, repetition = module("texts.words"), module("repetition")
Card = repetition.Card


class TestDescription(unittest.TestCase):
	def test_noun(self):
		word = makeWord(
			"b", "Balkon", "балкон", "тераса", article=("der",), plural="Balkone", pluralAlso=("Balkons",), translationsAlso=("лоджія",),
			hint="у домі", deAlso=(Synonym("Loggia", ("die",)),), example={"de": "Der Balkon ist groß.", "translation": "Балкон великий."},
		)
		self.assertEqual(
      words.describeWord(word).split("\n"), [
       "der Balkon", "Plural: die Balkone / die Balkons", "Translation: балкон, тераса", "Also accepted: лоджія",
       "Note: у домі", "Synonyms: die Loggia", "Example: Der Balkon ist groß. - Балкон великий.",
      ],
  )

	def test_title(self):
		word = makeWord("k", "kennen", "знати", "бути знайомим", hint="людину")
		self.assertEqual(words.getWordTitle(word), "kennen - знати (людину)")
		self.assertEqual(words.getWordTitle(makeWord("n", "neu", "новий")), "neu - новий")

	def test_forms(self):
		milch = makeWord("m", "Milch", "молоко", article=("die",))
		eltern = makeWord("e", "Eltern", "батьки", article=("die",), plural="Eltern", pluralOnly=True)
		for word, line in (
			(GEHEN, "Three forms: geht, ging, ist gegangen"), (milch, "No plural"), (eltern, "Used only in the plural"),
			(makeWord("n", "neu", "новий"), "Translation: новий"),
		):
			self.assertEqual(words.describeWord(word).split("\n")[1], line)

	def test_progress(self):
		progress = repetition.Progress()

		def describe(word):
			return words.describeProgress(progress, "s", word, TODAY).split("\n")

		self.assertEqual(describe(GEHEN), ["Progress: not started yet"])
		for skill, box, days in (("uk2de", 4, 12), ("verbForms", 0, -3), ("preterite1", 2, 1), ("preterite3", 1, 5)):
			progress.cards["s", "gehen", skill] = Card(box, TODAY + timedelta(days=days), TODAY)
		self.assertEqual(
      describe(GEHEN), [
       "Progress:",
       "Translation into German: level 4 of 8, repeat in 12 days",
       "Conjugation of verbs, preterite (Präteritum), persons 2 of 6: level 1 of 8, repeat in 1 day",
       "Three forms of verbs: level 0 of 8, repeat today",
      ],
  )
		word = makeWord("w", "Arzt", "лікар", article=("der",))
		for skill, box in (("article", 1), ("dictation", 3)):
			progress.cards["s", "w", skill] = Card(box, TODAY, TODAY)
		self.assertEqual(describe(word), ["Progress:", "Nouns with the article: level 1 of 8, repeat today"])
