# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Finds a newer version of the add-on and the recordings of words on GitHub and downloads them. This module does not depend on NVDA."""

import hashlib
import importlib
import json
import re
import ssl
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from http.client import HTTPResponse
from typing import Any, cast, override
from urllib.error import HTTPError
from urllib.parse import urlsplit

from ..learning.wordsets import SET_ID

REPOSITORY = "grisov/wortly"
# The page for people, it is told when the update fails
RELEASES_PAGE = f"https://github.com/{REPOSITORY}/releases"
# Drafts and pre-releases are not returned by this address
_LATEST_RELEASE = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
# The recordings are always in the same pre-release, its files are replaced when they are changed
_RECORDINGS_RELEASE = f"https://api.github.com/repos/{REPOSITORY}/releases/tags/audio"
# The archives with only ".zip" have WAV files, they are for the versions before 0.1.3, which can't play MP3
_ARCHIVE_EXTENSION = ".mp3.zip"
_PACKAGES = f"/{REPOSITORY}/releases/download/"
_PACKAGE_EXTENSION = ".nvda-addon"
# GitHub redirects a download to one of its own hosts
_HOSTS = ("github.com", "api.github.com")
_HOSTS_SUFFIX = ".githubusercontent.com"
# The limits, in bytes: the answer of the server is not trusted
_MAX_ANSWER = 1 << 20
_MAX_PACKAGE = 50 << 20
_MAX_NOTES = 20000
_BLOCK = 1 << 16
# In seconds: without any data and for the whole request
_TIMEOUT = 20
_ANSWER_TIME = 60
_PACKAGE_TIME = 10 * 60


class UpdateError(Exception):
	"""The answer of the server or the package can't be used."""


@dataclass(frozen=True)
class Release:
	"""A newer version of the add-on."""

	version: str
	notes: str
	url: str
	size: int
	# The SHA-256 of the package, None if GitHub does not tell it
	digest: str | None


@dataclass(frozen=True)
class RecordingsArchive:
	"""A published archive with the recordings of one word set."""

	setId: str
	url: str
	size: int
	# The SHA-256 of the archive, it also tells whether the recordings have been changed
	digest: str


def parseVersion(text: str) -> tuple[int, ...] | None:
	"""Read a version for a comparison.

	:param text: the version or the tag of a release, e.g. "0.2.0" or "v0.2.0"
	:return: the numbers without zeros at the end, so 1.0 is equal to 1.0.0; None if it is not a version
	"""
	if not re.fullmatch(r"v?[0-9]{1,9}(\.[0-9]{1,9}){0,3}", text):
		return None
	numbers = [int(number) for number in text.removeprefix("v").split(".")]
	while numbers and not numbers[-1]:
		numbers.pop()
	return tuple(numbers)


def _isTrusted(url: str) -> bool:
	"""Whether an address belongs to GitHub and is protected."""
	try:
		parts = urlsplit(url)
		host, port = parts.hostname or "", parts.port
	except ValueError:
		return False
	isGitHub = host in _HOSTS or host.endswith(_HOSTS_SUFFIX)
	return parts.scheme == "https" and isGitHub and port in (None, 443) and parts.username is None


class _GitHubRedirects(urllib.request.HTTPRedirectHandler):
	"""Follows the redirects only to GitHub."""

	@override
	def redirect_request(
		self,
		req: urllib.request.Request,
		fp: Any,
		code: int,
		msg: str,
		headers: Any,
		newurl: str,
	) -> urllib.request.Request | None:
		if not _isTrusted(newurl):
			raise UpdateError(f"Redirected to another site: {newurl}")
		return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url: str, version: str) -> HTTPResponse:
	"""Send a request. Nothing about the user is sent, only the name and the version of the add-on."""
	context = ssl.create_default_context()
	try:
		# Windows downloads its root certificates only when it needs them itself, and Python does not ask for it.
		# This package is a part of NVDA.
		context.load_verify_locations(importlib.import_module("certifi").where())
	except (ImportError, OSError):
		pass
	opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=context), _GitHubRedirects)
	request = urllib.request.Request(url, headers={"User-Agent": f"wortly/{version}"})
	return cast(HTTPResponse, opener.open(request, timeout=_TIMEOUT))


