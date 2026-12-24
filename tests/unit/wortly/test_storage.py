# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Saving of the progress and its failures."""

import json
from pathlib import Path
from unittest.mock import patch

from wortlySupport import errors, module, state
from wortlySupport.case import ARZT, TODAY, AddonTestCase

storageModule, session = module("storage"), module("session")
Progress, Skill = module("repetition").Progress, module("repetition").Skill
KEY = ("s", "arzt", Skill.UK_TO_DE)


class TestStorage(AddonTestCase):
	def setUp(self):
		super().setUp()
		self.data = self.folder / "wortly"
		self.file = self.data / "progress.json"
		self.storage = storageModule.Storage(self.data)
		self.progress = Progress()
		self.progress.answer(KEY, True, False, TODAY)

	def write(self, content):
		self.data.mkdir(exist_ok=True)
		self.file.write_bytes(content)

	def copies(self):
		return list(self.data.glob("progress.damaged-*.json"))

	def test_save_and_load(self):
		self.assertEqual(self.storage.load().cards, {})
		self.assertTrue(self.storage.save(self.progress))
		self.assertEqual(self.storage.load().cards, self.progress.cards)
		self.assertEqual([file.name for file in self.data.iterdir()], ["progress.json"])
		self.assertEqual(json.loads(self.file.read_text(encoding="utf-8"))["format"], 1)

	def test_damaged_file_is_kept(self):
		for content in (b"", b"{", b"\xff\xfe", b"[]", b'{"format": 2, "cards": {}}', b'{"format": 1}', b"[" * 100000):
			with self.subTest(content=content[:20]):
				self.write(content)
				self.assertEqual(self.storage.load().cards, {})
				self.assertFalse(self.file.exists())
				self.assertIn(content, [copy.read_bytes() for copy in self.copies()])
				self.assertTrue(self.storage.save(self.progress))
				self.file.unlink()

	def test_cards_of_a_damaged_file_are_recovered(self):
		cards = self.progress.toData()
		cards["s"]["kopf"] = {"uk2de": {"box": "x"}}
		self.write(json.dumps({"format": 1, "cards": cards}).encode())
		self.assertEqual(self.storage.load().cards, self.progress.cards)
		self.assertEqual(len(self.copies()), 1)
		self.assertEqual(self.storage.load().cards, self.progress.cards)
		self.assertEqual(len(self.copies()), 1)

	def test_unreadable_file_is_not_overwritten(self):
		self.write(b"{")
		with patch.object(Path, "read_bytes", side_effect=PermissionError):
			self.assertEqual(self.storage.load().cards, {})
		self.assertFalse(self.storage.save(self.progress))
		self.assertEqual(self.file.read_bytes(), b"{")

	def test_damaged_file_that_cannot_be_renamed_is_not_overwritten(self):
		self.write(b"{")
		with patch.object(Path, "replace", side_effect=PermissionError):
			self.storage.load()
		self.assertFalse(self.storage.save(self.progress))
		self.assertEqual(self.file.read_bytes(), b"{")

	def test_failed_save_keeps_the_previous_file(self):
		self.storage.save(self.progress)
		before = self.file.read_bytes()
		self.progress.answer(KEY, False, False, TODAY)
		with patch.object(storageModule.os, "fsync", side_effect=OSError("disk full")):
			self.assertFalse(self.storage.save(self.progress))
		with patch.object(Path, "replace", side_effect=PermissionError):
			self.assertFalse(self.storage.save(self.progress))
		self.assertEqual(self.file.read_bytes(), before)
		self.assertEqual(len(errors), 2)
		self.assertTrue(self.storage.save(self.progress))

	def test_nothing_is_written_when_nvda_does_not_allow_it(self):
		state.canWrite = False
		self.assertTrue(self.storage.save(self.progress))
		self.addAnswer("Arzt")
		self.assertFalse(self.data.exists())
		self.write(b"{")
		self.storage.load()
		self.assertEqual(self.copies(), [])
		self.assertEqual(self.file.read_bytes(), b"{")

	def addAnswer(self, answer):
		questions = module("exercises").Exercise.ARTICLE_BY_EAR.ask([ARZT])
		outcome = session.Session("s", questions, self.progress).check(answer)
		self.storage.addToHistory("s", outcome)

	def test_history_with_a_character_that_cannot_be_encoded(self):
		self.addAnswer("Arz\ud800t")
		self.assertEqual(len(errors), 1)
		self.addAnswer("Arzt")
		self.assertEqual(len((self.data / "history.jsonl").read_text(encoding="utf-8").splitlines()), 2)

	def test_history_has_a_line_for_each_skill(self):
		self.addAnswer("die Arzt")
		self.addAnswer("der Arzt")
		lines = (self.data / "history.jsonl").read_text(encoding="utf-8").splitlines()
		records = [json.loads(line) for line in lines]
		self.assertEqual(
			[(record["skill"], record["right"], record["box"]) for record in records],
			[("article", False, 0), ("dictation", True, 1), ("article", True, 1), ("dictation", True, 1)],
		)
		self.assertEqual(records[0]["answer"], "die Arzt")
		self.assertRegex(records[0]["time"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
