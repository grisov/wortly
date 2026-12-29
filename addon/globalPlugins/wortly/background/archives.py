# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Puts the downloaded archives with recordings into the folder, one archive for each word set.
This module does not depend on NVDA."""

import io
import json
import shutil
import zipfile
import zlib
from collections.abc import Callable, Container, Iterable
from pathlib import Path
from typing import Any, cast

from ..sound.recordings import DESCRIPTION_FILE, FORMAT, isPlainName
from .releases import RecordingsArchive, UpdateError, downloadArchive

# Tells from which archive a set is. A folder with other files but without this one belongs to the user
# and is never changed
ORIGIN_FILE = "archive.json"
# An identifier of a word set can't have a dot, so this folder is never one of a set
_TEMPORARY_FOLDER = ".tmp"
_RECORDING_EXTENSIONS = (".mp3", ".wav")
# The limits for one archive, it is not trusted
_MAX_FILES = 5000
_MAX_UNPACKED = 200 << 20


def _isOutdated(folder: Path, archive: RecordingsArchive) -> bool:
	"""Whether the set of an archive is absent or was downloaded from another version of the archive."""
	setFolder = folder / archive.setId
	try:
		origin = json.loads((setFolder / ORIGIN_FILE).read_bytes())
	except FileNotFoundError:
		return not setFolder.exists() or not any(setFolder.iterdir())
	except (ValueError, RecursionError):
		return True
	digest = cast(dict[str, Any], origin).get("sha256") if isinstance(origin, dict) else None
	return bool(digest != archive.digest)


def selectOutdated(
	folder: Path,
	archives: Iterable[RecordingsArchive],
	setIds: Container[str],
) -> list[RecordingsArchive]:
	"""Choose what is to be downloaded.

	:param folder: the folder with recordings of all sets, it may not exist
	:param archives: the published archives
	:param setIds: the word sets of the add-on, the recordings of others are not needed
	:return: the archives of the sets that are absent or have been changed
	:raises OSError: if the folder can't be read
	"""
	return [archive for archive in archives if archive.setId in setIds and _isOutdated(folder, archive)]


def getUpdateTime(folder: Path) -> float | None:
	"""Get when the recordings were downloaded last.

	:param folder: the folder with recordings of all sets, it may not exist
	:return: the time by time.time(), None if nothing has been downloaded
	"""
	try:
		return max((file.stat().st_mtime for file in folder.glob(f"*/*/{ORIGIN_FILE}")), default=None)
	except OSError:
		# The files may be replaced just now
		return None


def _unpack(data: bytes, setId: str, target: Path) -> None:
	"""Unpack an archive into a new folder.

	:raises OSError: if a file can't be written
	:raises UpdateError: if the archive is not one with recordings of this set
	"""
	try:
		with zipfile.ZipFile(io.BytesIO(data)) as archive:
			items = archive.infolist()
			if len(items) > _MAX_FILES or sum(item.file_size for item in items) > _MAX_UNPACKED:
				raise UpdateError(f"The archive of {setId} is too large")
			for item in items:
				name = item.filename
				isKnown = name == DESCRIPTION_FILE or name.lower().endswith(_RECORDING_EXTENSIONS)
				if not isKnown or not isPlainName(name):
					raise UpdateError(f"The archive of {setId} has a wrong file: {name!r}")
			description = json.loads(archive.read(DESCRIPTION_FILE))
			if description["format"] != FORMAT or description["set"] != setId:
				raise UpdateError(f"The archive of {setId} has another format or set")
			target.mkdir(parents=True)
			for item in items:
				# Not more than the size told in the archive is unpacked
				(target / item.filename).write_bytes(archive.read(item))
	except (
		zipfile.BadZipFile,
		zlib.error,
		EOFError,
		KeyError,
		TypeError,
		ValueError,
		RuntimeError,
	) as error:
		raise UpdateError(f"The archive of {setId} is damaged: {error!r}") from error


def _install(folder: Path, archive: RecordingsArchive, data: bytes) -> None:
	"""Replace the recordings of a set. The old ones stay until the new ones are completely unpacked.

	:raises OSError: if the files can't be replaced
	:raises UpdateError: if the archive can't be used
	"""
	temporary = folder / _TEMPORARY_FOLDER
	new, old, target = temporary / "new", temporary / "old", folder / archive.setId
	# It may have been left by an interrupted download
	shutil.rmtree(temporary, ignore_errors=True)
	try:
		_unpack(data, archive.setId, new)
		(new / ORIGIN_FILE).write_text(json.dumps({"sha256": archive.digest}), encoding="utf-8")
		target.parent.mkdir(parents=True, exist_ok=True)
		if target.exists():
			target.rename(old)
		try:
			new.rename(target)
		except OSError:
			if old.exists():
				old.rename(target)
			raise
	finally:
		shutil.rmtree(temporary, ignore_errors=True)


def downloadAll(
	folder: Path,
	archives: Iterable[RecordingsArchive],
	version: str,
	isCancelled: Callable[[], bool],
) -> None:
	"""Download and unpack the archives. Those already unpacked stay even if the next one fails.

	:param folder: the folder with recordings of all sets, created if it does not exist
	:param archives: what to download
	:param version: the current version of the add-on
	:param isCancelled: whether the recordings are not needed any more
	:raises OSError: if there is no connection or the files can't be written, the rest is not downloaded
	:raises UpdateError: if some of the archives can't be used, after all the others are unpacked
	"""
	failure: UpdateError | None = None
	for archive in archives:
		if isCancelled():
			raise UpdateError("Stopped")
		try:
			_install(folder, archive, downloadArchive(archive, version, isCancelled))
		except UpdateError as error:
			failure = failure or error
	if failure is not None:
		raise failure
