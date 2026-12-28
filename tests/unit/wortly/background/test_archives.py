# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The archives with recordings: which are needed and how they are unpacked. The network is never used."""

import hashlib
import io
import json
import zipfile
from pathlib import Path
from unittest.mock import patch

from wortlySupport import module
from wortlySupport.case import AddonTestCase

archives, releases = module("archives"), module("releases")


def makeZip(setId="a1/arzt", files=None, **changes):
	description = {"format": 1, "set": setId, "files": {}, **changes}
	content = {"audio.json": json.dumps(description), "arzt.word.female.wav": "sound"} if files is None else files
	buffer = io.BytesIO()
	with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
		for name, text in content.items():
			archive.writestr(name, text)
	return buffer.getvalue()


class TestArchives(AddonTestCase):
	def setUp(self):
		super().setUp()
		self.target = self.folder / "wortly/audio"
		self.contents = {}
		self.enterContext(patch.object(archives, "downloadArchive", self.download))

	def download(self, archive, version, isCancelled):
		data = self.contents[archive.setId]
		if isinstance(data, Exception):
			raise data
		return data

	def publish(self, setId="a1/arzt", data=None):
		data = makeZip(setId) if data is None else data
		self.contents[setId] = data
		digest = hashlib.sha256(data).hexdigest() if isinstance(data, bytes) else "x"
		return releases.RecordingsArchive(setId, "https://github.com/x", 5, digest)

	def install(self, *items, isCancelled=False):
		archives.downloadAll(self.target, items, "0.1.0", lambda: isCancelled)

	def select(self, *items, setIds=("a1/arzt", "verben/a")):
		return [item.setId for item in archives.selectOutdated(self.target, items, setIds)]

	def files(self):
		return sorted(file.relative_to(self.target).as_posix() for file in self.target.rglob("*") if file.is_file())

	def test_install_and_replace(self):
		first, other = self.publish(), self.publish("verben/a")
		self.assertEqual(self.select(first, other, self.publish("a2/new")), ["a1/arzt", "verben/a"])
		self.install(first, other)
		self.assertEqual(self.select(first, other), [])
		self.assertEqual(
			self.files(),
			[f"{setId}/{name}" for setId in ("a1/arzt", "verben/a") for name in ("archive.json", "arzt.word.female.wav", "audio.json")],
		)
		description = json.dumps({"format": 1, "set": "a1/arzt", "files": {}})
		changed = self.publish(data=makeZip(files={"audio.json": description, "new.wav": "x"}))
		self.assertEqual(self.select(changed, other), ["a1/arzt"])
		self.install(changed)
		self.assertEqual(self.files()[:3], ["a1/arzt/archive.json", "a1/arzt/audio.json", "a1/arzt/new.wav"])
		self.assertFalse((self.target / ".tmp").exists())

	def test_files_of_the_user_are_never_changed(self):
		folder = self.target / "a1/arzt"
		folder.mkdir(parents=True)
		archive = self.publish()
		self.assertEqual(self.select(archive), ["a1/arzt"])
		(folder / "my.wav").write_bytes(b"x")
		self.assertEqual(self.select(archive), [])

	def test_damaged_origin(self):
		archive = self.publish()
		self.install(archive)
		for text in (b"", b"[]", b"{}", b"\xff", b"[" * 100000):
			(self.target / "a1/arzt/archive.json").write_bytes(text)
			self.assertEqual(self.select(archive), ["a1/arzt"], text[:10])

	def test_wrong_archives(self):
		good = json.dumps({"format": 1, "set": "a1/arzt", "files": {}})
		self.install(self.publish())
		before = self.files()
		for data in (
			b"", b"not a zip", makeZip()[:-30], makeZip("a1/other"), makeZip(format=2), makeZip(files={}),
			makeZip(files={"audio.json": "[]"}), makeZip(files={"audio.json": "{"}),
			*(makeZip(files={"audio.json": good, name: "x"}) for name in ("../x.wav", "/x.wav", "C:/x.wav", "a/b.wav", "x.exe", "a/")),
		):
			with self.assertRaises(releases.UpdateError):
				self.install(self.publish(data=data))
			self.assertEqual(self.files(), before)
		self.assertEqual([path.name for path in self.folder.iterdir()], ["wortly"])
		for limit in ("_MAX_FILES", "_MAX_UNPACKED"):
			with patch.object(archives, limit, 1), self.assertRaisesRegex(releases.UpdateError, "too large"):
				self.install(self.publish())

	def test_one_wrong_archive_does_not_stop_the_others(self):
		wrong, good = self.publish(data=b"x"), self.publish("verben/a")
		with self.assertRaises(releases.UpdateError):
			self.install(wrong, good)
		self.assertEqual(self.select(wrong, good), ["a1/arzt"])

	def test_no_connection_stops_everything(self):
		failed, good = self.publish(data=OSError("no connection")), self.publish("verben/a")
		with self.assertRaises(OSError):
			self.install(failed, good)
		self.assertFalse(self.target.exists())

	def test_cancelled(self):
		with self.assertRaises(releases.UpdateError):
			self.install(self.publish(), isCancelled=True)
		self.assertFalse(self.target.exists())

	def test_old_recordings_return_if_the_new_ones_can_not_be_moved(self):
		self.install(self.publish())
		rename = Path.rename

		def refuse(path, target):
			if path.name == "new":
				raise PermissionError("used by another process")
			return rename(path, target)

		before = self.files()
		with patch.object(Path, "rename", refuse), self.assertRaises(PermissionError):
			self.install(self.publish(data=makeZip(version=2)))
		self.assertEqual(self.files(), before)
