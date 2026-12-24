# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The statistics of learning."""

import json
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

from wortlySupport import module
from wortlySupport.case import ARZT, FIEBER, GEHEN, HELFEN, TODAY, AddonTestCase, makeWord

overview, repetition = module("overview"), module("repetition")
Card, Skill = repetition.Card, repetition.Skill
WordSet = module("wordsets").WordSet


def makeSet(setId, *words):
	return WordSet(id=setId, version=1, level="A1", title={"uk": setId}, words=words)


SETS = (makeSet("a", ARZT, FIEBER, GEHEN), makeSet("b", replace(GEHEN, id="gehen2"), HELFEN))


def line(word="arzt", days=0, right=True, skill="uk2de", exercise=None, setId="a", time="10:00:00"):
	"""A line of the history written the given number of days ago."""
	return json.dumps(
     {
      "time": f"{TODAY - timedelta(days=days)}T{time}+01:00", "set": setId, "word": word, "skill": skill,
      "exercise": exercise or skill, "right": right, "hinted": False, "box": 1, "answer": "відповідь",
     }, ensure_ascii=False,
 )


class HistoryTestCase(AddonTestCase):
	def setUp(self):
		super().setUp()
		self.progress = repetition.Progress()
		self.file = self.folder / "history.jsonl"

	def write(self, *lines):
		self.file.write_bytes(b"".join((item.encode() if isinstance(item, str) else item) + b"\n" for item in lines))

	def read(self, days=30):
		return list(overview.readHistory(self.file, TODAY - timedelta(days=days - 1)))

	def create(self):
		return overview.Overview.create(self.progress, SETS, self.read(), TODAY)


class TestReading(HistoryTestCase):
	def test_missing_and_empty_file(self):
		self.assertEqual(self.read(), [])
		self.write()
		self.assertEqual(self.read(), [])

	def test_lines_across_blocks(self):
		words = [f"w{number}" for number in range(100)]
		self.write(*(line(word) for word in words))
		for size in (200, 211, 1000, 1 << 18):
			with patch.object(overview, "BLOCK_SIZE", size):
				self.assertEqual([record.wordId for record in self.read()], words[::-1], size)

	def test_damaged_lines_are_skipped(self):
		wrong = (
			b"{", b"\xff\xfe\x00", b"", b"[]", b"null", b"[" * 100000, b"\x00" * 600000, b'{"time": 5}', line(days=0)[:-9],
			line().replace("2026-", "x"), line().replace("true", "1"), line().replace('"a"', "7"), "9" * 5000,
		)
		self.write(line("first"), *wrong, line("last"))
		self.assertEqual([record.wordId for record in self.read()], ["last", "first"])
		# The last line was not written to the end
		self.file.write_bytes(self.file.read_bytes() + line("cut").encode()[:40])
		self.assertEqual([record.wordId for record in self.read()], ["last", "first"])

	def test_only_the_recent_part_is_parsed(self):
		self.write(*(line(days=400) for _number in range(20000)), *(line(days=2) for _number in range(10)))
		with patch.object(overview, "_parse", side_effect=overview._parse) as parse:
			self.assertEqual(len(self.read()), 10)
		self.assertLess(parse.call_count, 5000)

	def test_very_long_history_is_limited(self):
		self.write(*(line() for _number in range(5000)))
		with patch.object(overview, "MAX_HISTORY_SIZE", 100000), patch.object(overview, "BLOCK_SIZE", 30000):
			count = len(self.read())
		self.assertAlmostEqual(count, 100000 / len(line().encode() + b"\n"), delta=2)


class TestOverview(HistoryTestCase):
	def test_words(self):
		def add(setId, wordId, skill, box, days=1):
			self.progress.cards[setId, wordId, Skill(skill)] = Card(box, TODAY, TODAY - timedelta(days=days))

		add("a", "arzt", "uk2de", 4)
		add("a", "gehen", "uk2de", 5, days=9)
		add("b", "gehen2", "uk2de", 1)
		add("removed", "x", "uk2de", 5)
		# Outside of the path of the word, but started
		add("a", "fieber", "wordByEar", 1)
		# Still a new word
		add("b", "helfen", "present1", 5)
		result = self.create()
		# The latest answer about "gehen" was in the other set
		self.assertEqual(result.words, overview.WordCount(4, 3, 1))
		self.assertEqual([count for _wordSet, count in result.sets], [overview.WordCount(3, 3, 2), overview.WordCount(2, 1, 0)])

	def test_answers(self):
		article = {"exercise": "articleByEar", "time": "11:00:00"}
		self.write(
			line(days=7), line(days=6, right=False), line(days=1), line(), line(right=False),
			# One answer with two skills
			line(skill="article", right=False, **article), line(skill="dictation", **article),
			# The clock was wrong
			line(days=-3),
		)
		result = self.create()
		self.assertEqual((result.today, result.week), (overview.Answers(3, 1), overview.Answers(5, 2)))
		self.assertEqual(result.week.percentage, 40)

	def test_hardest_words(self):
		self.write(
			line("fieber", days=40, right=False), *[line("arzt", days=20, right=False)] * 3,
			*[line("gehen", skill="preterite2", exercise="conjugationPreterite", right=False)] * 2, line("gehen2", setId="b", right=False),
			line("gehen", skill="verbForms", right=False), line("helfen", setId="b"), line("removed", right=False),
			line("fieber", exercise="future", right=False),
		)
		(first, firstCount), (second, secondCount) = self.create().hardest
		self.assertEqual((first.fullAnswer, firstCount), ("du gingst", 4))
		self.assertEqual((second.word, second.setId, second.exercise.value, secondCount), (ARZT, "a", "uk2de", 3))

	def test_number_of_hard_words_is_limited(self):
		words = [makeWord(f"w{number}", f"Wort{number}", "слово") for number in range(30)]
		self.write(*(line(word.id, right=False) for word in words))
		result = overview.Overview.create(self.progress, [makeSet("a", *words)], self.read(), TODAY)
		self.assertEqual(len(result.hardest), 20)
