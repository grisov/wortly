# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Decodes MP3 files with the real Media Foundation of Windows. Nothing is played."""

import base64
import ctypes
import importlib
import unittest
import wave

from wortlySupport import REAL_COM, errors, module, players
from wortlySupport.case import AddonTestCase


def hasMediaFoundation():
	try:
		ctypes.OleDLL("mfplat")
		ctypes.OleDLL("mfreadwrite")
	except (AttributeError, OSError):
		return False
	return True


# A fifth of a second of a tone, 440 Hz
TONE = base64.b64decode(
	"//OAxAAAAAAAAAAAAFhpbmcAAAAPAAAACgAAA90AZmZmZmZmZmZmmZmZmZmZmZmZmaKioqKioqKioqKqqqqqqqqqqqqqs7Ozs7Oz"
	"s7Ozs7u7u7u7u7u7u7vExMTExMTExMTEzMzMzMzMzMzMzPf39/f39/f39/f/////////////AAAACkxBTUUzLjEwMARIAAAAAAAA"
	"AAAVCCQDBiEAAZoAAAPdFUXnhwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP/zoMQAF7hirF9PAAEB7/t/"
	"wEPQ9D0PQ9Rx2xWGmN8I+DnBziHlzUb+JSjyJQAdmHh//4A7/Dz//xH4f/4D//oYZ/6H//pHf+h//+CAQAAAeHh4eGAAAAAAeHh4"
	"eGAAAAAAeHh4ekAADxAeHgbAYAFhoDAEAKBAKBQAAAFpJFaSlh4CDJiYkCI9hhqhhJhAWAauLZEx9OGmiTWQDQBIBU524SgCwBb8"
	"F0CiAqIL/ApALCBBtBt/8iHwrEI9Hp3/+Ph8Qj0enD4fHf8qEgaEoSBoS/ggV8AAD2+6IuHAbBFWzstKDwDfyPwlBaurDwDv1q8J"
	"cJLLKg8A79S/BYBFdWoPAO/WrwWYSOrV+ABlsAAL7p/nPvTQ6C9sESkmoAUAcAsSAyBSFY0DZgAG0nEJAICMBVLAoFZWTj7/82DE"
	"zRl5cs8fm1EAEuqYA2HhH7P8EQGGYBvLv8AbFzQuMcqG/8OQ6FQ3Ich3/4/494rarU7C//7HHViGMiuT0F69///5pmmqzoQxkUdg"
	"aUFfLg458FREFQVZ+HwQAYfBAB1MQYFg7wVxKsFVTEFNRTMuMTAwVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
	"VVX/8xDE9gQYPv8BywABVVVVVVVVVVVVVVVVVf/zEMTyAjg69oAAWgVVVVVVVVVVVVVVVVVV//MQxPYCSDr2gANWCVVVVVVVVVVV"
	"VVVVVVX/8xDE+QJQOvaAA1YJVVVVVVVVVVVVVVVVVf/zEMT8Alg69oADVglVVVVVVVVVVVVVVVVV//MQxP8EeELzAU8AAFVVVVVV"
	"VVVVVVVVVVX/81DE+hypOusdmnhIVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
	"VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//MQxPoB4AJ0IcAA"
	"AFVVVVVVVVVVVVVVVVU=",
)


@unittest.skipUnless(REAL_COM and hasMediaFoundation(), "needs Windows with Media Foundation")
class TestMp3(AddonTestCase):
	def setUp(self):
		super().setUp()
		# Special characters of URLs are usual ones in a path
		folder = self.folder / "a#b %20 ю&"
		folder.mkdir()
		self.file = folder / "tone.mp3"
		self.file.write_bytes(TONE)

	def play(self, *files):
		"""Play in the real playback thread and wait for the end."""
		missing = []
		audio = module("audio").GermanAudio()
		audio.play(files, "", "", False, lambda: missing.append(True))
		audio._requests.put(None)
		audio._thread.join(10)
		self.assertFalse(audio._thread.is_alive())
		audio.terminate()

	def test_tone(self):
		self.play(self.file)
		self.assertEqual(errors, [])
		samples = memoryview(bytes(players[0].data)).cast("h")
		self.assertTrue(4410 <= len(samples) < 4410 + 3000, len(samples))
		self.assertGreater(max(samples), 10000)
		middle = samples[1500:1500 + 2205]
		crossings = sum((a < 0) != (b < 0) for a, b in zip(middle, middle[1:]))
		self.assertAlmostEqual(crossings, 88, delta=3)

	def test_wrong_files_do_not_leak(self):
		"""The objects of Windows are released before its library is shut down, also after an error."""
		readMp3 = importlib.import_module(module("audio").__package__ + ".mp3").readMp3
		file = self.folder / "surround.mp3"
		with wave.open(str(file), "wb") as writer:
			writer.setparams((6, 2, 22050, 0, "NONE", ""))
			writer.writeframes(bytes(12 * 2000))
		kernel = ctypes.WinDLL("kernel32")
		kernel.GetCurrentProcess.restype = ctypes.c_void_p

		def countHandles():
			for _number in range(20):
				self.assertRaises(ValueError, readMp3, file)
			count = ctypes.c_ulong()
			kernel.GetProcessHandleCount(ctypes.c_void_p(kernel.GetCurrentProcess()), ctypes.byref(count))
			return count.value

		first = countHandles()
		# Otherwise about 18 handles are left after each file
		self.assertLess(countHandles() - first, 50)

	def test_damaged_file_is_skipped(self):
		for data in (b"", b"not a sound" * 500):
			with self.subTest(data=data[:5]):
				players.clear()
				damaged = self.folder / "damaged.mp3"
				damaged.write_bytes(data)
				self.play(self.folder / "missing.mp3", damaged, self.file)
				self.assertEqual(errors, [])
				self.assertGreater(len(players[0].data), 8000)
