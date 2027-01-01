# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Saving of the progress and its failures."""

import json
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from wortlySupport import errors, module, state
from wortlySupport.case import ARZT, TODAY, AddonTestCase

storageModule, session = module("storage"), module("session")
Progress = module("repetition").Progress
KEY = ("s", "arzt", "uk2de")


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
		questions = module("exercises").ARTICLE_BY_EAR.ask("s", [ARZT])
		outcome = session.Session(questions, self.progress).check(answer)
		self.storage.addToHistory(outcome)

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


class TestBackups(AddonTestCase):
	def setUp(self):
		super().setUp()
		self.file = self.folder / "progress.json"
		self.storage = storageModule.Storage(self.folder)
		self.today = TODAY
		self.enterContext(patch.object(storageModule, "date", SimpleNamespace(today=lambda: self.today)))

	def train(self, *wordIds):
		"""Answer about the words and close the training."""
		progress = self.storage.load()
		for wordId in wordIds:
			progress.answer(("s", wordId, "uk2de"), True, False, self.today)
		self.storage.save(progress)
		self.storage.backUp()
		return progress.cards

	def copies(self):
		return sorted(file.name for file in (self.folder / "backups").glob("*"))

	def test_one_copy_a_day_and_seven_days(self):
		for day in range(9):
			self.train(f"a{day}")
			self.train(f"b{day}")
			self.today += timedelta(days=1)
		self.assertEqual(self.copies(), [f"progress-{TODAY + timedelta(days=day)}.json" for day in range(2, 9)])
		# Without new answers the older copies are not pushed out
		self.storage.backUp()
		self.assertEqual(len(self.copies()), 7)
		self.assertEqual((self.folder / "backups" / self.copies()[-1]).read_bytes(), self.file.read_bytes())

	def test_absent_file(self):
		cards = self.train("arzt")
		self.file.unlink()
		self.assertEqual(self.storage.load().cards, cards)
		self.assertTrue(self.file.exists())
		self.assertEqual((self.storage.takeRestoredDay(), self.storage.takeRestoredDay()), (TODAY.isoformat(), ""))

	def test_damaged_file_and_damaged_copy(self):
		cards = self.train("arzt")
		self.today += timedelta(days=1)
		self.train("kopf")
		(self.folder / "backups" / self.copies()[-1]).write_bytes(b"")
		self.file.write_bytes(b"{")
		self.assertEqual(self.storage.load().cards, cards)
		self.assertEqual(self.storage.takeRestoredDay(), TODAY.isoformat())
		self.assertEqual(len(list(self.folder.glob("progress.damaged-*.json"))), 1)

	def test_newer_cards_of_a_damaged_file_are_kept(self):
		self.train("arzt", "kopf")
		data = json.loads(self.file.read_bytes())
		data["cards"]["s"] = {"arzt": {"uk2de": {**data["cards"]["s"]["arzt"]["uk2de"], "box": 4}}, "kopf": {"uk2de": {}}}
		self.file.write_text(json.dumps(data), encoding="utf-8")
		self.assertEqual({key[1]: card.box for key, card in self.storage.load().cards.items()}, {"arzt": 4, "kopf": 1})

	def test_own_answers(self):
		self.train("arzt")
		answers = self.folder / "answers.json"
		answers.write_text(json.dumps({"format": 1, "answers": {"der Arzt": {"uk": ["медик"]}}}), encoding="utf-8")
		self.storage.backUp()
		answers.unlink()
		self.assertEqual(self.storage.loadOwnAnswers().toData(), {"der Arzt": {"uk": ["медик"]}})

	def test_damaged_or_forbidden_is_not_copied(self):
		self.storage.backUp()
		self.file.write_bytes(b"{")
		self.storage.backUp()
		state.canWrite = False
		self.storage.backUp()
		self.assertEqual(self.copies(), [])

	def test_failure_does_not_stop_the_training(self):
		self.train("arzt")
		self.today += timedelta(days=1)
		self.storage.save(Progress())
		with patch.object(Path, "replace", side_effect=PermissionError):
			self.storage.backUp()
		self.assertEqual(len(errors), 1)


