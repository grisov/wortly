# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The bundled word sets and the validation of word sets."""

import copy
import json
import unittest

from wortlySupport import WORDS_DIR, module
from wortlySupport.case import AddonTestCase

wordsets = module("wordsets")


class TestBundledWords(unittest.TestCase):
	def test_every_set_is_valid(self):
		wordSets, errors = wordsets.loadWordSets(WORDS_DIR)
		self.assertEqual(errors, [])
		self.assertTrue(wordSets)

	def test_the_index_lists_every_file(self):
		index = json.loads((WORDS_DIR / "index.json").read_text(encoding="utf-8"))
		listed = sorted(entry["file"] for entry in index["sets"])
		found = sorted(file.relative_to(WORDS_DIR).as_posix() for file in WORDS_DIR.glob("*/**/*.json"))
		self.assertEqual(listed, found)
		self.assertEqual([entry["file"] for entry in index["sets"]], [entry["id"] + ".json" for entry in index["sets"]])

	def test_every_word_is_consistent(self):
		answers = module("answers")
		for wordSet in wordsets.loadWordSets(WORDS_DIR)[0]:
			for word in wordSet.words:
				with self.subTest(word=word.id):
					self.assertTrue(answers.checkGerman(word.full.split(",")[0], word)[0].right)
					self.assertEqual(word.isNoun, word.de[0].isupper())
					for synonym in word.deAlso:
						match, article = answers.checkGerman(synonym.full.split(",")[0], word)
						self.assertTrue(match.right and (article is None or article.right))
						self.assertEqual((match.expected, article is None), (synonym.de, not word.isNoun))
					self.assertTrue(word.article or not word.isNoun)
					texts = (word.de, word.plural or "", *word.uk, *(item.de for item in word.deAlso))
					self.assertEqual([text for text in texts if text != text.strip()], [])
					self.assertFalse(any("ы" in text or "—" in text for text in word.uk))


class TestValidation(AddonTestCase):
	def setUp(self):
		super().setUp()
		word = {"id": "arzt", "type": "noun", "de": "Arzt", "article": ["der"], "plural": None, "uk": ["лікар"]}
		header = {"id": "a1/x", "version": 1, "level": "A1", "title": {"uk": "Х", "de": "X"}}
		self.data = {"format": 1, **header, "words": [word]}
		self.index = {"format": 1, "sets": [{**header, "file": "a1/x.json", "words": 1}]}

	def load(self, data=None, index=None):
		(self.folder / "a1").mkdir(exist_ok=True)
		(self.folder / "a1" / "x.json").write_text(json.dumps(data or self.data), encoding="utf-8")
		(self.folder / "index.json").write_text(json.dumps(index or self.index), encoding="utf-8")
		return wordsets.loadWordSets(self.folder)

	def test_valid_set(self):
		wordSets, errors = self.load()
		self.assertEqual((len(wordSets), errors), (1, []))
		self.assertEqual(wordSets[0].words[0].full, "der Arzt")

	def test_synonyms(self):
		word = self.data["words"][0]
		word["deAlso"] = [{"de": "Doktor", "article": ["der"]}]
		verb = {"id": "x", "type": "verb", "de": "brauchen", "uk": ["x"], "deAlso": [{"de": "benötigen"}]}
		verb["forms"] = dict.fromkeys(wordsets.VERB_FORMS, "haben")
		self.data["words"].append(verb)
		self.index["sets"][0]["words"] = 2
		wordSets, errors = self.load()
		self.assertEqual(errors, [])
		self.assertEqual([item.full for word in wordSets[0].words for item in word.deAlso], ["der Doktor", "benötigen"])

	def test_broken_words(self):
		for change in (
			{"id": "../x"},
			{"type": "thing"},
			{"de": ""},
			{"uk": []},
			{"uk": "лікар"},
			{"uk": [1]},
			{"article": ["den"]},
			{"article": ["der", "der"]},
			{"plural": 5},
			{"hint": 5},
			{"type": "verb", "article": []},
			{"type": "verb"},
			{"example": {"de": "x"}},
			{"deAlso": "Doktor"},
			{"deAlso": ["Doktor"]},
			{"deAlso": [{"article": ["der"]}]},
			{"deAlso": [{"de": "Doktor"}]},
			{"deAlso": [{"de": "Doktor", "article": []}]},
			{"deAlso": [{"de": "Doktor", "article": ["den"]}]},
			{"type": "verb", "article": [], "deAlso": [{"de": "Doktor", "article": ["der"]}]},
		):
			data = copy.deepcopy(self.data)
			data["words"][0].update(change)
			wordSets, errors = self.load(data)
			self.assertEqual((len(wordSets), len(errors)), (0, 1), change)

	def test_set_that_differs_from_the_index(self):
		for change in ({"version": 2}, {"id": "a1/y"}, {"format": 2}, {"words": []}, {"words": self.data["words"] * 2}):
			self.assertEqual(len(self.load({**self.data, **change})[1]), 1, change)

	def test_broken_set_does_not_affect_the_others(self):
		entry = self.index["sets"][0]
		index = {"format": 1, "sets": [{**entry, "file": "../x.json"}, {"id": 1}, 5, {**entry, "file": "no.json"}, entry]}
		wordSets, errors = self.load(index=index)
		self.assertEqual((len(wordSets), len(errors)), (1, 4))

	def test_missing_or_broken_index(self):
		self.assertEqual(len(wordsets.loadWordSets(self.folder)[1]), 1)
		(self.folder / "index.json").write_bytes(b"\xff{")
		self.assertEqual(len(wordsets.loadWordSets(self.folder)[1]), 1)
