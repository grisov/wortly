# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Stage 2: records texts with both voices in one process, the shortest ones first.

Usage: python generate_texts.py <number of the take> <batch size> <texts.json, a list or {voice: list}>...
Requires: torch, soundfile, psutil, qwen_tts and the downloaded model Qwen3-TTS-12Hz-1.7B-Base.
Run it in the folder with ref_frau.wav, ref_mann.wav and ref.txt from design_voices.py. The takes are saved
as rec_<voice>/<first 16 characters of SHA-1 of the text>.<take>.wav, those that already exist are skipped.
"""

import hashlib
import json
import sys
import time
from pathlib import Path

import psutil
import soundfile
import torch
from huggingface_hub import snapshot_download
from qwen_tts import Qwen3TTSModel
from sound import cutFollower

MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
VOICES = ("frau", "mann")
# The quiet last sound of a sentence is often broken off, so one more word is spoken after it and cut off
FOLLOWER = " ... Gut."


def isSentence(text: str) -> bool:
	"""Not a word, not a noun with its article and not the three forms of a verb.
	A form with its pronoun, e.g. "Du gingst.", is a short sentence."""
	isNoun = text.count(" ") == 1 and text.startswith(("Der ", "Die ", "Das "))
	return " " in text and not isNoun and text.count(", ") < 2


def getSpoken(text: str) -> str:
	"""Get the text for the synthesizer. After a full stop it often breaks off the last sound of a short text,
	but not after an ellipsis. In the three forms of a verb the ellipses also make clear pauses."""
	if isSentence(text):
		return text + FOLLOWER
	# A sentence has at most one comma
	if text.count(", ") == 2:
		text = text.replace(", ", " ... ")
	return text.removesuffix(".") + " ..."


def main(take: int, batchSize: int, lists: list[str]) -> None:
	# Six threads on the fast physical cores are several times quicker than threads spread over all cores
	psutil.Process().cpu_affinity(list(range(0, 12, 2)))
	torch.set_num_threads(6)

	def getFile(voice: str, text: str) -> Path:
		return Path(f"rec_{voice}") / f"{hashlib.sha1(text.encode()).hexdigest()[:16]}.{take}.wav"

	jobs: list[tuple[str, list[str]]] = []
	for name in lists:
		data = json.loads(Path(name).read_text(encoding="utf-8"))
		for voice in VOICES:
			wanted = data[voice] if isinstance(data, dict) else data
			texts = sorted((text for text in wanted if not getFile(voice, text).exists()), key=len)
			jobs += [(voice, texts[start : start + batchSize]) for start in range(0, len(texts), batchSize)]
	jobs.sort(key=lambda job: len(job[1][-1]))
	total = sum(len(texts) for _voice, texts in jobs)
	print(total, "to record", flush=True)
	model = Qwen3TTSModel.from_pretrained(
		snapshot_download(MODEL, local_files_only=True),
		device_map="cpu",
		dtype=torch.float32,
	)
	reference = Path("ref.txt").read_text(encoding="utf-8")
	prompts = {
		voice: model.create_voice_clone_prompt(ref_audio=f"ref_{voice}.wav", ref_text=reference)
		for voice in VOICES
	}
	for voice in VOICES:
		Path(f"rec_{voice}").mkdir(exist_ok=True)
	start = time.time()
	count = 0
	for number, (voice, texts) in enumerate(jobs):
		torch.manual_seed(1000 * take + number)
		clips, rate = model.generate_voice_clone(
			text=[getSpoken(text) for text in texts],
			language=["German"] * len(texts),
			voice_clone_prompt=prompts[voice],
			# The three forms of a verb and the sentences are longer
			max_new_tokens=120 if len(texts[-1]) > 15 or any(map(isSentence, texts)) else 50,
		)
		for text, clip in zip(texts, clips):
			if isSentence(text):
				clip = cutFollower(clip, rate)
				if clip is None:
					print("no pause, record once more:", voice, text, flush=True)
					continue
			soundfile.write(getFile(voice, text), clip, rate)
		count += len(texts)
		print(voice, count, "/", total, round((time.time() - start) / count, 1), "s per clip", flush=True)
	print("done", flush=True)


if __name__ == "__main__":
	main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
