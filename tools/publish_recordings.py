# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Publishes the recordings of words on GitHub, one archive for each word set, all in the pre-release "audio".

Usage: python tools/publish_recordings.py [--folder <folder with recordings>] [--publish]

Without --publish nothing is sent: the archives are created and checked, and the changes are listed.
Only the new and changed archives are uploaded. The word sets are found by their files audio.json, so nothing
has to be changed here when there are more of them. Requires GitHub CLI (gh) after `gh auth login`.
"""

import argparse
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

REPOSITORY = "grisov/wortly"
# The add-on looks for the recordings under this tag, see releases.py
TAG = "audio"
TITLE = "Recordings of words"
WORKFLOW = ".github/workflows/build_addon.yml"
DESCRIPTION_FILE = "audio.json"
DEFAULT_FOLDER = Path(__file__).resolve().parents[2] / "wortly-words"
# The same files always give the same archive, so only real changes are uploaded
_FILE_TIME = (2026, 1, 1, 0, 0, 0)


class PublishError(Exception):
	"""The recordings can't be published."""


def findSets(folder: Path) -> dict[str, dict[str, Any]]:
	"""Find the word sets with recordings.

	:param folder: the folder with recordings
	:return: the descriptions by the identifiers of the sets, which are the paths of their folders
	:raises PublishError: if a description does not match its folder
	"""
	sets: dict[str, dict[str, Any]] = {}
	for file in sorted(folder.rglob(DESCRIPTION_FILE)):
		setId = file.parent.relative_to(folder).as_posix()
		data = json.loads(file.read_text(encoding="utf-8"))
		if data.get("set") != setId:
			raise PublishError(f"{file}: the set is {data.get('set')!r} instead of {setId!r}")
		sets[setId] = data
	if not sets:
		raise PublishError(f"There are no recordings in {folder}")
	return sets


def getRecordings(description: dict[str, Any]) -> list[dict[str, Any]]:
	"""Get all recordings of a set from its description."""
	return [item for kinds in description["files"].values() for items in kinds.values() for item in items]


def createArchive(setFolder: Path, description: dict[str, Any]) -> bytes:
	"""Pack the description and the recordings mentioned in it.

	:raises PublishError: if a recording is absent, or its author or license is not known
	"""
	names = {DESCRIPTION_FILE}
	for item in getRecordings(description):
		name = item["file"]
		if not (setFolder / name).is_file():
			raise PublishError(f"{setFolder / name} does not exist")
		if not item.get("author") or not item.get("license"):
			raise PublishError(f"{setFolder / name}: the author or the license is not specified")
		names.add(name)
	buffer = io.BytesIO()
	with zipfile.ZipFile(buffer, "w") as archive:
		for name in sorted(names):
			info = zipfile.ZipInfo(name, _FILE_TIME)
			# The same on every system
			info.create_system = 0
			archive.writestr(info, (setFolder / name).read_bytes(), zipfile.ZIP_DEFLATED, 9)
	return buffer.getvalue()


def getArchiveName(setId: str) -> str:
	"""Get the name of an archive, the same as in releases.py of the add-on."""
	return setId.replace("/", ".") + ".zip"


def createNotes(sets: dict[str, dict[str, Any]]) -> str:
	"""Write the description of the release with the authors and licenses."""
	generated: set[str] = set()
	others: set[str] = set()
	for description in sets.values():
		for item in getRecordings(description):
			if item["kind"] == "generated":
				generated.add(f"- {item['author']}: {item['license']}. {item.get('source', '')}".rstrip())
				continue
			licenseText = item["license"]
			if item.get("licenseUrl"):
				licenseText = f"[{licenseText}]({item['licenseUrl']})"
			parts = [f"{item['author']}, {licenseText}", item.get("source"), item.get("changes")]
			others.add(f"- `{item['file']}`: " + "; ".join(part for part in parts if part))
	lines = [
		"Recordings of German words for the NVDA add-on Wortly. The add-on downloads them itself, "
		"there is no need to do it by hand.",
		"",
		"This is not a version of the add-on. The files are replaced when the recordings are changed.",
	]
	if generated:
		lines += ["", "## Synthetic voices", "", *sorted(generated)]
	if others:
		lines += ["", "## Recordings of people", "", *sorted(others)]
	return "\n".join(lines) + "\n"


