# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The search for a newer version on GitHub. The network is never used: the answers are replaced."""

import hashlib
import io
import json
import unittest
import urllib.request
from email.message import Message
from unittest.mock import patch
from urllib.error import HTTPError

from wortlySupport import module

releases = module("releases")
PACKAGE = b"the package"
URL = "https://github.com/grisov/wortly/releases/download/0.2.0/wortly-0.2.0.nvda-addon"


def makeAsset(**changes):
	return {
		"name": "wortly-0.2.0.nvda-addon", "browser_download_url": URL, "size": len(PACKAGE),
		"digest": f"sha256:{hashlib.sha256(PACKAGE).hexdigest()}", **changes,
	}


def makeAnswer(tag="0.2.0", assets=None, body="News"):
	pot = {"name": "wortly.pot", "browser_download_url": URL, "size": 5}
	return {"tag_name": tag, "body": body, "assets": [pot, makeAsset()] if assets is None else assets}


class ReleasesTestCase(unittest.TestCase):
	def setUp(self):
		self.requests = []
		self.answer = b""
		self.enterContext(patch.object(releases, "_open", self.open))

	def open(self, url, version):
		self.requests.append((url, version))
		if isinstance(self.answer, Exception):
			raise self.answer
		return io.BufferedReader(io.BytesIO(self.answer))

	def find(self, data, current="0.1.0"):
		self.answer = data if isinstance(data, (bytes, Exception)) else json.dumps(data).encode()
		return releases.findUpdate(current, lambda: False)


class TestVersions(unittest.TestCase):
	def test_versions_are_compared_as_numbers(self):
		parse = releases.parseVersion
		self.assertGreater(parse("0.10.0"), parse("0.9.0"))
		self.assertGreater(parse("v0.2.0"), parse("0.1.9"))
		self.assertGreater(parse("1.0.1"), parse("1.0"))
		self.assertEqual(parse("1.0"), parse("1.0.0"))
		for text in ("", "v", "0.2.0-beta", "1.", ".1", "1.2.3.4.5", "release 1", "٣.١", "1.0\n", "9" * 5000):
			self.assertIsNone(parse(text), text[:20])


class TestFind(ReleasesTestCase):
	def test_newer_version(self):
		for tag in ("0.2.0", "v0.2.0"):
			release = self.find(makeAnswer(tag))
			self.assertEqual((release.version, release.notes, release.url, release.size), ("0.2.0", "News", URL, len(PACKAGE)))
			self.assertEqual(release.digest, hashlib.sha256(PACKAGE).hexdigest())
		self.assertEqual(self.requests[0], ("https://api.github.com/repos/grisov/wortly/releases/latest", "0.1.0"))
		self.assertIsNone(self.find(makeAnswer(assets=[makeAsset(digest=None)])).digest)
		self.assertEqual(self.find(makeAnswer(body=None)).notes, "")

	def test_nothing_to_offer(self):
		for tag in ("0.1.0", "0.1", "0.0.9", "latest", "0.2.0-beta"):
			self.assertIsNone(self.find(makeAnswer(tag)), tag)
		other = "https://github.com/other/wortly/releases/download/0.2.0/x.nvda-addon"
		for assets in (
			[], None, "x", [None, 5], [makeAsset(), makeAsset()], [makeAsset(name="wortly.zip")], [makeAsset(name=None)],
			[makeAsset(browser_download_url=other)], [makeAsset(browser_download_url=URL.replace("https", "http"))],
			[makeAsset(browser_download_url=URL.replace("github.com", "github.com.evil.org"))], [makeAsset(browser_download_url=7)],
			[makeAsset(browser_download_url=URL.replace("github.com", "user@github.com"))], [makeAsset(browser_download_url="https://[")],
			[makeAsset(size=0)], [makeAsset(size="5")], [makeAsset(size=True)], [makeAsset(size=1 << 40)],
		):
			self.assertIsNone(self.find({**makeAnswer(), "assets": assets}), assets)

	def test_no_releases(self):
		self.assertIsNone(self.find(HTTPError(URL, 404, "Not Found", Message(), io.BytesIO())))

	def test_failures(self):
		with self.assertRaises(HTTPError):
			self.find(HTTPError(URL, 403, "rate limit exceeded", Message(), io.BytesIO()))
		for answer in (b"", b"<html>", b"\xff\xfe", b"[]", b"null", b"{}", b'{"tag_name": 2}', b"[" * 100000):
			with self.assertRaises(releases.UpdateError):
				self.find(answer)
		with self.assertRaisesRegex(releases.UpdateError, "^More than"):
			self.find(b" " * (2 << 20))

	def test_notes_are_plain_text(self):
		notes = "## Version 0.2.0\r\n\r\n### Added\r\n\r\n- **Bold** `code`, see [the page](https://x.org).\r\n<!-- a\r\nb -->\r\n# not\x00\x1b\r\n1. #5\r\n\r\nSHA256: \r\n" + "a" * 64 + " *wortly-0.2.0.nvda-addon\r\n"
		self.assertEqual(
			releases.getPlainNotes(notes), "Version 0.2.0\n\nAdded\n\n- Bold code, see the page (https://x.org).\n\nnot\n1. #5",
		)
		self.assertEqual(len(releases.getPlainNotes("a" * 1000000)), 20000)


