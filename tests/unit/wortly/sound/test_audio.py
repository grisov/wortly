# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The recordings and their playback, with a fake player and a fake German voice."""

import json
import threading
import wave
from types import SimpleNamespace
from unittest.mock import Mock, patch

from wortlySupport import FakePlayer, errors, module, players, pump, queued
from wortlySupport.case import AddonTestCase

audio, recordings = module("audio"), module("recordings")
Kind, Voice = recordings.RecordingKind, recordings.RecordingVoice


def writeWave(file, data=b"\1\0" * 100, channels=1, width=2, rate=22050):
	with wave.open(str(file), "wb") as writer:
		writer.setparams((channels, width, rate, 0, "NONE", ""))
		writer.writeframes(data)


class TestRecordings(AddonTestCase):
	def setUp(self):
		super().setUp()
		self.setFolder = self.folder / "a1" / "arzt"
		self.setFolder.mkdir(parents=True)

	def describe(self, *names, **changes):
		files = {"arzt": {"word": [{"file": name, "kind": "volunteer"} for name in names]}}
		data = {"format": 1, "set": "a1/arzt", "version": 1, "files": files, **changes}
		(self.setFolder / "audio.json").write_text(json.dumps(data), encoding="utf-8")

	def find(self, wordId="arzt", kind=Kind.WORD, voice=Voice.FEMALE, text="Arzt"):
		return recordings.findRecordings(self.folder, "a1/arzt", wordId, kind, voice, text)

	def test_order_is_kept(self):
		self.describe("b.wav", "a.wav")
		self.assertEqual([file.name for file in self.find()], ["b.wav", "a.wav"])
		self.assertEqual(self.find("kopf"), [])
		self.assertEqual(self.find(kind=Kind.ARTICLE), [])

	def test_no_recordings(self):
		self.assertEqual(self.find(), [])
		self.folder = self.folder / "no"
		self.assertEqual(self.find(), [])

	def test_preferred_voice_goes_first(self):
		candidates = [{"file": "x.wav"}, {"file": "f.wav", "voice": "female"}, {"file": "m.wav", "voice": "male"}]
		self.describe(files={"arzt": {"word": candidates}})
		self.assertEqual([file.name for file in self.find()], ["f.wav", "x.wav", "m.wav"])
		self.assertEqual([file.name for file in self.find(voice=Voice.MALE)], ["m.wav", "x.wav", "f.wav"])

	def test_recording_of_a_changed_sentence_is_not_played(self):
		self.describe(files={"arzt": {"sentence": [{"file": "old.wav", "text": "Alt."}, {"file": "new.wav", "text": "Neu."}]}})
		self.assertEqual([file.name for file in self.find(kind=Kind.SENTENCE, text="Neu.")], ["new.wav"])

	def test_names_cannot_leave_the_folder(self):
		bad = ("../x.wav", "..\\x.wav", "C:\\x.wav", "C:x.wav", "/x.wav", "\\\\host\\x.wav", "x/y.wav", "..", "", ". .", 5, None)
		self.describe(*bad, "good.wav")
		self.assertEqual([file.name for file in self.find()], ["good.wav"])

	def test_wrong_description(self):
		for changes in ({"format": 2}, {"set": "a1/other"}, {"files": []}, {"files": {"arzt": {"word": [5]}}}):
			self.describe(**changes)
			with self.assertRaises(ValueError, msg=changes):
				self.find()
		(self.setFolder / "audio.json").write_bytes(b"\xff")
		with self.assertRaises(ValueError):
			self.find()

	def test_only_supported_files(self):
		file = self.folder / "x.wav"
		writeWave(file, b"\1\0" * 10)
		self.assertEqual(recordings.readWave(file), recordings.Wave(b"\1\0" * 10, 1, 22050))
		writeWave(file, b"\1" * 10, width=1)
		self.assertRaises(ValueError, recordings.readWave, file)
		writeWave(file, b"")
		self.assertRaises(ValueError, recordings.readWave, file)
		file.write_bytes(b"not a wave")
		self.assertRaises(ValueError, recordings.readWave, file)
		file.write_bytes(b"")
		self.assertRaises(ValueError, recordings.readWave, file)


class FakeRenderer:
	"""Stands for the German voice."""

	result = recordings.Wave(b"\2\0" * 50, 1, 22050)
	texts: list = []

	def render(self, text, voiceId):
		self.texts.append((text, voiceId))
		if isinstance(self.result, Exception):
			raise self.result
		return self.result


