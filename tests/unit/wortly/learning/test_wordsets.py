# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The bundled word sets and the validation of word sets."""

import copy
import json
import shutil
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
		found = sorted(file.relative_to(WORDS_DIR).as_posix() for file in WORDS_DIR.glob("*/**/*.json") if "translations" not in file.parts)
		self.assertEqual(listed, found)
		self.assertEqual([entry["file"] for entry in index["sets"]], [entry["id"] + ".json" for entry in index["sets"]])

	def test_every_word_is_consistent(self):
		answers = module("answers")
		for wordSet in wordsets.loadWordSets(WORDS_DIR)[0]:
			for word in wordSet.words:
				with self.subTest(word=word.id):
					self.assertTrue(answers.checkGerman(word.full.split(",")[0], word)[0].right)
					self.assertTrue(word.type == "phrase" or word.isNoun == word.de[0].isupper())
					for synonym in word.deAlso:
						match, article = answers.checkGerman(synonym.full.split(",")[0], word)
						self.assertTrue(match.right and (article is None or article.right))
						self.assertEqual((match.expected, article is None), (synonym.de, not word.isNoun))
					# The holidays are used without an article
					self.assertTrue(word.article or not word.isNoun or word.de in ("Weihnachten", "Ostern", "Silvester"))
					texts = (word.de, word.plural or "", *word.translations, *word.translationsAlso, *word.pluralAlso)
					texts += tuple(item.de for item in word.deAlso)
					self.assertEqual([text for text in texts if text != text.strip()], [])
					self.assertNotRegex(" ".join((word.de, word.plural or "", *word.pluralAlso)), "[А-яіїєґ]")

	def test_translations_into_every_language(self):
		answers = module("answers")
		# The letters that these languages do not have
		foreignLetters = {"uk": "[ыэъёў—A-Za-z]", "be": "[ищъїєґ—A-Za-z]"}
		self.assertEqual(wordsets.findLanguages(WORDS_DIR), ["uk", "be"])
		base = wordsets.loadWordSets(WORDS_DIR)[0]
		for language in wordsets.findLanguages(WORDS_DIR):
			wordSets, errors = wordsets.loadWordSets(WORDS_DIR, language)
			self.assertEqual(errors, [])
			self.assertEqual([item.id for item in wordSets], [item.id for item in base])
			files = {item.relative_to(WORDS_DIR / "translations" / language).with_suffix("").as_posix() for item in (WORDS_DIR / "translations" / language).rglob("*.json")}
			self.assertEqual(files, set() if language == "uk" else {item.id for item in base})
			for wordSet, word in ((item, word) for item in wordSets for word in item.words):
				with self.subTest(language=language, set=wordSet.id, word=word.id):
					self.assertEqual((word.language, wordSet.language), (language, language))
					texts = (*word.translations, *word.translationsAlso, word.hint, word.example.get("translation", ""))
					self.assertNotRegex(" ".join(texts), foreignLetters[language])
					self.assertEqual([text for text in texts if text != text.strip()], [])
					translations = [answers.cleanTranslation(text) for text in (*word.translations, *word.translationsAlso)]
					self.assertEqual(len(set(translations)), len(translations), "repeated")
					for text in (*word.translations, *word.translationsAlso):
						self.assertTrue(answers.checkTranslation(text, word).right, text)

	def test_the_same_questions_are_clear(self):
		"""If a translation is the question about several German words, both have a hint or accept each other."""
		for language in wordsets.findLanguages(WORDS_DIR):
			questions = {}
			for word in (word for item in wordsets.loadWordSets(WORDS_DIR, language)[0] for word in item.words):
				questions.setdefault(word.translations[0], {})[word.full] = word
			for text, words in questions.items():
				for word in words.values():
					others = {other.de for other in words.values()} - {word.de}
					accepted = {synonym.de for synonym in word.deAlso}
					self.assertTrue(word.hint or others <= accepted, (language, text, word.de))

	def test_the_same_answers_are_clear(self):
		"""If different German words have a common shown translation, a clarification tells them apart."""
		for language in wordsets.findLanguages(WORDS_DIR):
			meanings = {}
			for word in (word for item in wordsets.loadWordSets(WORDS_DIR, language)[0] for word in item.words):
				for text in word.translations:
					meanings.setdefault(text, {}).setdefault(word.de, []).append(word)
			for text, words in meanings.items():
				unclear = [
					german
					for german, entries in words.items()
					if any(
						not word.hint and not set(words) - {german} <= {synonym.de for synonym in word.deAlso}
						for word in entries
					)
				]
				self.assertLessEqual(len(unclear), 1, (language, text, unclear))

	def test_grammar(self):
		for wordSet in wordsets.loadWordSets(WORDS_DIR)[0]:
			for word in wordSet.words:
				with self.subTest(set=wordSet.id, word=word.id):
					self.assertNotIn(word.plural, word.pluralAlso)
					self.assertEqual(len(set(word.pluralAlso)), len(word.pluralAlso))
					if word.type != "verb":
						continue
					self.assertIn(word.forms["auxiliary"], ("haben", "sein"))
					for tense, form in (("present", "present3"), ("preterite", "preterite")):
						if word.conjugation:
							self.assertEqual(len(word.conjugation[tense]), 6)
							self.assertEqual(word.conjugation[tense][2][0], word.forms[form])

	def test_digits_mean_the_same_as_the_translation(self):
		"""The numbers whose translation is not in words, e.g. "2 євро 50 центів" and "16:30"."""
		isSameNumber, count = module("learning.numbers").isSameNumber, 0
		for language in wordsets.findLanguages(WORDS_DIR):
			for word in (word for item in wordsets.loadWordSets(WORDS_DIR, language)[0] for word in item.words if word.number):
				self.assertTrue(isSameNumber(word.number, word.number), word.de)
				if word.translations[0][0].isdigit():
					count += 1
					self.assertTrue(isSameNumber(word.translations[0], word.number), (language, word.de))
		self.assertGreater(count, 50)

	def test_saved_progress_stays_valid(self):
		"""The ids are the keys of the saved progress, so the published ones never change."""
		ids = (
			"arzt aerztin praxis termin krankenhaus apotheke medikament tablette rezept schmerz fieber husten erkaeltung "
			"kopf bauch hals zahn versicherung helfen untersuchen brauchen warten krank gesund muede"
		)
		words = next(item.words for item in wordsets.loadWordSets(WORDS_DIR)[0] if item.id == "a1/arzt")
		self.assertEqual(set(ids.split()) - {word.id for word in words}, set())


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

	def test_optional_keys(self):
		persons = [["gehe"], ["gehst"], ["geht"], ["gehen"], ["geht"], ["gehen", "gehn"]]
		verb = {"id": "x", "type": "verb", "de": "gehen", "uk": ["йти"], "ukAlso": ["іти"]}
		verb |= {"forms": dict.fromkeys(wordsets.VERB_FORMS, "x"), "conjugation": {"present": persons, "preterite": persons}}
		eltern = {"id": "y", "type": "noun", "de": "Eltern", "article": ["die"], "plural": "Eltern", "pluralOnly": True}
		park = {"id": "z", "type": "noun", "de": "Park", "article": ["der"], "plural": "Parks", "pluralAlso": ["Parke"]}
		self.data["words"] = [verb, {**eltern, "uk": ["x"]}, {**park, "uk": ["x"]}]
		self.index["sets"][0]["words"] = 3
		wordSets, errors = self.load()
		self.assertEqual(errors, [])
		gehen, eltern, park = wordSets[0].words
		self.assertEqual((gehen.translationsAlso, gehen.conjugation["present"][5]), (("іти",), ("gehen", "gehn")))
		self.assertEqual((eltern.pluralOnly, park.pluralOnly, park.pluralAlso), (True, False, ("Parke",)))
		self.assertEqual((eltern.conjugation, eltern.translationsAlso), ({}, ()))

	def test_broken_conjugation(self):
		forms = dict.fromkeys(wordsets.VERB_FORMS, "x")
		persons = [["x"]] * 6
		for conjugation in (
			[],
			{"present": persons},
			{"present": persons, "preterite": persons[:5]},
			{"present": persons, "preterite": [*persons[:5], []]},
			{"present": persons, "preterite": [*persons[:5], "x"]},
			{"present": persons, "preterite": [*persons[:5], [1]]},
			{"present": persons, "preterite": {}},
		):
			data = copy.deepcopy(self.data)
			data["words"][0].update(type="verb", article=[], forms=forms, conjugation=conjugation)
			self.assertEqual(len(self.load(data)[1]), 1, conjugation)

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
			{"ukAlso": "лікарка"},
			{"ukAlso": [""]},
			{"pluralAlso": ["Ärzte"]},
			{"plural": "Ärzte", "pluralAlso": "x"},
			{"pluralOnly": 1},
			{"pluralOnly": True},
			{"pluralOnly": True, "plural": "Arzt"},
			{"number": 5},
			{"number": "3:5"},
			{"number": "zwei"},
			{"conjugation": {"present": [["x"]] * 6, "preterite": [["x"]] * 6}},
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


