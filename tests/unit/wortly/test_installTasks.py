# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""What is deleted together with the add-on."""

import importlib.util
import json
import os
import sys
import types
from unittest.mock import patch

from wortlySupport import ADDON_DIR, module, state
from wortlySupport.case import AddonTestCase

path = ADDON_DIR.parents[1] / "installTasks.py"
spec = importlib.util.spec_from_file_location("installTasks", path)
tasks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tasks)


class TestUninstall(AddonTestCase):
	def setUp(self):
		super().setUp()
		self.data = self.folder / "wortly"
		self.addSet("a1/arzt")
		self.addSet("verben/a")
		for name in ("progress.json", "history.jsonl", "updates.json", "recordings.json"):
			(self.data / name).write_text("{}")
		self.addon = self.folder / "addons/wortly"
		self.addon.mkdir(parents=True)
		handler = sys.modules["addonHandler"]
		self.enterContext(patch.object(handler, "getCodeAddon", lambda: types.SimpleNamespace(path=str(self.addon))))
		self.enterContext(patch.object(handler, "ADDON_PENDINGINSTALL_SUFFIX", ".pendingInstall", create=True))
		self.enterContext(patch.object(tasks, "WritePaths", types.SimpleNamespace(configDir=str(self.folder))))

	def addSet(self, setId, isDownloaded=True, name="x.wav"):
		folder = self.data / "audio" / setId
		folder.mkdir(parents=True)
		(folder / "x.wav").write_bytes(b"sound")
		(folder / "x.mp3").write_bytes(b"sound")
		data = {"format": 1, "set": setId, "files": {"x": {"word": [{"file": name}, {"file": "x.mp3"}]}}}
		(folder / "audio.json").write_text(json.dumps(data))
		if isDownloaded:
			(folder / "archive.json").write_text("{}")
		return folder

	def files(self):
		return {file.relative_to(self.data).as_posix() for file in self.data.rglob("*") if file.is_file()}

	PROGRESS = {"progress.json", "history.jsonl", "updates.json"}

	def test_only_the_progress_stays(self):
		tasks.onUninstall()
		self.assertEqual(self.files(), self.PROGRESS)
		self.assertFalse((self.data / "audio").exists())
		# Nothing to delete
		tasks.onUninstall()

	def test_installed_copy(self):
		"""The recordings are not in the configuration of NVDA, the add-on and the task know the same folder."""
		configuration = module("configuration")
		local = self.folder / "Local"
		(local / "wortly").mkdir(parents=True)
		(self.data / "audio").rename(local / "wortly/audio")
		state.isInstalled = True
		with (
			patch.dict(os.environ, {"LOCALAPPDATA": str(local)}),
			patch.object(configuration, "getDataFolder", lambda: self.data),
		):
			self.assertEqual(configuration.getRecordingsFolder(), local / "wortly/audio")
			self.assertEqual(tasks._getRecordingsFolder(self.data), local / "wortly/audio")
			tasks.onUninstall()
			self.assertEqual(list(local.iterdir()), [])
			self.assertEqual(self.files(), self.PROGRESS)
			for isInstalled, folder in ((False, str(local)), (True, "")):
				state.isInstalled = isInstalled
				os.environ["LOCALAPPDATA"] = folder
				configuration.getDefaultRecordingsFolder.cache_clear()
				self.assertEqual(configuration.getRecordingsFolder(), self.data / "audio")
				self.assertEqual(tasks._getRecordingsFolder(self.data), self.data / "audio")

	def test_update_deletes_nothing(self):
		before = self.files()
		(self.folder / "addons/wortly.pendingInstall").mkdir()
		tasks.onUninstall()
		self.assertEqual(self.files(), before)

	def test_files_of_the_user_stay(self):
		self.addSet("a1/mine", isDownloaded=False)
		(self.data / "audio/a1/arzt/my.wav").write_bytes(b"x")
		tasks.onUninstall()
		self.assertEqual(self.files(), self.PROGRESS | {"audio/a1/mine/x.wav", "audio/a1/mine/x.mp3", "audio/a1/mine/audio.json", "audio/a1/arzt/my.wav"})

	def test_wrong_descriptions(self):
		(self.data / "audio/a1/arzt/audio.json").write_text("[]")
		self.addSet("a1/evil", name="../../../progress.wav")
		(self.data / "progress.wav").write_bytes(b"x")
		tasks.onUninstall()
		self.assertIn("progress.wav", self.files())
		self.assertFalse((self.data / "audio/verben").exists())

	def test_names_are_the_same_as_in_the_add_on(self):
		names = tasks._ADDON_NAME, tasks._DESCRIPTION_FILE, tasks._ORIGIN_FILE, tasks._STATE_FILE
		self.assertEqual(
      names, (
       module("configuration").ADDON_NAME, module("recordings").DESCRIPTION_FILE,
       module("archives").ORIGIN_FILE, module("downloader").STATE_FILE,
      ),
  )