class TestPlayback(AddonTestCase):
	def setUp(self):
		super().setUp()
		FakeRenderer.texts = []
		self.enterContext(patch.object(audio, "VoiceRenderer", FakeRenderer))
		self.audio = audio.GermanAudio()
		self.addCleanup(self.finish)
		self.unavailable = []

	def finish(self):
		"""Wait for all requests and stop the thread."""
		if self.audio is not None:
			thread = self.audio._thread
			self.audio._requests.put(None)
			thread.join(5)
			self.audio.terminate()
			self.assertFalse(thread.is_alive())
			self.audio = None

	def play(self, *files, isSlow=False):
		self.audio.play(files, "Arzt", "voice", isSlow, lambda: self.unavailable.append(threading.current_thread()))

	def test_first_readable_recording(self):
		broken, good = self.folder / "broken.wav", self.folder / "good.wav"
		broken.write_bytes(b"RIFF")
		writeWave(good, b"\3\0" * 9000)
		self.play(self.folder / "missing.wav", broken, good)
		self.finish()
		self.assertEqual(players[0].data, b"\3\0" * 9000)
		self.assertEqual(players[0].format, (1, 22050, 16, "default"))
		self.assertEqual(players[0].idles, 1)
		self.assertEqual(FakeRenderer.texts, [])

	def test_german_voice_without_recordings(self):
		self.play(self.folder / "missing.wav")
		self.finish()
		self.assertEqual(FakeRenderer.texts, [("Arzt", "voice")])
		self.assertEqual(players[0].data, FakeRenderer.result.data)
		self.assertEqual(self.unavailable, [])

	def test_without_a_voice_the_main_thread_is_told(self):
		for result in (None, OSError("broken voice")):
			with patch.object(FakeRenderer, "result", result):
				self.play()
				# Waits for the request before it is checked whether it is still current
				self.waitForQueue()
				pump()
		self.assertEqual(self.unavailable, [threading.current_thread()] * 2)
		self.assertEqual(players, [])

	def test_slow_playback(self):
		slow = recordings.Wave(b"\5\0" * 80, 1, 22050)
		with patch.object(audio, "slowDown", return_value=slow) as slowDown:
			self.play()
			self.play(isSlow=True)
			self.finish()
		slowDown.assert_called_once_with(FakeRenderer.result)
		self.assertTrue(players[0].data.endswith(slow.data))

	def test_usual_tempo_if_it_cannot_be_slow(self):
		# There is no library of NVDA in the tests
		self.play(isSlow=True)
		self.finish()
		self.assertEqual(players[0].data, FakeRenderer.result.data)
		self.assertEqual(errors, ["Unable to play slowly"])
		errors.clear()

	def waitForQueue(self):
		for _number in range(500):
			if queued:
				return
			threading.Event().wait(0.01)
		self.fail("nothing is queued")

	def test_stopped_request_does_not_fall_back(self):
		with patch.object(FakeRenderer, "result", None):
			self.play()
			self.waitForQueue()
			self.audio.stop()
			pump()
		self.assertEqual(self.unavailable, [])

	def test_cancelled_speech_stops_the_playback(self):
		started, stopped = threading.Event(), threading.Event()

		def feed(player, data):
			player.data += data
			started.set()
			stopped.wait(5)

		with patch.object(FakePlayer, "feed", feed), patch.object(
			FakeRenderer, "result", recordings.Wave(b"\2\0" * 220500, 1, 22050),
		):
			self.play()
			self.assertTrue(started.wait(5))
			module("speaker").speech.cancelSpeech()
			self.assertEqual(players[0].stops, 1)
			stopped.set()
			self.finish()
		self.assertEqual(len(players[0].data), 4410)
		self.assertEqual(players[0].idles, 0)

	def test_failing_device_does_not_stop_the_thread(self):
		failed = threading.Event()

		def feed(player, data):
			failed.set()
			raise OSError("no device")

		with patch.object(FakePlayer, "feed", feed):
			self.play()
			self.assertTrue(failed.wait(5))
		self.play()
		self.finish()
		self.assertEqual((len(players), players[1].data), (2, FakeRenderer.result.data))

	def test_failure_to_stop_the_device_does_not_reach_the_training(self):
		self.audio._player = player = Mock()
		player.stop.side_effect = OSError("no device")
		self.audio.stop()
		self.play()
		self.finish()
		self.assertGreaterEqual(player.stop.call_count, 2)
		self.assertEqual(players[0].data, FakeRenderer.result.data)

	def test_terminate_unregisters(self):
		handlers = module("audio").pre_speechCanceled.handlers
		self.assertEqual(len(handlers), 1)
		self.finish()
		self.assertEqual(handlers, [])


class TestVoices(AddonTestCase):
	def test_broken_voice_is_skipped(self):
		voice = module("voice")

		def createToken(name, **description):
			return SimpleNamespace(Id=name, GetDescription=Mock(**description))

		tokens = [
			createToken("broken", side_effect=OSError("no description")),
			createToken("good", return_value="Hedda"),
		]
		category = Mock()
		category.EnumerateTokens.return_value = SimpleNamespace(Count=2, Item=tokens.__getitem__)
		with patch.object(voice, "_createObject", lambda name: category), patch.object(voice, "VOICE_CATEGORIES", ("x",)):
			self.assertEqual(voice.getGermanVoices(), [("good", "Hedda")])
