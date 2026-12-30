# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""What the user hears and reads during the training."""

import unittest
from dataclasses import replace
from unittest.mock import patch

from wortlySupport import REAL_CONFIGOBJ, CallbackCommand, LangChangeCommand, RateCommand, brailled, copied, finishSpeaking, module, options, refreshed, runDelayed, spoken, state
from wortlySupport.case import ARZT, FIEBER, GEHEN, HELFEN, KOEPFE, PRAXIS, AddonTestCase, FakeAudio, makeWord

trainerModule, speakerModule, words = module("trainer"), module("speaker"), module("texts.words")
Session, exercises = module("session").Session, module("exercises")
Progress, Storage = module("repetition").Progress, module("storage").Storage


class FakeView:
	"""Stands for the training window."""

	def __init__(self):
		self.question = self.result = self.answer = ""
		self.isFinished = self.isChecked = False

	def showQuestion(self, question, answerLabel):
		self.label = answerLabel
		self.question, self.result, self.answer = question, "", ""

	def setChecked(self, isChecked):
		self.isChecked = isChecked

	def showResult(self, result):
		self.result = result

	def setAnswerLabel(self, answerLabel):
		isChanged, self.label = answerLabel != self.label, answerLabel
		return isChanged

	def setAnswer(self, answer):
		self.answer = answer

	def getAnswer(self):
		return self.answer

	def finish(self):
		self.isFinished = True


class TrainerTestCase(AddonTestCase):
	def start(self, exercise, *words, finish=True, isDaily=False, withCorrection=False):
		self.view, self.audio, self.progress = FakeView(), FakeAudio(), Progress()
		self.session = Session(exercise.ask("a1/arzt", words), self.progress, withCorrection=withCorrection)
		storage = Storage(self.folder / "wortly")
		self.trainer = trainerModule.Trainer(
			self.session, self.view, speakerModule.Speaker(self.audio, {}, "uk"), storage, self.progress, None if isDaily else exercise,
		)
		self.trainer.start()
		runDelayed()
		if finish:
			finishSpeaking()

	def do(self, action, *args):
		"""Run an action to the end of its speech and return what is spoken, shown in braille and played."""
		spoken.clear()
		brailled.clear()
		self.audio.played.clear()
		action(*args)
		finishSpeaking()
		return self.speech(), " ".join(brailled), list(self.audio.played)

	@staticmethod
	def speech():
		return " ".join(item for sequence in spoken for item in sequence if isinstance(item, str))

	def answer(self, text):
		self.view.answer = text
		return self.do(self.trainer.proceed)


class TestRepeatedQuestion(TrainerTestCase):
	def test_exercise_is_named_only_in_the_daily_training(self):
		names = {exercises.WORD_BY_EAR: "Dictation.", exercises.ARTICLE_BY_EAR: "Dictation with the article.", exercises.DE_TO_UK: "From German."}
		for exercise, name in names.items():
			self.start(exercise, ARZT, FIEBER, isDaily=True)
			for _number in range(2):
				speech, braille, played = self.do(self.trainer.repeatQuestion)
				self.assertTrue(speech.startswith(name), speech)
				self.assertTrue(braille.startswith(name), braille)
				self.assertEqual(played, ["Arzt"])
			self.answer("x")
			# The next question of the same exercise
			self.assertNotIn(name, self.do(self.trainer.proceed)[0])
			self.start(exercise, ARZT)
			self.assertNotIn(name, self.do(self.trainer.repeatQuestion)[0])


ARZT_WITH_PLURAL = makeWord("arzt", "Arzt", "лікар", article=("der",), plural="Ärzte", pluralAlso=("Ärztes",))