class TestTransfer(AddonTestCase):
	"""The progress of two computers."""

	def setUp(self):
		super().setUp()
		self.first, self.second = (storageModule.Storage(self.folder / name) for name in ("first", "second"))
		self.file = self.folder / "wortly.json"

	def learn(self, storage, key, day, right=True):
		progress = storage.load()
		progress.answer(key, right, False, day)
		storage.save(progress)

	def writeHistory(self, storage, *times):
		lines = [
			json.dumps({"time": time, "set": "s", "word": "arzt", "exercise": "uk2de", "skill": "uk2de", "right": True, "answer": "Ärzte"}, ensure_ascii=False)
			for time in times
		]
		storage.historyFile.parent.mkdir(exist_ok=True)
		storage.historyFile.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
		return lines

	def transfer(self, source, target):
		source.exportAll(self.file)
		return target.importAll(self.file)

	def test_later_results_are_kept(self):
		other = ("s", "kopf", "uk2de")
		self.learn(self.first, KEY, TODAY)
		self.learn(self.first, other, TODAY)
		self.learn(self.second, KEY, TODAY + timedelta(days=1), right=False)
		self.assertEqual(self.transfer(self.first, self.second), (1, 0, True))
		cards = self.second.load().cards
		self.assertEqual(cards[other], self.first.load().cards[other])
		self.assertEqual(cards[KEY].last, TODAY + timedelta(days=1))
		self.assertEqual(self.transfer(self.second, self.first), (1, 0, True))
		self.assertEqual(self.first.load().cards, cards)
		self.assertEqual(self.transfer(self.second, self.first), (0, 0, True))

	def test_later_result_of_the_same_day_is_kept(self):
		self.learn(self.first, KEY, TODAY, right=False)
		self.learn(self.second, KEY, TODAY)
		self.writeHistory(self.first, f"{TODAY}T10:00:00+02:00")
		# 11:30 in the time zone of the first computer
		self.writeHistory(self.second, f"{TODAY}T10:30:00+01:00")
		later = self.second.load().cards
		self.assertEqual(self.transfer(self.first, self.second), (0, 0, True))
		self.assertEqual(self.second.load().cards, later)
		self.assertEqual(self.transfer(self.second, self.first), (1, 0, True))
		self.assertEqual(self.first.load().cards, later)

	def test_import_is_repeated_after_a_failure(self):
		self.learn(self.first, KEY, TODAY, right=False)
		self.learn(self.second, KEY, TODAY)
		self.writeHistory(self.first, f"{TODAY}T10:00:00+02:00")
		self.writeHistory(self.second, f"{TODAY}T12:00:00+02:00")
		self.second.exportAll(self.file)
		write = self.first._write
		for name in ("progress.json", "history.jsonl"):

			def fail(file, text, name=name):
				if file.name == name and file.parent.name == "first":
					raise OSError("disk full")
				write(file, text)

			with patch.object(storageModule.Storage, "_write", staticmethod(fail)), self.assertRaises(OSError):
				self.first.importAll(self.file)
		errors.clear()
		self.assertEqual(self.first.importAll(self.file), (0, 0, True))
		self.assertEqual(self.first.load().cards, self.second.load().cards)
		self.assertEqual(len(self.first.historyFile.read_text(encoding="utf-8").splitlines()), 2)

	def test_damaged_lines_of_the_history(self):
		[good] = self.writeHistory(self.first, "2026-12-01T10:00:00+02:00")
		with self.first.historyFile.open("a", encoding="utf-8") as file:
			file.write('{"time": \n')
		self.assertEqual(self.transfer(self.first, self.second), (0, 0, True))
		self.assertEqual(self.second.historyFile.read_text(encoding="utf-8").splitlines(), [good])
		self.file.write_text(json.dumps({"format": 1, "cards": {}, "history": [good.replace("Ä", "\ud800")]}), encoding="utf-8")
		self.assertEqual(self.second.importAll(self.file), (0, 0, False))

	def test_answers_are_joined(self):
		for storage, texts in ((self.first, ["a", "b"]), (self.second, ["b", "c"])):
			storage.saveOwnAnswers(storageModule.OwnAnswers.fromData({"der Arzt": {"uk": texts}})[0])
		self.assertEqual(self.transfer(self.first, self.second), (0, 1, True))
		self.assertEqual(self.second.loadOwnAnswers().toData(), {"der Arzt": {"uk": ["b", "c", "a"]}})

	def test_history_is_in_the_order_of_time(self):
		old, new = self.writeHistory(self.first, "2026-12-01T10:00:00+02:00", "2026-12-03T10:00:00+02:00")
		# Later than 10:30 in the time zone of the first computer
		[middle] = self.writeHistory(self.second, "2026-12-01T09:30:00+01:00")
		self.transfer(self.first, self.second)
		self.transfer(self.first, self.second)
		self.assertEqual(self.second.historyFile.read_text(encoding="utf-8").splitlines(), [old, middle, new])

	def test_damaged_and_foreign_files(self):
		self.learn(self.second, KEY, TODAY)
		before = self.second.load().cards
		for content in (b"", b"[]", b"{", b'{"format": 2, "cards": {}}', b'{"format": 1}'):
			self.file.write_bytes(content)
			self.assertIsNone(self.second.importAll(self.file), content)
		self.file.write_text(json.dumps({"format": 1, "cards": {"s": {"kopf": {"new": {}}}}, "history": ["x", 1]}), encoding="utf-8")
		self.assertEqual(self.second.importAll(self.file), (0, 0, False))
		self.assertEqual(self.second.load().cards, before)
		self.assertFalse(self.second.historyFile.exists())

	def test_file_with_the_progress_only(self):
		self.learn(self.first, KEY, TODAY)
		self.assertEqual(self.second.importAll(self.folder / "first" / "progress.json"), (1, 0, True))

	def test_failures(self):
		self.learn(self.first, KEY, TODAY)
		self.first.exportAll(self.file)
		with patch.object(storageModule.os, "fsync", side_effect=OSError("disk full")), self.assertRaises(OSError):
			self.second.importAll(self.file)
		errors.clear()
		(self.folder / "first" / "progress.json").write_bytes(b"{")
		with patch.object(Path, "replace", side_effect=PermissionError), self.assertRaises(OSError):
			self.first.exportAll(self.file)
		errors.clear()
		with patch.object(storageModule, "shouldWriteToDisk", lambda: False), self.assertRaises(OSError):
			self.second.importAll(self.file)