def _read(url: str, version: str, limit: int, seconds: float, isCancelled: Callable[[], bool]) -> bytes:
	"""Get the whole answer, but not more than the limit and not longer than the given time."""
	deadline = time.monotonic() + seconds
	data = bytearray()
	with _open(url, version) as response:
		while block := response.read1(_BLOCK):
			data += block
			if len(data) > limit:
				raise UpdateError(f"More than {limit} bytes: {url}")
			if isCancelled() or time.monotonic() > deadline:
				raise UpdateError(f"Stopped: {url}")
	return bytes(data)


def getPlainNotes(text: str) -> str:
	"""Remove the marks of Markdown, which would only be noise in speech, and the checksum added by the build.

	:param text: the notes of a release
	:return: the plain text
	"""
	text = re.sub(r"<!--.*?-->", "", text[:_MAX_NOTES].replace("\r\n", "\n"), flags=re.DOTALL)
	text = re.sub(r"^SHA256:[ \t]*$|^[0-9a-f]{64} .*$", "", text, flags=re.MULTILINE)
	text = re.sub(r"^#+[ \t]+", "", text, flags=re.MULTILINE)
	text = re.sub(r"\[([^\]\n]*)\]\(([^)\s]*)\)", r"\1 (\2)", text)
	text = re.sub(r"\*\*|`", "", text)
	text = "".join(char for char in text if char.isprintable() or char in "\n\t")
	return re.sub(r"\n{3,}", "\n\n", text).strip()


def _findPackage(assets: object) -> tuple[str, int, str | None] | None:
	"""Find the only package of a release.

	:return: its address, size and SHA-256; None if there is no suitable package or there are several
	"""
	items = _getAssets(assets)
	packages = [item for item in items if str(item.get("name")).lower().endswith(_PACKAGE_EXTENSION)]
	return _parseAsset(packages[0]) if len(packages) == 1 else None


def _getAssets(assets: object) -> list[dict[str, Any]]:
	"""The descriptions of the files of a release."""
	if not isinstance(assets, list):
		return []
	return [cast(dict[str, Any], item) for item in cast(list[object], assets) if isinstance(item, dict)]


def _parseAsset(asset: dict[str, Any]) -> tuple[str, int, str | None] | None:
	"""Check the description of a file of a release.

	:return: its address, size and SHA-256; None if it can't be downloaded
	"""
	url, size, digest = (asset.get(key) for key in ("browser_download_url", "size", "digest"))
	if not isinstance(url, str) or not _isTrusted(url):
		return None
	parts = urlsplit(url)
	if parts.hostname != "github.com" or not parts.path.startswith(_PACKAGES):
		return None
	if type(size) is not int or not 0 < size <= _MAX_PACKAGE:
		return None
	checksum: str | None = None
	if isinstance(digest, str) and digest.startswith("sha256:"):
		checksum = str(digest.removeprefix("sha256:").lower())
	return str(url), int(size), checksum


def _findRelease(url: str, version: str, isCancelled: Callable[[], bool]) -> dict[str, Any] | None:
	"""Ask GitHub about a release.

	:return: the answer, None if there is no such release
	:raises OSError: if there is no connection
	:raises UpdateError: if the answer can't be used
	"""
	try:
		answer = _read(url, version, _MAX_ANSWER, _ANSWER_TIME, isCancelled)
	except HTTPError as error:
		error.close()
		if error.code == 404:
			return None
		raise
	try:
		data = json.loads(answer)
	except (ValueError, RecursionError) as error:
		raise UpdateError("The answer is not JSON") from error
	if not isinstance(data, dict):
		raise UpdateError("The answer is not about a release")
	return cast(dict[str, Any], data)