class TestAnswerIsNotRevealed(TrainerTestCase):
	def everythingBeforeTheAnswer(self, exercise, word):
		"""Everything told or shown before the answer in lower case, and separately the played words."""
		self.start(exercise, word)
		texts = [self.speech(), *brailled, self.view.question]
		allPlayed = list(self.audio.played)
		texts += [exercise.name, exercise.answerLabel]
		for action in (
			self.trainer.repeatQuestion,
			self.trainer.pronounce,
			self.trainer.spellAnswer,
			self.trainer.reportProgress,
		):
			speech, braille, played = self.do(action)
			texts += [speech, braille]
			allPlayed += played
		return " | ".join(texts).lower(), allPlayed

	def test_translation_into_german(self):
		text, played = self.everythingBeforeTheAnswer(exercises.UK_TO_DE, ARZT)
		self.assertIn("лікар", text)
		self.assertNotIn("arzt", text)
		self.assertEqual(played, [])

	def test_translation_into_ukrainian(self):
		text, played = self.everythingBeforeTheAnswer(exercises.DE_TO_UK, ARZT)
		self.assertIn("arzt", text)
		self.assertNotIn("der arzt", text)
		self.assertNotIn("лікар", text)
		self.assertEqual(played, ["Arzt"] * 3)

	def test_missing_letters(self):
		for _number in range(20):
			text, played = self.everythingBeforeTheAnswer(exercises.MISSING_LETTERS, ARZT)
			self.assertIn("лікар. a", text)
			self.assertIn("_", self.view.question)
			self.assertNotIn("arzt", text)
			self.assertNotIn("a, r, z, t", text)
			self.assertEqual(played, [])

	def test_dictation(self):
		text, played = self.everythingBeforeTheAnswer(exercises.WORD_BY_EAR, FIEBER)
		self.assertNotIn("fieber", text)
		self.assertNotIn("температура", text)
		self.assertNotRegex(text, r"\bdas\b")
		self.assertEqual(played, ["Fieber"] * 3)

	def test_plural(self):
		text, played = self.everythingBeforeTheAnswer(exercises.PLURAL, ARZT_WITH_PLURAL)
		self.assertIn("лікар. der arzt", text)
		self.assertNotIn("ärzt", text)
		self.assertEqual(played, ["der Arzt"] * 3)

	def test_article_by_ear(self):
		text, played = self.everythingBeforeTheAnswer(exercises.ARTICLE_BY_EAR, FIEBER)
		self.assertNotIn("fieber", text)
		self.assertNotIn("температура", text)
		self.assertNotRegex(text, r"\bdas\b")
		self.assertEqual(played, ["Fieber"] * 3)

	def test_article_from_translation(self):
		text, played = self.everythingBeforeTheAnswer(exercises.ARTICLE_TRANSLATION, FIEBER)
		self.assertIn("температура (підвищена)", text)
		self.assertNotIn("fieber", text)
		self.assertNotRegex(text, r"\bdas\b")
		self.assertEqual(played, [])

	def test_forms_of_a_verb(self):
		text, played = self.everythingBeforeTheAnswer(exercises.VERB_FORMS, GEHEN)
		self.assertIn("йти. gehen", text)
		for form in ("geht", "ging", "gegangen", "ist"):
			self.assertNotRegex(text, rf"\b{form}\b")
		self.assertEqual(played, ["gehen"] * 3)
		for exercise, answer in (
			(exercises.CONJUGATION_PRESENT, "gehe"),
			(exercises.CONJUGATION_PRETERITE, "ging"),
			(exercises.CONJUGATION_PERFECT, "gegangen"),
			(exercises.CONJUGATION_FUTURE, "werde"),
		):
			text, played = self.everythingBeforeTheAnswer(exercise, GEHEN)
			self.assertNotRegex(text, rf"\b{answer}\b")
			self.assertEqual(played, ["gehen"] * 3)