def runGh(*arguments: str) -> str:
	"""Run GitHub CLI.

	:return: what it printed
	:raises PublishError: if it failed
	"""
	try:
		result = subprocess.run(["gh", *arguments], capture_output=True, encoding="utf-8", check=False)
	except FileNotFoundError as error:
		raise PublishError("GitHub CLI (gh) is not installed") from error
	if result.returncode:
		raise PublishError(f"gh {arguments[0]} {arguments[1]}: {result.stderr.strip()}")
	return result.stdout


def getPublished() -> dict[str, str] | None:
	"""Get the checksums of the published files.

	:return: the checksums by the names of the files, None if there is no release yet
	"""
	try:
		answer = runGh("api", f"repos/{REPOSITORY}/releases/tags/{TAG}")
	except PublishError as error:
		if "HTTP 404" in str(error):
			return None
		raise
	return {asset["name"]: asset.get("digest") or "" for asset in json.loads(answer)["assets"]}


def checkWorkflow() -> None:
	"""Check that the new tag will not start the build of the add-on, which would change this release.

	:raises PublishError: if the main branch on GitHub does not exclude the tag
	"""
	path = f"repos/{REPOSITORY}/contents/{WORKFLOW}"
	if f"!{TAG}" not in runGh("api", path, "-H", "Accept: application/vnd.github.raw+json"):
		raise PublishError(f"First push {WORKFLOW} that ignores the tag {TAG} to the main branch")


def publish(archives: dict[str, bytes], notes: str, isNew: bool) -> None:
	"""Upload the archives and update the description of the release.

	:param archives: the contents of the new and changed archives by their names
	:param notes: the description of the release
	:param isNew: whether the release does not exist yet
	"""
	with tempfile.TemporaryDirectory(prefix="wortly-recordings-") as name:
		folder = Path(name)
		notesFile = folder / "notes.md"
		notesFile.write_text(notes, encoding="utf-8", newline="\n")
		files: list[str] = []
		for archiveName, data in archives.items():
			(folder / archiveName).write_bytes(data)
			files.append(str(folder / archiveName))
		common = "--repo", REPOSITORY, "--notes-file", str(notesFile), "--title", TITLE
		# A pre-release is never the latest one, otherwise the add-on would not find its own updates
		if isNew:
			checkWorkflow()
			runGh("release", "create", TAG, *files, *common, "--prerelease", "--latest=false")
			return
		if files:
			runGh("release", "upload", TAG, *files, "--repo", REPOSITORY, "--clobber")
		runGh("release", "edit", TAG, *common, "--prerelease")


def main(arguments: list[str]) -> int:
	"""Create the archives, compare them with the published ones and publish the changes if it is asked.

	:return: the exit code
	"""
	parser = argparse.ArgumentParser(description="Publish the recordings of words on GitHub.")
	parser.add_argument("--folder", type=Path, default=DEFAULT_FOLDER, help="the folder with recordings")
	parser.add_argument(
		"--publish",
		action="store_true",
		help="really upload, otherwise only show the changes",
	)
	options = parser.parse_args(arguments)
	try:
		sets = findSets(options.folder)
		archives = {
			getArchiveName(setId): createArchive(options.folder / setId, sets[setId]) for setId in sets
		}
		published = getPublished()
		old = published or {}
		changed = {
			name: data
			for name, data in archives.items()
			if old.get(name) != f"sha256:{hashlib.sha256(data).hexdigest()}"
		}
		for name, data in changed.items():
			print(f"{'changed' if name in old else 'new'}: {name}, {len(data) / 1_000_000:.1f} MB")
		for name in sorted(old.keys() - archives.keys()):
			print(f"published, but not in the folder, it is kept: {name}")
		size = sum(map(len, changed.values())) / 1_000_000
		print(f"{len(archives)} sets, to upload: {len(changed)}, {size:.1f} MB")
		if not options.publish:
			print("Nothing is sent. Add --publish to upload.")
		else:
			publish(changed, createNotes(sets), published is None)
			print(f"Published: https://github.com/{REPOSITORY}/releases/tag/{TAG}")
	except PublishError as error:
		print(f"Error: {error}", file=sys.stderr)
		return 1
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
