# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The tool that publishes the recordings. GitHub is never used."""

import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from unittest.mock import patch

from wortlySupport import module
from wortlySupport.case import AddonTestCase

ROOT = Path(__file__).parents[3]
spec = importlib.util.spec_from_file_location("publish_recordings", ROOT / "tools/publish_recordings.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)
archives, releases = module("archives"), module("releases")


class TestPublish(AddonTestCase):
	def setUp(self):
		super().setUp()
		self.source = self.folder / "words"
		self.addSet("a1/arzt")
		self.addSet("a2/new_level", kind="professional", author="Somebody", license="CC BY-SA 4.0", licenseUrl="https://x.org", changes="trimmed")
		self.commands = []
		# The files of the release
		self.published = None
		self.enterContext(patch.object(tool, "runGh", self.runGh))

	def addSet(self, setId, **changes):
		folder = self.source / setId
		folder.mkdir(parents=True)
		(folder / "x.mp3").write_bytes(b"sound")
		(folder / "unused.mp3").write_bytes(b"sound")
		item = {"file": "x.mp3", "kind": "generated", **changes}
		data = {"format": 1, "set": setId, "files": {"x": {"word": [item]}}}
		(folder / "audio.json").write_text(json.dumps(data), encoding="utf-8")

	def runGh(self, *arguments):
		if arguments[0] == "api":
			if self.published is None:
				raise tool.PublishError("gh api: Not Found (HTTP 404)")
			return json.dumps({"assets": [{"name": name, "digest": digest} for name, digest in self.published.items()]})
		self.commands.append(arguments)
		self.published = self.published or {}
		for path in map(Path, arguments):
			if path.suffix == ".zip":
				self.published[path.name] = f"sha256:{hashlib.sha256(path.read_bytes()).hexdigest()}"
		return ""

	def run_(self, *arguments):
		output = io.StringIO()
		with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
			code = tool.main(["--folder", str(self.source), *arguments])
		return code, output.getvalue()

	def test_nothing_is_sent_by_default(self):
		code, output = self.run_()
		self.assertEqual((code, self.commands), (0, []))
		self.assertIn("new: a2.new_level.mp3.zip", output)

	def test_publish_only_changes(self):
		self.assertEqual(self.run_("--publish")[0], 0)
		command, = self.commands
		self.assertEqual(command[:3], ("release", "create", "audio"))
		self.assertLessEqual({"--prerelease", "--latest=false"}, set(command))
		self.assertEqual(set(self.published), {"a1.arzt.mp3.zip", "a2.new_level.mp3.zip"})
		self.commands.clear()
		self.assertIn("to upload: 0", self.run_("--publish")[1])
		self.assertEqual([command[1] for command in self.commands], ["edit"])
		self.commands.clear()
		(self.source / "a1/arzt/x.mp3").write_bytes(b"better")
		self.addSet("b1/another")
		self.run_("--publish")
		self.assertEqual([Path(item).name for item in self.commands[0] if item.endswith(".zip")], ["a1.arzt.mp3.zip", "b1.another.mp3.zip"])

	def test_errors(self):
		(self.source / "a1/arzt/x.mp3").unlink()
		self.assertIn("does not exist", self.run_("--publish")[1])
		self.addSet("b1/x", kind="professional", author="Somebody")
		(self.source / "a1/arzt/x.mp3").write_bytes(b"x")
		self.assertIn("the author or the license", self.run_("--publish")[1])
		(self.source / "b1/x").rename(self.source / "b1/y")
		self.assertIn("the set is 'b1/x'", self.run_("--publish")[1])
		self.assertEqual(self.commands, [])

	def test_notes_have_the_authors_only_of_people(self):
		sets = tool.findSets(self.source)
		notes = tool.createNotes({"a1/arzt": sets["a1/arzt"]})
		self.assertIn("synthetic", notes)
		self.assertNotIn("icense", notes)
		notes = tool.createNotes(sets)
		self.assertIn("- `x.mp3`: Somebody, [CC BY-SA 4.0](https://x.org); trimmed", notes)

	def test_the_add_on_can_use_the_archives(self):
		for setId, description in tool.findSets(self.source).items():
			self.assertEqual(tool.getArchiveName(setId), releases.getArchiveName(setId))
			data = tool.createArchive(self.source / setId, description)
			self.assertEqual(data, tool.createArchive(self.source / setId, description))
			archive = releases.RecordingsArchive(setId, "", len(data), "x")
			with patch.object(archives, "downloadArchive", lambda *args: data):
				archives.downloadAll(self.folder / "audio", [archive], "0.1.0", lambda: False)
			files = {file.name for file in (self.folder / "audio" / setId).iterdir()}
			self.assertEqual(files, {"x.mp3", "audio.json", "archive.json"})
