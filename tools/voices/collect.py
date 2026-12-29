# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Puts the best takes into the folders of the word sets and describes them in audio.json.

Usage: python collect.py <words/ folder of wortly> <folder with rec_frau, rec_mann and heard.json> [set id ...]
Requires: soundfile, numpy, scipy. Run listen.py first. Without set ids all sets with recorded texts are collected.
Professional recordings are taken from professional/<set id>/<word id>.<word, article, forms or sentence>.wav, their authors and
licenses from credits.json in the same folder: {"arzt.word.wav": {"author": "...", "license": "...", "source": "...",
"voice": "female"}}. For a sentence "text" is required too: what is really spoken. They go first; "voice" lets them take turns like the generated ones.
"""

import json
import sys
from pathlib import Path

import soundfile
from listen import VOICES, getKey, getSimilarity
from sound import MARGIN, RATE, ROOT, SENTENCE_END, isComplete, normalize


def getForms(word: dict) -> dict[str, str]:
	"""The texts recorded for a word, the same as in the list for the synthesizer."""
	forms = {"word": word["de"][0].upper() + word["de"][1:] + "."}
	if word.get("article"):
		forms["article"] = f"{word['article'][0].capitalize()} {word['de']}."
	if word["type"] == "verb":
		verb = word["forms"]
		auxiliary = "ist" if verb["auxiliary"] == "sein" else "hat"
		forms["forms"] = (
			f"{verb['present3'].capitalize()}, {verb['preterite']}, {auxiliary} {verb['participle']}."
		)
	if "example" in word:
		forms["sentence"] = word["example"]["de"]
	return forms


def main(wordsDir: Path, takesDir: Path, only: list[str]) -> None:
	heard = json.loads((takesDir / "heard.json").read_text(encoding="utf-8"))
	index = json.loads((wordsDir / "index.json").read_text(encoding="utf-8"))
	doubtful: dict[str, list[str]] = {}
	for entry in index["sets"]:
		setId = entry["id"]
		if only and setId not in only:
			continue
		words = json.loads((wordsDir / entry["file"]).read_text(encoding="utf-8"))["words"]
		target = ROOT / setId
		description = target / "audio.json"
		old = json.loads(description.read_text(encoding="utf-8"))["files"] if description.is_file() else {}
		professional = ROOT / "professional" / setId
		creditsFile = professional / "credits.json"
		credits = json.loads(creditsFile.read_text(encoding="utf-8")) if creditsFile.is_file() else {}
		files: dict[str, dict[str, list[dict]]] = {}
		missing = 0
		for word in words:
			for form, text in getForms(word).items():
				kept = old.get(word["id"], {}).get(form, [])
				end = SENTENCE_END if form == "sentence" else MARGIN
				added = []
				for folder, voice in VOICES.items():
					prefix = f"{folder}/{getKey(text)}."
					takes = [
						(
							isComplete(*soundfile.read(takesDir / f"rec_{name}")),
							getSimilarity(item[0], text),
							item[1],
							name,
						)
						for name, item in heard.items()
						if name.startswith(prefix)
					]
					if not takes:
						# The earlier recording with this voice stays
						earlier = [
							item
							for item in kept
							if item["kind"] == "generated"
							and item.get("voice") == voice
							and item.get("text", text) == text
						]
						added += earlier
						missing += not earlier
						continue
					complete, similarity, _confidence, best = max(takes)
					samples, rate = soundfile.read(takesDir / f"rec_{best}")
					name = f"{word['id']}.{form}.{voice}.wav"
					target.mkdir(parents=True, exist_ok=True)
					soundfile.write(target / name, normalize(samples, rate, end), RATE, subtype="PCM_16")
					item = {"file": name, "kind": "generated", "voice": voice}
					if form == "sentence":
						# The add-on does not play it if the example was changed later
						item["text"] = text
					added.append(item)
					if similarity < 1 or not complete:
						doubtful[f"{setId}/{name}"] = [text, *(heard[take[3]][0] for take in takes)]
				first = []
				recording = professional / f"{word['id']}.{form}.wav"
				if recording.is_file() and (form != "sentence" or credits[recording.name]["text"] == text):
					name = f"{word['id']}.{form}.professional.wav"
					target.mkdir(parents=True, exist_ok=True)
					samples, rate = soundfile.read(recording)
					soundfile.write(target / name, normalize(samples, rate, end), RATE, subtype="PCM_16")
					first.append({"file": name, "kind": "professional", **credits[recording.name]})
				if first or added:
					files.setdefault(word["id"], {})[form] = first + added
		if files:
			data = {"format": 1, "set": setId, "version": 1, "files": files}
			text = json.dumps(data, ensure_ascii=False, indent="\t") + "\n"
			description.write_text(text, encoding="utf-8", newline="\n")
		print(setId, sum(len(c) for f in files.values() for c in f.values()), "files,", missing, "missing")
	report = ROOT / "sources" / "voices" / "doubtful.json"
	report.write_text(
		json.dumps(doubtful, ensure_ascii=False, indent="\t") + "\n",
		encoding="utf-8",
		newline="\n",
	)
	print(len(doubtful), "files not understood exactly")


if __name__ == "__main__":
	main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