class TestFeedback(TrainerTestCase):
	def test_three_forms(self):
		kinds = []

		def find(_folder, _setId, _wordId, kind, _voice, _text):
			kinds.append(kind.value)
			return []

		label, right = " The right answer:", "geht, ging, ist gegangen"
		for answer, expected in (
			("geht ging gegangen", "Right."),
			("geht, gang, ist gegangen", "Wrong. Preterite. Wrong letter: i is needed instead of a, letter 2."),
			("geht, ging, hat gegangen", "Wrong. Auxiliary verb: ist is needed instead of hat."),
			("geht, ging", "Wrong. Participle is missing: gegangen."),
			("", ""),
		):
			self.start(exercises.VERB_FORMS, GEHEN)
			with patch.object(speakerModule, "findRecordings", find):
				speech, braille, played = self.answer(answer)
			isRight = expected == "Right."
			self.assertEqual(speech, expected if isRight else (expected + label).strip())
			self.assertEqual(braille, expected if isRight else f"{expected}{label} {right}".strip())
			self.assertEqual(played, [right])
		self.assertEqual(kinds, ["forms"] * 5)
		self.assertEqual(self.do(self.trainer.spellAnswer)[1], right)

	def test_auxiliary_verb_is_explained_without_letters(self):
		self.start(exercises.CONJUGATION_PERFECT, replace(GEHEN, forms={**GEHEN.forms, "auxiliary": "haben"}))
		self.assertIn("Auxiliary verb: habe is needed instead of haben.", self.answer("haben gegangen")[0])

	def test_conjugation(self):
		self.start(exercises.CONJUGATION_PRETERITE, GEHEN)
		self.assertEqual(self.view.question, "йти. gehen, Präteritum, ich")
		self.answer("ich ging")
		self.assertEqual(
			self.do(self.trainer.proceed),
			("йти. preterite, you, one person.", "йти. gehen, Präteritum, du", ["gehen"]),
		)
		with patch.object(speakerModule, "findRecordings", return_value=[]) as find:
			self.assertEqual(
				self.answer("ging"),
				(
					"Wrong. Preterite. Missing letter: s, letter 5. Missing letter: t, letter 6. The right answer:",
					"Wrong. Preterite. Missing letter: s, letter 5. Missing letter: t, letter 6. The right answer: du gingst",
					["du gingst"],
				),
			)
		# A recording of this very form is looked for
		self.assertEqual([(str(call.args[3]), call.args[5]) for call in find.call_args_list], [("conjugation", "du gingst")])
		self.assertEqual(words.getHardWords(self.session.hardQuestions), ["du gingst - йти, 1 mistake"])
		self.do(self.trainer.proceed)
		self.assertTrue(self.answer("du ging")[0].startswith("Wrong. Pronoun: er/sie/es is needed instead of du. The right"))

	def test_right_answer(self):
		self.start(exercises.UK_TO_DE, ARZT)
		self.assertEqual(self.answer("Arzt"), ("Right.", "Right.", ["der Arzt"]))
		self.assertEqual(self.view.result, "Right.")

	def test_remarks_to_a_right_answer(self):
		self.start(exercises.UK_TO_DE, ARZT)
		self.assertIn("capital letter", self.answer("arzt")[0])
		self.start(exercises.UK_TO_DE, ARZT)
		self.assertEqual(
			self.answer("die Arzt")[0], "Right. Wrong article: der is needed instead of die.",
		)
		self.start(exercises.UK_TO_DE, ARZT)
		speech, braille, played = self.answer("Doktor")
		self.assertEqual(speech, "Right. It is a synonym, the word being learned:")
		self.assertTrue(braille.endswith("the word being learned: der Arzt"))
		self.assertEqual(played, ["der Arzt"])

	def test_article_of_a_synonym(self):
		for answer, expected in (
			("die Ordination", "Right. It is a synonym, the word being learned:"),
			(
				"das Ordination",
				"The word is right, the article is not. Wrong article: die Ordination is needed instead of das. "
				"It is a synonym, the word being learned:",
			),
			(
				"Ordination",
				"The word is right, the article is not. The article is missing: die Ordination. "
				"It is a synonym, the word being learned:",
			),
		):
			self.start(exercises.ARTICLE_TRANSLATION, PRAXIS)
			speech, braille, played = self.answer(answer)
			self.assertEqual((speech, braille, played), (expected, f"{expected} die Praxis", ["die Praxis"]))

	def test_missing_space_after_the_article(self):
		self.start(exercises.ARTICLE_BY_EAR, ARZT)
		self.assertEqual(
			self.answer("derArzt")[0],
			"The article is right, the word is not. The space between the article and the noun is missing. "
			"The right answer:",
		)

	def test_letter_of_another_alphabet(self):
		self.start(exercises.DE_TO_UK, ARZT)
		self.assertIn("Latin keyboard layout: letter 2 must be the Cyrillic і.", self.answer("лiкар")[0])
		self.start(exercises.UK_TO_DE, ARZT)
		self.assertIn("Cyrillic keyboard layout: letter 1 must be the German a.", self.answer("\u0410rzt")[0])

	def test_answer_revealed_by_hints(self):
		self.start(exercises.UK_TO_DE, ARZT)
		for _number in range(4):
			self.do(self.trainer.hint)
		text = "Right. But the hints told the whole answer, so the word will come back."
		self.assertEqual(self.answer("Arzt"), (text, text, ["der Arzt"]))
		self.start(exercises.ARTICLE_BY_EAR, ARZT)
		self.do(self.trainer.hint)
		text = "Right. But the hint told the article, so the word will come back."
		self.assertEqual(self.answer("der Arzt")[0], text)
		self.start(exercises.ARTICLE_BY_EAR, ARZT)
		self.do(self.trainer.hint)
		self.assertTrue(self.answer("die Arzt")[0].startswith("The word is right, the article is not. Wrong article"))

	def test_answer_that_cannot_be_written_to_the_history(self):
		self.start(exercises.UK_TO_DE, ARZT)
		self.assertTrue(self.answer("Arz\ud800t")[0].startswith("Wrong."))
		self.assertEqual(Storage(self.folder / "wortly").load().cards, self.progress.cards)

	def test_forgotten_umlaut(self):
		self.start(exercises.UK_TO_DE, KOEPFE)
		speech, braille, played = self.answer("Kopfe")
		self.assertEqual(
			speech, "Wrong. Forgotten umlaut: o umlaut instead of o, letter 2. The right answer:",
		)
		self.assertEqual(
			braille, "Wrong. Forgotten umlaut: ö instead of o, letter 2. The right answer: die Köpfe",
		)
		self.assertEqual(played, ["die Köpfe"])

	def test_article_and_word(self):
		for answer, expected in (
			("der Arzt", "Right."),
			("die Arzt", "The word is right, the article is not. Wrong article: der is needed instead of die."),
			("Arzt", "The word is right, the article is not. The article is missing: der."),
			("der Arz", "The article is right, the word is not. Missing letter: t, letter 4."),
			("das Kopf", "Wrong. Wrong article: der is needed instead of das."),
		):
			self.start(exercises.ARTICLE_BY_EAR, ARZT)
			speech, _braille, played = self.answer(answer)
			self.assertEqual(speech.removesuffix(" The right answer:"), expected)
			self.assertEqual(played, ["der Arzt"])

	def test_empty_answer_shows_the_right_one(self):
		self.start(exercises.ARTICLE_TRANSLATION, ARZT)
		self.assertEqual(self.answer(""), ("The right answer:", "The right answer: der Arzt", ["der Arzt"]))
		self.start(exercises.DE_TO_UK, ARZT)
		text = "The right answer: лікар, доктор"
		self.assertEqual(self.answer(" "), (text, text, []))
		self.assertEqual(self.session.mistakeCount, 1)

	def test_mistake_in_one_of_the_translations(self):
		self.start(exercises.DE_TO_UK, ARZT)
		self.assertEqual(
			self.answer("дктор")[0],
			"Wrong. It seems you mean доктор. Missing letter: о, letter 2. The right answer: лікар, доктор",
		)

	def test_word_with_gaps_is_spelled(self):
		with patch.object(module("exercises.words"), "chooseGaps", lambda _text: (1, 2)):
			self.start(exercises.MISSING_LETTERS, KOEPFE)
			self.assertEqual(self.view.question, "голови. K__fe")
			expected = ("голови. capital k, gap, gap, f, e", "голови. K__fe", [])
			self.assertEqual(self.do(self.trainer.repeatQuestion), expected)
			speech, braille, _played = self.do(self.trainer.hint)
			self.assertEqual(speech, "One more gap is filled: capital k, o umlaut, gap, f, e")
			self.assertEqual(braille, "One more gap is filled: Kö_fe")
			self.assertEqual(self.answer("Köpfe"), ("Right.", "Right.", ["die Köpfe"]))

	def test_plural(self):
		for answer, expected in (
			("Ärzte", "Right."),
			("die Ärzte", "Right."),
			("Ärztes", "Right."),
			("der Ärzte", "Right. Wrong article: die is needed instead of der."),
			("Arzte", "Wrong. Forgotten umlaut: Ä instead of a, letter 1. The right answer: die Ärzte"),
			("", "The right answer: die Ärzte"),
		):
			self.start(exercises.PLURAL, ARZT_WITH_PLURAL)
			_speech, braille, played = self.answer(answer)
			self.assertEqual((braille.replace("ä", "Ä"), played), (expected, ["die Ärzte"]))
		self.assertEqual(self.do(self.trainer.spellAnswer)[1], "die Ärzte")
		self.assertEqual(self.do(self.trainer.pronounce)[2], ["die Ärzte"])
		# The translation is spoken before the singular is played
		self.assertEqual(self.do(self.trainer.proceed), ("лікар.", "лікар. der Arzt", ["der Arzt"]))

	def test_dictation_does_not_offer_a_synonym(self):
		self.start(exercises.WORD_BY_EAR, ARZT)
		self.assertEqual(self.answer("Arzt"), ("Right.", "Right.", ["der Arzt"]))

	def test_rare_translation_is_not_told(self):
		word = makeWord("w", "Freund", "друг", "приятель", article=("der",), translationsAlso=("товариш",))
		for answer, expected in (
			("товариш", "Right."),
			("стіл", "Wrong. The right answer: друг, приятель"),
			("товарш", "Wrong. It seems you mean товариш. Missing letter: и, letter 6. The right answer: друг, приятель"),
		):
			self.start(exercises.DE_TO_UK, word)
			self.assertEqual(self.answer(answer)[1], expected)

	def test_spelling_and_pronunciation_after_the_answer(self):
		self.start(exercises.UK_TO_DE, KOEPFE)
		self.answer("Köpfe")
		speech, braille, _played = self.do(self.trainer.spellAnswer)
		self.assertEqual(speech, "d, i, e, space, capital k, o umlaut, p, f, e")
		self.assertEqual(braille, "die Köpfe")
		self.assertEqual(self.do(self.trainer.pronounce)[2], ["die Köpfe"])
		self.assertIn("already", self.do(self.trainer.hint)[0])

	def test_second_request_is_slow(self):
		self.start(exercises.WORD_BY_EAR, KOEPFE)
		slow = self.audio.slow
		for action, expected in (
			(self.trainer.pronounce, False), (self.trainer.pronounce, True), (self.trainer.pronounce, False),
			(self.trainer.repeatQuestion, False), (self.trainer.pronounce, False), (self.trainer.pronounce, True),
			# The answer is played after it is checked
			(self.trainer.proceed, False), (self.trainer.pronounce, False), (self.trainer.pronounce, True),
		):
			slow.clear()
			self.do(action)
			self.assertEqual(slow, [expected])

	def test_checked_answer_begins_at_the_usual_tempo(self):
		self.start(exercises.DE_TO_UK, GEHEN)
		self.do(self.trainer.pronounce)
		self.answer("йти")
		self.audio.slow.clear()
		self.do(self.trainer.pronounce)
		self.do(self.trainer.pronounce)
		self.assertEqual(self.audio.slow, [False, True])

	def test_nvda_speaks_slowly_without_a_german_voice(self):
		self.start(exercises.WORD_BY_EAR, KOEPFE)
		self.audio.isAvailable = False
		self.do(self.trainer.pronounce)
		self.assertFalse(any(isinstance(item, RateCommand) for item in spoken[-1]))
		self.do(self.trainer.pronounce)
		self.assertEqual([item.value for item in spoken[-1] if isinstance(item, RateCommand)], [0.65, 1])

	def test_hint(self):
		self.start(exercises.UK_TO_DE, KOEPFE)
		self.do(self.trainer.hint)
		self.assertEqual(self.do(self.trainer.hint)[:2], ("Begins with: capital k, o umlaut", "Begins with: Kö"))

	def test_warning_about_unsaved_progress_is_told_once(self):
		self.start(exercises.UK_TO_DE, ARZT, HELFEN)
		with patch.object(Storage, "save", return_value=False):
			self.assertIn("can't be saved", self.answer("Arzt")[0])
			self.do(self.trainer.proceed)
			self.assertNotIn("can't be saved", self.answer("helfen")[0])

	def test_last_answers_are_saved_again_at_the_end(self):
		self.start(exercises.DE_TO_UK, ARZT)
		storage = module("storage").Storage(self.folder / "wortly")
		with patch.object(Storage, "_write", side_effect=PermissionError("locked")):
			self.answer("знахар")
			self.do(self.trainer.changeOwnAnswer)
		self.assertEqual((storage.load().toData(), storage.loadOwnAnswers().toData()), ({}, {}))
		self.trainer.close()
		self.assertEqual(storage.load().toData(), self.progress.toData())
		self.assertEqual(storage.loadOwnAnswers().toData(), self.session.own.toData())
		self.assertTrue(self.session.own.toData())

	def test_files_are_written_only_when_needed(self):
		self.start(exercises.UK_TO_DE, ARZT)
		with patch.object(Storage, "_write") as write:
			self.answer("Arzt")
			self.assertEqual([call.args[0].name for call in write.call_args_list], ["progress.json"])
			self.trainer.close()
			write.assert_called_once()


