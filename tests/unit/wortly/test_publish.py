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
		self.addSet("a2/new_level", kind="volunteer", author="Somebody", license="CC BY-SA 4.0", licenseUrl="https://x.org", changes="trimmed")
		self.commands = []
		# The files of the release and the workflow in the main branch on GitHub
		self.published = None
		self.workflow = 'tags: ["*", "!audio"]'
		self.enterContext(patch.object(tool, "runGh", self.runGh))

	def addSet(self, setId, **changes):
		folder = self.source / setId
		folder.mkdir(parents=True)
		(folder / "x.wav").write_bytes(b"sound")
		(folder / "unused.wav").write_bytes(b"sound")
		item = {"file": "x.wav", "kind": "generated", "author": "Model", "license": "synthetic", **changes}
		data = {"format": 1, "set": setId, "files": {"x": {"word": [item]}}}
		(folder / "audio.json").write_text(json.dumps(data), encoding="utf-8")

	def runGh(self, *arguments):
		if arguments[0] == "api":
			if "contents" in arguments[1]:
				return self.workflow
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
		self.assertIn("new: a2.new_level.zip", output)

	def test_publish_only_changes(self):
		self.assertEqual(self.run_("--publish")[0], 0)
		command, = self.commands
		self.assertEqual(command[:3], ("release", "create", "audio"))
		self.assertLessEqual({"--prerelease", "--latest=false"}, set(command))
		self.assertEqual(set(self.published), {"a1.arzt.zip", "a2.new_level.zip"})
		self.commands.clear()
		self.assertIn("to upload: 0", self.run_("--publish")[1])
		self.assertEqual([command[1] for command in self.commands], ["edit"])
		self.commands.clear()
		(self.source / "a1/arzt/x.wav").write_bytes(b"better")
		self.addSet("b1/another")
		self.run_("--publish")
		self.assertEqual([Path(item).name for item in self.commands[0] if item.endswith(".zip")], ["a1.arzt.zip", "b1.another.zip"])

	def test_workflow_must_ignore_the_tag(self):
		self.workflow = 'tags: ["*"]'
		code, output = self.run_("--publish")
		self.assertEqual((code, self.commands), (1, []))
		self.assertIn("First push", output)

	def test_repository_workflow_ignores_the_tag(self):
		self.assertIn("!audio", (ROOT / tool.WORKFLOW).read_text(encoding="utf-8"))

	def test_errors(self):
		(self.source / "a1/arzt/x.wav").unlink()
		self.assertIn("does not exist", self.run_("--publish")[1])
		self.addSet("b1/x", author="")
		(self.source / "a1/arzt/x.wav").write_bytes(b"x")
		self.assertIn("the author or the license", self.run_("--publish")[1])
		(self.source / "b1/x").rename(self.source / "b1/y")
		self.assertIn("the set is 'b1/x'", self.run_("--publish")[1])
		self.assertEqual(self.commands, [])

	def test_notes_have_the_authors(self):
		notes = tool.createNotes(tool.findSets(self.source))
		self.assertIn("- Model: synthetic.", notes)
		self.assertIn("- `x.wav`: Somebody, [CC BY-SA 4.0](https://x.org); trimmed", notes)

	def test_the_add_on_can_use_the_archives(self):
		for setId, description in tool.findSets(self.source).items():
			self.assertEqual(tool.getArchiveName(setId), releases.getArchiveName(setId))
			data = tool.createArchive(self.source / setId, description)
			self.assertEqual(data, tool.createArchive(self.source / setId, description))
			archive = releases.RecordingsArchive(setId, "", len(data), "x")
			with patch.object(archives, "downloadArchive", lambda *args: data):
				archives.downloadAll(self.folder / "audio", [archive], "0.1.0", lambda: False)
			files = {file.name for file in (self.folder / "audio" / setId).iterdir()}
			self.assertEqual(files, {"x.wav", "audio.json", "archive.json"})