class TestDownload(ReleasesTestCase):
	def download(self, answer, isCancelled=False, **changes):
		release = self.find(makeAnswer(assets=[makeAsset(**changes)]))
		self.answer = answer
		return releases.download(release, "0.1.0", lambda: isCancelled)

	def test_package(self):
		self.assertEqual(self.download(PACKAGE), PACKAGE)
		self.assertEqual(self.requests[-1], (URL, "0.1.0"))
		self.assertEqual(self.download(PACKAGE, digest=None), PACKAGE)

	def test_damaged_package(self):
		for answer in (PACKAGE[:-1], PACKAGE + b"x", PACKAGE[:-1] + b"x", b""):
			with self.assertRaises(releases.UpdateError):
				self.download(answer)
		with self.assertRaises(releases.UpdateError):
			self.download(PACKAGE[:-1], digest=None)
		with self.assertRaises(releases.UpdateError):
			self.download(PACKAGE, digest="sha256:")

	def test_download_is_stopped(self):
		with self.assertRaises(releases.UpdateError):
			self.download(PACKAGE, isCancelled=True)
		with patch.object(releases, "_PACKAGE_TIME", -1), self.assertRaises(releases.UpdateError):
			self.download(PACKAGE)


class TestRecordings(ReleasesTestCase):
	def findArchives(self, assets):
		self.answer = json.dumps({"tag_name": "audio", "assets": assets}).encode()
		return releases.findArchives("0.1.0", lambda: False)

	def test_archives(self):
		found = self.findArchives([makeAsset(name="a1.arzt.mp3.zip"), makeAsset(name="a2.new-level.x_1.mp3.zip")])
		self.assertEqual([archive.setId for archive in found], ["a1/arzt", "a2/new-level/x_1"])
		self.assertEqual(self.requests[0][0], "https://api.github.com/repos/grisov/wortly/releases/tags/audio")
		self.assertEqual(releases.getArchiveName("a2/new-level/x_1"), "a2.new-level.x_1.mp3.zip")
		self.answer = PACKAGE
		self.assertEqual(releases.downloadArchive(found[0], "0.1.0", lambda: False), PACKAGE)
		self.answer = PACKAGE[:-1] + b"x"
		with self.assertRaises(releases.UpdateError):
			releases.downloadArchive(found[0], "0.1.0", lambda: False)

	def test_other_files_are_ignored(self):
		# The first one has WAV files for the older versions
		names = ("a1.arzt.zip", "x.mp3", "a1..x.mp3.zip", ".mp3.zip", "A1.x.mp3.zip", "a 1.mp3.zip", None, 5)
		self.assertEqual(self.findArchives([None, *(makeAsset(name=name) for name in names)]), [])
		for change in ({"digest": None}, {"digest": "md5:1"}, {"size": 0}, {"browser_download_url": "https://evil.org/x"}):
			self.assertEqual(self.findArchives([makeAsset(name="a1.arzt.mp3.zip", **change)]), [], change)

	def test_no_recordings(self):
		self.answer = HTTPError(URL, 404, "Not Found", Message(), io.BytesIO())
		self.assertEqual(releases.findArchives("0.1.0", lambda: False), [])


class TestRequest(unittest.TestCase):
	def test_only_the_name_and_the_version_are_sent(self):
		sent = []

		def send(opener, request, timeout):
			sent.append((dict(request.header_items()), request.data, timeout))

		with patch.object(urllib.request.OpenerDirector, "open", send):
			releases._open(URL, "0.1.0")
		self.assertEqual(sent, [({"User-agent": "wortly/0.1.0"}, None, 20)])

	def test_redirects_only_to_github(self):
		handler, request = releases._GitHubRedirects(), urllib.request.Request(URL)

		def redirect(url):
			return handler.redirect_request(request, None, 302, "Found", Message(), url)

		for url in ("https://release-assets.githubusercontent.com/x?sig=1", "https://api.github.com/repositories/1"):
			self.assertEqual(redirect(url).full_url, url)
		for url in ("http://github.com/x", "https://evil.org/x", "https://evilgithubusercontent.com/", "file:///c:/x", "https://github.com:8443/"):
			with self.assertRaises(releases.UpdateError, msg=url):
				redirect(url)