class TestCorrection(TrainerTestCase):
	"""The right answer is typed after a mistake."""

	LABEL = "Type the right &answer:"

	def startMistake(self, exercise, *words, answer="x"):
		self.start(exercise, *words, withCorrection=True)
		return self.answer(answer)

	def history(self):
		return (self.folder / "wortly" / "history.jsonl").read_text(encoding="utf-8").splitlines()

	def test_german_answer(self):
		result = self.startMistake(exercises.ARTICLE_BY_EAR, ARZT, FIEBER, answer="der Arz")
		text = "The article is right, the word is not. Missing letter: t, letter 4. Type the right answer:"
		self.assertEqual(result, (text, f"{text} der Arzt", ["der Arzt"]))
		self.assertEqual((self.view.label, self.view.answer, self.view.isChecked), (self.LABEL, "", False))
		self.assertEqual(self.view.result, f"{text} der Arzt")
		self.assertEqual(len(refreshed), 1)
		# Empty: it is only told again, the explanation stays
		again = ("Type the right answer:", "Type the right answer: der Arzt", ["der Arzt"])
		self.assertEqual(self.answer(" "), again)
		self.assertEqual((self.view.result, self.view.answer), (f"{text} der Arzt", ""))
		wrong = "The word is right, the article is not. Wrong article: der is needed instead of die. Type the right answer:"
		self.assertEqual(self.answer("die Arzt"), (wrong, f"{wrong} der Arzt", ["der Arzt"]))
		self.assertEqual((self.view.result, self.view.label, self.view.answer), (f"{wrong} der Arzt", self.LABEL, ""))
		self.assertEqual(self.answer("der Arzt"), ("Right.", "Right.", ["der Arzt"]))
		self.assertEqual((self.view.label, self.view.isChecked), (exercises.ARTICLE_BY_EAR.answerLabel, True))
		self.assertEqual(len(refreshed), 2)
		self.do(self.trainer.proceed)
		self.assertEqual((self.session.word, self.view.label), (FIEBER, exercises.ARTICLE_BY_EAR.answerLabel))
		self.assertEqual(len(self.history()), 2)

	def test_ukrainian_answer_is_spoken(self):
		text = "Wrong. Type the right answer: лікар, доктор"
		self.assertEqual(self.startMistake(exercises.DE_TO_UK, ARZT), (text, text, []))
		again = "Type the right answer: лікар, доктор"
		self.assertEqual(self.answer(""), (again, again, []))
		self.assertEqual(self.answer("доктор"), ("Right.", "Right.", []))

	def test_missing_word(self):
		"""The right answer is told with the sentence, so the message tells that only the word is to be typed."""
		word = replace(HELFEN, de="Sprache", type="noun", article=("die",), example={"de": "Ich lerne Sprachen.", "translation": "Я вчу мови.", "form": "Sprachen"})
		speech, braille, played = self.startMistake(exercises.SENTENCE_GAP, word)
		self.assertEqual(speech, "Wrong. Type the right answer, the missing word:")
		self.assertTrue(braille.endswith("the missing word: Sprachen. Ich lerne Sprachen."), braille)
		self.assertEqual((played, self.view.label), (["Ich lerne Sprachen."], "Type the right &answer, the missing word:"))
		self.assertEqual(self.answer("Sprachen")[0], "Right.")

	def test_nothing_typed_at_first(self):
		self.assertEqual(
			self.startMistake(exercises.UK_TO_DE, ARZT, answer=""),
			("Type the right answer:", "Type the right answer: der Arzt", ["der Arzt"]),
		)
		self.assertEqual(self.session.mistakeCount, 1)

	def test_audio_waits_for_the_message(self):
		self.startMistake(exercises.UK_TO_DE, ARZT)
		for answer in ("Azt", ""):
			self.audio.played.clear()
			self.view.answer = answer
			self.trainer.proceed()
			self.assertEqual(self.audio.played, [])
			finishSpeaking()
			self.assertEqual(self.audio.played, ["der Arzt"])

	def test_explanation_that_was_not_heard_is_repeated(self):
		"""Enter pressed twice: NVDA stops the speech with every key."""
		for exercise, answer, text, played in (
			(exercises.UK_TO_DE, "Arz", "Wrong. Missing letter: t, letter 4. Type the right answer:", ["der Arzt"]),
			(exercises.DE_TO_UK, "x", "Wrong. Type the right answer: лікар, доктор", []),
		):
			self.start(exercise, ARZT, withCorrection=True)
			self.view.answer = answer
			self.trainer.proceed()
			callback = spoken[-1][-1]
			for _number in range(2):
				spoken.clear()
				self.view.answer = ""
				self.trainer.proceed()
				callback.run()
				self.assertEqual((self.speech(), self.audio.played), (text, []) if played else (text, ["Arzt"]))
			finishSpeaking()
			self.assertEqual(self.audio.played[-len(played):] if played else [], played)
			self.assertEqual((self.session.mistakeCount, self.session.isCorrecting), (1, True))
			# Heard to the end, so only the answer is told now
			self.assertTrue(self.answer("")[0].startswith("Type the right answer:"))
			self.view.answer = "x"
			self.trainer.proceed()
			# Asked for the answer itself
			self.do(self.trainer.hint)
			self.assertTrue(self.answer("")[0].startswith("Type the right answer:"))

	def test_recall_with_a_hint(self):
		self.startMistake(exercises.UK_TO_DE, ARZT)
		self.answer("Arzt")
		self.do(self.trainer.proceed)
		self.do(self.trainer.hint)
		text = "Right. But with a hint, so the word will come back."
		self.assertEqual(self.answer("Arzt")[:2], (text, text))
		self.do(self.trainer.proceed)
		self.assertEqual(self.answer("Arzt")[0], "Right.")
		self.do(self.trainer.proceed)
		self.assertTrue(self.view.isFinished)

	def test_synonym_with_a_wrong_article(self):
		speech, braille, _played = self.startMistake(exercises.ARTICLE_TRANSLATION, PRAXIS, answer="das Ordination")
		self.assertTrue(speech.endswith("die Ordination is needed instead of das. Type the right answer:"), speech)
		self.assertTrue(braille.endswith("Type the right answer: die Praxis"), braille)
		self.assertTrue(self.answer("die Ordination")[0].startswith("Right. It is a synonym"))

	def test_keys(self):
		self.startMistake(exercises.MISSING_LETTERS, KOEPFE, answer="Kopfe")
		result = self.view.result
		self.view.answer = "Kö"
		self.assertEqual(self.do(self.trainer.repeatQuestion)[1], self.view.question)
		self.assertEqual(self.do(self.trainer.pronounce)[2], ["die Köpfe"])
		self.assertEqual(
			self.do(self.trainer.hint), ("Type the right answer:", "Type the right answer: die Köpfe", ["die Köpfe"]),
		)
		self.assertEqual(self.do(self.trainer.spellAnswer)[1], "die Köpfe")
		self.assertIn("Mistakes: 1.", self.do(self.trainer.reportProgress)[0])
		self.do(self.trainer.copyReport)
		self.assertIn("My answer: Kopfe\r\n", copied[0])
		self.assertIn("Only another translation", self.do(self.trainer.changeOwnAnswer)[0])
		# What is already typed stays
		self.assertEqual((self.view.answer, self.view.result, self.session.isCorrecting), ("Kö", result, True))

	def test_own_answer(self):
		self.startMistake(exercises.DE_TO_UK, ARZT, answer="медик")
		self.answer("лкар")
		self.view.answer = "лік"
		self.assertEqual(self.do(self.trainer.changeOwnAnswer)[0], "Saved as a right answer: медик. Right.")
		self.assertEqual(self.view.answer, "медик")
		self.assertEqual((self.view.label, self.view.isChecked), (exercises.DE_TO_UK.answerLabel, True))
		saved = Storage(self.folder / "wortly").load().cards
		self.assertEqual([(card.box, card.mistakes) for card in saved.values()], [(1, 0)])
		speech = self.do(self.trainer.changeOwnAnswer)[0]
		self.assertTrue(speech.endswith("Wrong. Type the right answer: лікар, доктор"), speech)
		self.assertEqual((self.view.label, self.view.isChecked, self.view.answer), (self.LABEL, False, ""))
		self.do(self.trainer.changeOwnAnswer)
		self.do(self.trainer.proceed)
		self.assertTrue(self.view.isFinished)

	def test_put_off_is_told_after_the_correction(self):
		text = "Enough for today: this question will come back tomorrow."
		self.startMistake(exercises.UK_TO_DE, ARZT)
		for _number in range(5):
			self.assertNotIn(text, self.answer("x")[0])
		self.assertEqual(self.answer("Arzt"), (f"Right. {text}", f"Right. {text}", ["der Arzt"]))
		self.do(self.trainer.proceed)
		self.assertTrue(self.view.isFinished)

	def test_put_off_without_the_correction(self):
		text = "Enough for today: this question will come back tomorrow."
		for answer, expected in (("x", f"Wrong. {text} The right answer:"), ("", f"{text} The right answer:")):
			self.start(exercises.UK_TO_DE, ARZT)
			for _number in range(5):
				self.assertNotIn(text, self.answer(answer)[0])
				self.do(self.trainer.proceed)
			self.assertEqual(self.answer(answer), (expected, f"{expected} der Arzt", ["der Arzt"]))

	def test_put_off_after_hints(self):
		self.start(exercises.UK_TO_DE, ARZT)
		for _number in range(6):
			for _letter in "Arzt":
				self.trainer.hint()
			speech = self.answer("Arzt")[0]
			self.do(self.trainer.proceed)
		self.assertEqual(speech, "Right. Enough for today: this question will come back tomorrow.")

	def test_wrong_copy_is_saved_and_the_window_is_closed(self):
		self.startMistake(exercises.UK_TO_DE, ARZT)
		self.answer("Azt")
		self.trainer.close()
		card, = Storage(self.folder / "wortly").load().cards.values()
		self.assertEqual((card.box, card.isMistaken, card.mistakes), (0, True, 2))
		self.assertEqual(len(self.history()), 1)


