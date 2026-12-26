# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Renders a word with the real German voices of SAPI into memory. Nothing is played."""

import unittest

from wortlySupport import REAL_COM, errors, module, players
from wortlySupport.case import AddonTestCase

voice = module("voice")
VOICES = voice.getGermanVoices() if REAL_COM else []


@unittest.skipUnless(VOICES, "needs Windows with a German voice")
class TestRealVoice(AddonTestCase):
	def assertAudible(self, audio):
		self.assertEqual((audio.channels, audio.rate), (1, 22050))
		# At least a quarter of a second that is not silent
		self.assertGreater(len(audio.data), 22050 // 2)
		self.assertGreater(max(abs(sample) for sample in memoryview(audio.data).cast("h")), 1000)

	def test_every_voice(self):
		renderer = voice.VoiceRenderer()
		for item in VOICES:
			with self.subTest(voice=item.name):
				self.assertAudible(renderer.render("der Arzt", item.id))

	def test_missing_voice_is_replaced(self):
		self.assertAudible(voice.VoiceRenderer().render("die Ärztin", "missing"))

	def test_rendering_in_the_playback_thread(self):
		audio = module("audio").GermanAudio()
		audio.play([], "der Arzt", "", False, lambda: self.fail("no voice"))
		# The thread finishes the request first
		audio._requests.put(None)
		audio._thread.join(10)
		audio.terminate()
		self.assertEqual(errors, [])
		self.assertEqual(players[0].idles, 1)
		self.assertGreater(len(players[0].data), 22050 // 2)
