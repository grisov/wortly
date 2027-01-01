# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The word sets written by the user as text files."""

from wortlySupport import module
from wortlySupport.case import AddonTestCase

ownsets, exercises = module("learning.ownsets"), module("exercises")
Flaw = ownsets.Flaw


def parse(*lines):
	wordSet, problems = ownsets.parseOwnSet("Сад", "\n".join(lines), "uk")
	return (wordSet.words if wordSet else ()), [(problem.line, problem.flaw) for problem in problems]


class TestOwnSets(AddonTestCase):
	def test_words(self):
		words, problems = parse(
			"# comment", "", "der Garten, die Gärten = сад; садок, город", "> Der Garten ist groß. = Сад великий.",
			"  Das  Schloss =замок (на дверях)", "schnell = швидко, швидкий", "Ja, bitte = Так, будь ласка",
			"die Eltern, die Eltern = батьки", "die meisten = більшість",
		)
		self.assertEqual(problems, [])
		garden, lock, fast, please, parents, most = words
		self.assertEqual((garden.id, garden.type, garden.de, garden.article), ("der Garten", "noun", "Garten", ("der",)))
		self.assertEqual((garden.plural, garden.translations, garden.language), ("Gärten", ("сад", "садок", "город"), "uk"))
		self.assertEqual(garden.example, {"de": "Der Garten ist groß.", "translation": "Сад великий."})
		self.assertEqual((lock.full, lock.translations, lock.hint, lock.plural), ("das Schloss", ("замок",), "на дверях", None))
		self.assertEqual((fast.type, fast.translations), ("other", ("швидко", "швидкий")))
		self.assertEqual((please.type, please.de, please.translations), ("phrase", "Ja, bitte", ("Так, будь ласка",)))
		self.assertTrue(parents.pluralOnly)
		self.assertEqual((most.type, most.de), ("phrase", "die meisten"))

	def test_clarifications(self):
		words, problems = parse("das Schloss = замок (на дверях, воротах); палац (будівля)", "gern = (а) (б)", "Das Wetter ist schön. = Погода гарна.")
		self.assertEqual(problems, [(2, Flaw.EMPTY_PART)])
		lock, weather = words
		self.assertEqual((lock.translations, lock.hint), (("замок", "палац (будівля)"), "на дверях, воротах"))
		for answer in ("замок", "палац"):
			self.assertTrue(exercises.DE_TO_UK.check(exercises.DE_TO_UK.ask("s", [lock])[0], answer).match.right)
		self.assertEqual((weather.type, weather.article), ("phrase", ()))

	def test_invisible_characters(self):
		words, _problems = parse("ab\u00adholen = \u200bзабирати")
		self.assertEqual((words[0].de, words[0].translations), ("abholen", ("забирати",)))

	def test_mistakes(self):
		words, problems = parse(
			"> Zu früh. = Зарано.", "der Baum", "= дерево", "der Baum =", "der Baum = (у лісі)", "der Baum, Bäume = дерево", "der Baum = дерево",
			"> Der Baum ist alt. = Дерево старе.", "> Noch einer. = Ще один.", "der Baum = дерево", "> Der Baum. = Дерево.", "x" * 500 + " = y",
		)
		self.assertEqual([word.id for word in words], ["der Baum"])
		self.assertEqual(
			problems,
			[
				(1, Flaw.EXTRA_EXAMPLE), (2, Flaw.NO_SEPARATOR), (3, Flaw.EMPTY_PART), (4, Flaw.EMPTY_PART), (5, Flaw.EMPTY_PART),
				(6, Flaw.WRONG_PLURAL), (9, Flaw.EXTRA_EXAMPLE), (10, Flaw.REPEATED), (11, Flaw.EXTRA_EXAMPLE), (12, Flaw.TOO_LONG),
			],
		)

	def test_exercises(self):
		words, _problems = parse("der Garten, die Gärten = сад", "> Der Garten ist groß. = Сад великий.", "gern = охоче", "Guten Tag = Добрий день")
		for exercise in exercises.EXERCISES:
			for question in exercise.ask("own/Сад", words):
				self.assertTrue(exercise.check(question, question.answer).match.right, (exercise.id, question.word.id))
				self.assertFalse(exercise.check(question, "x").match.right, (exercise.id, question.word.id))
		self.assertEqual([word.id for word in exercises.PLURAL.getWords(words)], ["der Garten"])
		self.assertEqual([word.id for word in exercises.SENTENCE_GAP.getWords(words)], ["der Garten"])

	def test_files(self):
		self.assertEqual(ownsets.loadOwnSets(self.folder / "absent", "uk"), ([], []))
		for name, encoding in (("Б", "utf-8"), ("а", "utf-8-sig"), ("в", "utf-16")):
			(self.folder / f"{name}.txt").write_text("gern = охоче", encoding=encoding)
		(self.folder / "г.txt").write_text("gern = охоче", encoding="cp1251")
		(self.folder / "ґ.txt").write_text("# comment", encoding="utf-8")
		(self.folder / "folder.txt").mkdir()
		(self.folder / "large.txt").write_bytes(b"#" * (ownsets.MAX_FILE_SIZE + 1))
		(self.folder / "notes.doc").write_text("gern = охоче", encoding="utf-8")
		wordSets, problems = ownsets.loadOwnSets(self.folder, "be")
		self.assertEqual([(item.id, item.title, item.language) for item in wordSets], [(f"own/{name}", {"be": name}, "be") for name in ("а", "Б", "в")])
		self.assertEqual({(problem.file, problem.flaw, problem.line) for problem in problems}, {("folder", Flaw.UNREADABLE, 0), ("large", Flaw.TOO_LARGE, 0), ("г", Flaw.UNREADABLE, 0)})