class TestFlow(TrainerTestCase):
	def test_progress_is_saved_after_every_answer(self):
		self.start(exercises.UK_TO_DE, ARZT, HELFEN)
		self.answer("Arzt")
		self.assertEqual(Storage(self.folder / "wortly").load().cards, self.progress.cards)
		self.assertTrue((self.folder / "wortly" / "history.jsonl").exists())

	def test_the_end(self):
		self.start(exercises.UK_TO_DE, ARZT)
		self.answer("Arzt")
		self.assertFalse(self.view.isFinished)
		self.trainer.proceed()
		self.assertTrue(self.view.isFinished)

	def test_next_question(self):
		self.start(exercises.DE_TO_UK, ARZT, HELFEN)
		self.answer("лікар")
		self.assertEqual(self.do(self.trainer.proceed), ("", "helfen", ["helfen"]))
		self.assertEqual((self.view.question, self.view.result), ("helfen", ""))
		self.answer("допомогти")

	def test_audio_waits_for_the_speech(self):
		self.start(exercises.ARTICLE_BY_EAR, ARZT, finish=False)
		self.assertEqual(self.audio.played, [])
		self.assertIsInstance(spoken[-1][-1], CallbackCommand)
		finishSpeaking()
		self.assertEqual(self.audio.played, ["Arzt"])

	def test_audio_of_an_older_message_is_not_played(self):
		self.start(exercises.ARTICLE_BY_EAR, ARZT, finish=False)
		callback = spoken[-1][-1]
		self.do(self.trainer.reportProgress)
		callback.run()
		self.assertEqual(self.audio.played, [])
		self.trainer.close()

	def test_next_question_is_not_played_by_the_old_feedback(self):
		for isFocusMoving in (True, False):
			self.start(exercises.ARTICLE_TRANSLATION, ARZT, FIEBER)
			self.view.answer = "der Arzt"
			self.trainer.proceed()
			callback = spoken[-1][-1]
			self.assertIsInstance(callback, CallbackCommand)
			# The feedback is still being spoken
			self.trainer.proceed(isFocusMoving)
			self.assertEqual(self.view.question, "температура (підвищена)")
			finishSpeaking()
			callback.run()
			runDelayed()
			finishSpeaking()
			callback.run()
			self.assertEqual(self.audio.played, [])

	def test_old_message_does_not_play_over_a_delayed_check_or_the_summary(self):
		self.start(exercises.ARTICLE_BY_EAR, ARZT, finish=False)
		introduction = spoken[-1][-1]
		self.view.answer = "der Arzt"
		self.trainer.proceed(isFocusMoving=True)
		finishSpeaking()
		introduction.run()
		self.assertEqual(self.audio.played, [])
		runDelayed()
		feedback = spoken[-1][-1]
		self.trainer.proceed(isFocusMoving=True)
		self.assertTrue(self.view.isFinished)
		finishSpeaking()
		feedback.run()
		self.assertEqual(self.audio.played, [])

	@unittest.skipUnless(REAL_CONFIGOBJ, "needs configobj")
	def test_german_audio_with_wrong_options(self):
		options.update(recordingVoice="Male", voice=["a", "b"], recordingsFolder=["a", "b"])
		self.start(exercises.DE_TO_UK, ARZT)
		self.assertEqual(self.audio.played, ["Arzt"])

	def test_no_audio_after_the_window_is_closed(self):
		self.start(exercises.ARTICLE_BY_EAR, ARZT, finish=False)
		callback = spoken[-1][-1]
		self.trainer.close()
		callback.run()
		self.assertEqual(self.audio.played, [])

	def test_audio_without_speech(self):
		for mode, callbacks in ((0, True), (1, True), (3, True), (2, False)):
			state.speechMode, state.callbacks = mode, callbacks
			self.start(exercises.ARTICLE_BY_EAR, ARZT, finish=False)
			self.assertEqual(self.audio.played, ["Arzt"], (mode, callbacks))

	def test_nvda_speaks_german_without_a_voice(self):
		self.start(exercises.DE_TO_UK, ARZT)
		self.audio.isAvailable = False
		self.do(self.trainer.repeatQuestion)
		before, text, after = spoken[-1]
		self.assertIsInstance(before, LangChangeCommand)
		self.assertEqual((before.value, text, after.value), ("de", "Arzt", None))

	def test_translation_is_spoken_in_its_language(self):
		"""If the voice of NVDA speaks another language. The rest of the message is spoken as usual."""
		def describe(sequence):
			return [item.value if isinstance(item, LangChangeCommand) else item for item in sequence if not isinstance(item, CallbackCommand)]

		state.voiceLanguage = "en_US"
		self.start(exercises.UK_TO_DE, ARZT)
		self.assertEqual(describe(spoken[-1]), [None, "1 question. Enter checks the answer, F2 repeats the question, F4 gives a hint, Escape closes the window. ", "uk", "лікар", None])
		self.do(self.trainer.hint)
		self.assertEqual(describe(spoken[-1]), ["Begins with: capital a"])
		self.do(self.trainer.repeatQuestion)
		self.assertEqual(describe(spoken[-1]), ["uk", "лікар", None])
		# NVDA would say that the language is not supported
		state.synthLanguages = ("en",)
		self.do(self.trainer.repeatQuestion)
		self.assertEqual(describe(spoken[-1]), ["лікар"])
		state.voiceLanguage, state.synthLanguages = "uk_UA", ("uk",)
		self.do(self.trainer.repeatQuestion)
		self.assertEqual(describe(spoken[-1]), ["лікар"])

	def test_result_is_played_after_the_translation_in_another_language(self):
		"""The commands of the language do not replace the one that begins the audio."""
		state.voiceLanguage = "en"
		self.start(exercises.VERB_FORMS, GEHEN, finish=False)
		self.assertIsInstance(spoken[-1][-1], CallbackCommand)
		finishSpeaking()
		self.assertEqual(self.audio.played, ["gehen"])


