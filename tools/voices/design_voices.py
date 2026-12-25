# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Stage 1: designs two announcers by a text description and saves the reference clips into the current folder.

Usage: python design_voices.py
Requires: torch, soundfile, qwen_tts and the downloaded model Qwen3-TTS-12Hz-1.7B-VoiceDesign.
"""

import time
from pathlib import Path

import soundfile
import torch
from huggingface_hub import snapshot_download
from qwen_tts import Qwen3TTSModel

MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
REFERENCE = (
	"Guten Tag. Ich spreche deutsche Wörter langsam, ruhig und deutlich aus: "
	"das Haus, die Bäckerei, der Schlüssel."
)
DESCRIPTIONS = {
	"frau": (
		"A professional female announcer from Germany, about 35 years old, native speaker of standard High German "
		"(Hochdeutsch), no foreign accent. Warm, clear, neutral studio voice; precise articulation, calm slow pace, "
		"as in a pronunciation dictionary."
	),
	"mann": (
		"A professional male announcer from Germany, about 45 years old, native speaker of standard High German "
		"(Hochdeutsch), no foreign accent. Deep, clear, neutral studio voice; precise articulation, calm slow pace, "
		"as in a pronunciation dictionary."
	),
}


def main() -> None:
	torch.set_num_threads(14)
	torch.manual_seed(7)
	start = time.time()
	model = Qwen3TTSModel.from_pretrained(
		snapshot_download(MODEL, local_files_only=True),
		device_map="cpu",
		dtype=torch.float32,
	)
	print("load", round(time.time() - start))
	start = time.time()
	clips, rate = model.generate_voice_design(
		text=[REFERENCE] * 2,
		language=["German"] * 2,
		instruct=list(DESCRIPTIONS.values()),
	)
	for name, clip in zip(DESCRIPTIONS, clips):
		soundfile.write(f"ref_{name}.wav", clip, rate)
		print(name, len(clip) / rate)
	Path("ref.txt").write_text(REFERENCE, encoding="utf-8")
	print("gen", round(time.time() - start))


if __name__ == "__main__":
	main()
