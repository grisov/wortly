# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Compresses the recordings into MP3 files, which are published. The WAV files stay as the originals.

Usage: python compress.py
Requires: soundfile. Run collect.py first. The result is in the folder mp3 of wortly-words, with the same structure.
The same WAV file always gives the same MP3 file, so only the changed sets are published again.
"""

import json
import shutil
from pathlib import Path

import soundfile
from sound import ROOT

TARGET = ROOT / "mp3"
# From 0, the best quality, to 1, the smallest file. This is about 56 kbit/s
COMPRESSION = 0.3


def compressSet(description: Path) -> int:
	"""Compress the recordings of a set into a new folder.

	:param description: the file audio.json of the set
	:return: the size of the MP3 files in bytes
	"""
	data = json.loads(description.read_text(encoding="utf-8"))
	target = TARGET / data["set"]
	target.mkdir(parents=True)
	size = 0
	for kinds in data["files"].values():
		for items in kinds.values():
			for item in items:
				source = description.parent / item["file"]
				file = target / source.with_suffix(".mp3").name
				samples, rate = soundfile.read(source, dtype="int16")
				soundfile.write(
					file,
					samples,
					rate,
					format="MP3",
					subtype="MPEG_LAYER_III",
					compression_level=COMPRESSION,
				)
				item["file"] = file.name
				size += file.stat().st_size
	text = json.dumps(data, ensure_ascii=False, indent="\t") + "\n"
	(target / description.name).write_text(text, encoding="utf-8", newline="\n")
	return size


def main() -> None:
	# Only the files created here are in this folder. The sets that do not exist any more must not be published
	if TARGET.exists():
		shutil.rmtree(TARGET)
	total = 0
	# <level>/<set>/audio.json
	for description in sorted(ROOT.glob("*/*/audio.json")):
		size = compressSet(description)
		total += size
		print(f"{description.parent.relative_to(ROOT).as_posix()}: {size / 1_000_000:.1f} MB")
	print(f"{total / 1_000_000:.1f} MB")


if __name__ == "__main__":
	main()