class TestVoicesOfRecordings(TrainerTestCase):
	def voicesOfQuestions(self, count):
		"""The voices asked for in several questions, each with a repetition and the checked answer."""
		found = []

		def find(_folder, _setId, wordId, _kind, voice, _text):
			found.append((wordId, voice.value))
			return []

		with patch.object(speakerModule, "findRecordings", find):
			self.start(exercises.DE_TO_UK, ARZT, HELFEN)
			questions = []
			for _number in range(count):
				self.do(self.trainer.repeatQuestion)
				self.answer("wrong")
				self.do(self.trainer.pronounce)
				self.assertEqual(len(set(found)), 1, found)
				questions.append(found[0])
				found.clear()
				self.do(self.trainer.proceed)
		return questions

	def test_voices_take_turns(self):
		questions = self.voicesOfQuestions(6)
		self.assertNotEqual(questions[0][1], questions[1][1])
		for wordId in ("arzt", "helfen"):
			voices = [voice for word, voice in questions if word == wordId]
			self.assertGreater(len(voices), 1)
			for previous, current in zip(voices, voices[1:], strict=False):
				self.assertNotEqual(previous, current, questions)

	def test_chosen_voice(self):
		for voice in ("female", "male"):
			options["recordingVoice"] = voice
			self.assertEqual({used for _word, used in self.voicesOfQuestions(4)}, {voice})