def findUpdate(version: str, isCancelled: Callable[[], bool]) -> Release | None:
	"""Ask GitHub about the latest release.

	:param version: the current version of the add-on
	:param isCancelled: whether the answer is not needed any more
	:return: the release if it is newer and has a package
	:raises OSError: if there is no connection
	:raises UpdateError: if the answer can't be used
	"""
	release = _findRelease(_LATEST_RELEASE, version, isCancelled)
	if release is None:
		# There are no releases yet
		return None
	tag, notes = release.get("tag_name"), release.get("body")
	if not isinstance(tag, str):
		raise UpdateError("The answer has no version")
	found, current = parseVersion(tag), parseVersion(version)
	package = _findPackage(release.get("assets"))
	if found is None or current is None or found <= current or package is None:
		return None
	text = getPlainNotes(notes) if isinstance(notes, str) else ""
	return Release(tag.removeprefix("v"), text, *package)


def download(release: Release, version: str, isCancelled: Callable[[], bool]) -> bytes:
	"""Download the package of a release and check that it is whole.

	:param release: the release
	:param version: the current version of the add-on
	:param isCancelled: whether the package is not needed any more
	:return: the package
	:raises OSError: if there is no connection
	:raises UpdateError: if the package is not the promised one
	"""
	return _downloadFile(release.url, release.size, release.digest, version, isCancelled)


def _downloadFile(
	url: str,
	size: int,
	digest: str | None,
	version: str,
	isCancelled: Callable[[], bool],
) -> bytes:
	"""Download a file of a release and check its size and checksum."""
	data = _read(url, version, size, _PACKAGE_TIME, isCancelled)
	if len(data) != size:
		raise UpdateError(f"The size is {len(data)} instead of {size}: {url}")
	if digest is not None and hashlib.sha256(data).hexdigest() != digest:
		raise UpdateError(f"The checksum is wrong: {url}")
	return data


def getArchiveName(setId: str) -> str:
	"""Get the name of the archive with the recordings of a word set.

	:param setId: the word set, e.g. "a1/arzt"
	:return: the name, e.g. "a1.arzt.mp3.zip"; an identifier has no dots, so different sets have different names
	"""
	return setId.replace("/", ".") + _ARCHIVE_EXTENSION


def findArchives(version: str, isCancelled: Callable[[], bool]) -> list[RecordingsArchive]:
	"""Ask GitHub about the published recordings.

	:param version: the current version of the add-on
	:param isCancelled: whether the answer is not needed any more
	:return: the archives, one for each word set
	:raises OSError: if there is no connection
	:raises UpdateError: if the answer can't be used
	"""
	release = _findRelease(_RECORDINGS_RELEASE, version, isCancelled) or {}
	archives: list[RecordingsArchive] = []
	for asset in _getAssets(release.get("assets")):
		name, file = asset.get("name"), _parseAsset(asset)
		if not isinstance(name, str) or not name.endswith(_ARCHIVE_EXTENSION) or file is None:
			continue
		setId = name.removesuffix(_ARCHIVE_EXTENSION).replace(".", "/")
		url, size, digest = file
		if SET_ID.fullmatch(setId) and digest:
			archives.append(RecordingsArchive(setId, url, size, digest))
	return archives


def downloadArchive(archive: RecordingsArchive, version: str, isCancelled: Callable[[], bool]) -> bytes:
	"""Download an archive with recordings and check that it is whole.

	:param archive: the archive
	:param version: the current version of the add-on
	:param isCancelled: whether the archive is not needed any more
	:return: the content of the archive
	:raises OSError: if there is no connection
	:raises UpdateError: if the archive is not the promised one
	"""
	return _downloadFile(archive.url, archive.size, archive.digest, version, isCancelled)
