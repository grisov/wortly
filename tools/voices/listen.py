# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Checks the generated takes with speech recognition and lists the texts to be recorded once more.

Usage: python listen.py <folder with rec_frau, rec_mann and texts.json> <faster-whisper model> <texts for the next take.json>
Requires: faster-whisper, librosa.
The takes are rec_<voice>/<first 16 characters of SHA-1 of the text>.<take>.wav. The results are kept in heard.json,
so only the new takes are checked every time.
"""

import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

import librosa
import psutil
from faster_whisper import WhisperModel

VOICES = {"frau": "female", "mann": "male"}


def getKey(text: str) -> str:
	"""The name of the files with a text."""
	return hashlib.sha1(text.encode()).hexdigest()[:16]


def simplify(text: str) -> str:
	"""Only the letters matter: the recognizer writes punctuation and compounds in its own way."""
	return re.sub(r"[\W_]+", "", text.lower()).replace("ß", "ss")


def getSimilarity(heard: str, text: str) -> float:
	"""1 if the recognizer has understood the text exactly."""
	return difflib.SequenceMatcher(None, simplify(heard), simplify(text)).ratio()


def main(folder: Path, modelDir: str, retakes: Path) -> None:
	texts: list[str] = json.loads((folder / "texts.json").read_text(encoding="utf-8"))
	heardFile = folder / "heard.json"
	heard: dict[str, list] = json.loads(heardFile.read_text(encoding="utf-8")) if heardFile.is_file() else {}
	# Six threads on the fast physical cores are much quicker than threads spread over all cores
	psutil.Process().cpu_affinity(list(range(0, 12, 2)))
	model = WhisperModel(modelDir, device="cpu", compute_type="int8", cpu_threads=6)
	again: dict[str, list[str]] = {voice: [] for voice in VOICES}
	for voice in VOICES:
		for text in texts:
			best = 0.0
			for file in sorted((folder / f"rec_{voice}").glob(f"{getKey(text)}.*.wav")):
				name = f"{voice}/{file.name}"
				if name not in heard:
					samples = librosa.load(file, sr=16000)[0]
					segments = list(model.transcribe(samples, language="de", beam_size=5)[0])
					heard[name] = [
						" ".join(segment.text for segment in segments).strip(),
						min((segment.avg_logprob for segment in segments), default=-9.0),
						len(samples) / 16000,
					]
				best = max(best, getSimilarity(heard[name][0], text))
			if best < 1:
				again[voice].append(text)
		heardFile.write_text(json.dumps(heard, ensure_ascii=False, indent="\t"), encoding="utf-8")
	heardFile.write_text(json.dumps(heard, ensure_ascii=False, indent="\t"), encoding="utf-8")
	retakes.write_text(json.dumps(again, ensure_ascii=False, indent="\t"), encoding="utf-8")
	print({voice: f"{len(texts) - len(items)} of {len(texts)} understood" for voice, items in again.items()})


if __name__ == "__main__":
	main(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))