class TestTranslations(AddonTestCase):
	"""The files with the translations into other languages."""

	def setUp(self):
		super().setUp()
		self.wordSet = next(item for item in wordsets.loadWordSets(WORDS_DIR)[0] if item.id == "a1/arzt")
		self.data = json.loads((WORDS_DIR / "translations/be/a1/arzt.json").read_text(encoding="utf-8"))

	def test_translate(self):
		translated = wordsets.translateWordSet(self.wordSet, self.data, "be")
		self.assertEqual(translated.title, {**self.wordSet.title, "be": self.data["title"]})
		self.assertEqual([word.id for word in translated.words], [word.id for word in self.wordSet.words])
		word, original = translated.words[0], self.wordSet.words[0]
		self.assertEqual(word.translations, tuple(self.data["words"][word.id]["translations"]))
		self.assertEqual((word.full, word.example["de"]), (original.full, original.example["de"]))
		self.assertNotEqual(word.example["translation"], original.example["translation"])

	def test_broken_translations(self):
		def change(function):
			data = copy.deepcopy(self.data)
			function(data)
			return data

		for data in (
			[],
			change(lambda data: data.update(format=2)),
			change(lambda data: data.update(set="a1/amt_bank")),
			change(lambda data: data.update(language="pl")),
			change(lambda data: data.pop("title")),
			change(lambda data: data.update(words=[])),
			change(lambda data: data["words"].pop("arzt")),
			change(lambda data: data["words"].update(new=data["words"]["arzt"])),
			change(lambda data: data["words"]["arzt"].update(translations=[])),
			change(lambda data: data["words"]["arzt"].update(also=[1])),
			change(lambda data: data["words"]["arzt"].pop("example")),
		):
			with self.assertRaises(wordsets.WordSetError):
				wordsets.translateWordSet(self.wordSet, data, "be")

	def test_sets_without_translations_are_skipped(self):
		shutil.copytree(WORDS_DIR, self.folder / "words")
		(self.folder / "words/translations/be/a1/arzt.json").unlink()
		wordSets, errors = wordsets.loadWordSets(self.folder / "words", "be")
		self.assertEqual(len(errors), 1)
		self.assertNotIn("a1/arzt", [item.id for item in wordSets])
		self.assertEqual(wordsets.loadWordSets(self.folder / "words")[1], [])

	def test_languages(self):
		self.assertEqual(wordsets.findLanguages(self.folder), ["uk"])
		for name in ("pl", "be", "uk", "x1", "Backup"):
			(self.folder / "translations" / name).mkdir(parents=True)
		(self.folder / "translations/readme").touch()
		self.assertEqual(wordsets.findLanguages(self.folder), ["uk", "be", "pl"])
