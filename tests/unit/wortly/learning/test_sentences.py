# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The exercises with sentences and the check of a typed sentence."""

import unittest
from dataclasses import replace
from datetime import timedelta

from unit.wortly.windows.test_trainer import TrainerTestCase
from wortlySupport import WORDS_DIR, module
from wortlySupport.case import GEHEN, TODAY, Synonym, makeWord

exercises, answers, sentences = module("exercises"), module("answers"), module("exercises.sentences")
SENTENCES = (exercises.SENTENCE_GAP, exercises.SENTENCE_FROM_WORDS, exercises.SENTENCE_BY_EAR)
FORMULAR = {"de": "Ich fülle das Formular aus.", "translation": "Я заповнюю бланк.", "form": "fülle aus"}
AUSFUELLEN = makeWord("ausfuellen", "ausfüllen", "заповнювати", example=FORMULAR, deAlso=(Synonym("eintragen"),))
AMT = makeWord(
	"amt", "Amt", "установа", article=("das",), example={"de": "Das Amt öffnet um acht.", "translation": "Установа відчиняється о восьмій."},
	deAlso=(Synonym("Büro", ("das",)), Synonym("Behörde", ("die",))),
)
HEUTE = makeWord("heute", "heute", "сьогодні", example={"de": "Heute ist Montag.", "translation": "Сьогодні понеділок."})

OEFFNEN = makeWord(
	"oeffnen", "öffnen", "відчиняти", example={"de": "Wir öffnen um acht.", "translation": "Ми відчиняємо о восьмій."},
	deAlso=(Synonym("aufmachen"),),
)


class TestBundledSentences(unittest.TestCase):
	def test_every_example_suits(self):
		wordSets, errors = module("wordsets").loadWordSets(WORDS_DIR)
		self.assertEqual(errors, [])
		for wordSet in wordSets:
			self.assertEqual(len(exercises.SENTENCE_GAP.getWords(wordSet.words)), len(wordSet.words), wordSet.id)
			for exercise in SENTENCES:
				self.assertTrue(exercise.getWords(wordSet.words), (wordSet.id, exercise.id))
				for question in exercise.ask(wordSet.id, wordSet.words):
					self.assertTrue(exercise.check(question, question.answer).match.right, question.answer)

	def test_every_preposition_is_found_in_its_example(self):
		count = 0
		for wordSet in module("wordsets").loadWordSets(WORDS_DIR)[0]:
			marked = [word for word in wordSet.words if "preposition" in word.example]
			self.assertEqual(exercises.PREPOSITION.getWords(wordSet.words), marked, wordSet.id)
			for question in exercises.PREPOSITION.ask(wordSet.id, marked):
				count += 1
				for answer in (question.answer, *question.word.prepositionAlso):
					self.assertTrue(exercises.PREPOSITION.check(question, answer).match.right, (question.word.id, answer))
				places = sentences.findForm(question.word, question.answer)
				self.assertEqual(places, tuple(range(places[0], places[0] + len(places))), question.word.id)
		self.assertGreater(count, 100)

	def test_question_does_not_tell_the_missing_word(self):
		for wordSet in module("wordsets").loadWordSets(WORDS_DIR)[0]:
			gaps = (exercises.SENTENCE_GAP, exercises.PREPOSITION)
			for question in (question for exercise in gaps for question in exercise.ask(wordSet.id, wordSet.words)):
				shown = answers.splitSentence(question.exercise.getText(question, "").braille.lower())
				played = answers.splitSentence(question.exercise.getSound(question, "").text.lower())
				sentence = answers.splitSentence(question.word.example["de"].lower())
				parts = question.answer.lower().split()
				places = sentences.findForm(question.word, question.answer)
				self.assertEqual([sentence[place] for place in places], parts)
				rest = [item for index, item in enumerate(sentence) if index not in places]
				self.assertEqual(played, rest)
				for part in parts:
					# An article may also be elsewhere in the sentence: "Die Post ist um die Ecke."
					self.assertEqual(shown.count(part), rest.count(part), question.word.id)

	def test_other_words_and_orders(self):
		"""Other orders have the same words with the same first one, other words have as many parts as there are gaps."""
		for wordSet in module("wordsets").loadWordSets(WORDS_DIR)[0]:
			for word in wordSet.words:
				right = answers.splitSentence(word.example["de"])
				for order in map(answers.splitSentence, word.exampleOrders):
					self.assertEqual((order[0], sorted(order)), (right[0], sorted(right)), word.id)
					self.assertNotEqual(order, right)
				for other in word.exampleAlso:
					self.assertEqual(len(other.split()), len(sentences.findForm(word, sentences.getForm(word))), word.id)


class TestCheck(unittest.TestCase):
	def check(self, answer, sentence="Ich fülle das Formular aus."):
		match, result = answers.checkSentence(answer, sentence)
		return match, [(item.number, item.expected, item.typed, len(item.edits)) for item in result.mistakes], result.isOrderWrong

	def test_right(self):
		for answer in ("Ich fülle das Formular aus.", "ich fuelle  das Formular aus", "Ich fülle, das Formular - aus!"):
			match, mistakes, isOrderWrong = self.check(answer)
			self.assertEqual((match.right, match.capitalMissing, mistakes, isOrderWrong), (True, False, [], False), answer)
		self.assertTrue(self.check("ich fülle das formular aus")[0].capitalMissing)
		self.assertFalse(self.check("hören sie mich", "Hören Sie mich?")[0].capitalMissing)

	def test_mistakes(self):
		for answer, expected in (
			("Ich fülle Formular aus", [(3, "das", "", 0)]),
			("Ich fülle das Formular jetzt aus", [(0, "", "jetzt", 0)]),
			("Ich fülle das Formula aus", [(4, "Formular", "Formula", 1)]),
			("Ich fülle das Buch aus", [(4, "Formular", "Buch", 0)]),
			("Ich fulle Formular aus bitte", [(2, "fülle", "fulle", 1), (3, "das", "", 0), (0, "", "bitte", 0)]),
		):
			match, mistakes, isOrderWrong = self.check(answer)
			self.assertEqual((match.right, mistakes, isOrderWrong), (False, expected, False), answer)

	def test_order(self):
		for answer in ("Ich fülle aus das Formular", "ich fuelle aus das formular"):
			match, mistakes, isOrderWrong = self.check(answer)
			self.assertEqual((match.right, mistakes, isOrderWrong), (False, [], True))

	def test_other_orders(self):
		sentence, other = "Ich vergesse das Wort immer.", "Ich vergesse immer das Wort."
		self.assertFalse(answers.checkSentence(other, sentence)[0].right)
		self.assertTrue(answers.checkSentence(other, sentence, [other])[0].right)
		self.assertTrue(answers.checkSentence(other.lower(), sentence, [other])[0].capitalMissing)
		self.assertFalse(answers.checkSentence("Ich immer vergesse das Wort", sentence, [other])[0].right)

	def test_two_spellings(self):
		for answer, sentence in (
			("Ich bleibe zuhause", "Ich bleibe zu Hause."), ("Er fährt nachhause", "Er fährt nach Hause."),
			("Er ist selbständig", "Er ist selbstständig."), ("Ich schreibe eine Email", "Ich schreibe eine E-Mail."),
		):
			self.assertTrue(answers.checkSentence(answer, sentence)[0].right, answer)

	def test_mistakes_are_explained_by_the_closest_variant(self):
		for answer, sentence, others, typed in (
			("Ich schreib eine Email", "Ich schreibe eine E-Mail.", (), ["schreib"]),
			("Ich vergesse immer das Wrt", "Ich vergesse das Wort immer.", ("Ich vergesse immer das Wort.",), ["Wrt"]),
		):
			self.assertEqual([item.typed for item in answers.checkSentence(answer, sentence, others)[1].mistakes], typed)

	def test_empty_and_long(self):
		for answer in ("", " ... ", "Wort " * 100000, "Ich fülle " + "x" * 200000):
			self.assertEqual((self.check(answer)[0].right, *self.check(answer)[1:]), (False, [], False))


class TestExercises(TrainerTestCase):
	def test_missing_word(self):
		self.start(exercises.SENTENCE_GAP, AUSFUELLEN)
		self.assertIn("Я заповнюю бланк. Words 2, 5 of 5 are missing.", self.speech())
		self.assertEqual(self.view.question, "Я заповнюю бланк. Ich ___ das Formular ___.")
		self.assertEqual(self.do(self.trainer.repeatQuestion)[2], ["Ich ... das Formular ...."])
		speech, braille, played = self.answer("fülle an")
		self.assertEqual(speech, "Wrong. Missing letter: u, letter 8. Wrong letter: s is needed instead of n, letter 9. The right answer:")
		self.assertTrue(braille.endswith("The right answer: fülle aus. Ich fülle das Formular aus."))
		self.assertEqual(played, ["Ich fülle das Formular aus."])
		self.assertEqual(self.do(self.trainer.spellAnswer)[1], "fülle aus")

	def test_accepted_missing_words(self):
		for word, answer, right in (
			(AUSFUELLEN, "fuelle, aus", True), (AUSFUELLEN, "ausfüllen", False), (AUSFUELLEN, "eintragen", False),
			(AMT, "Amt", True), (AMT, "das Amt", True), (AMT, "dem Amt", True), (AMT, "Büro", True), (AMT, "Behörde", False),
			(HEUTE, "heute", True), (OEFFNEN, "öffnen", True), (OEFFNEN, "aufmachen", False),
		):
			with self.subTest(answer=answer):
				self.start(exercises.SENTENCE_GAP, word)
				self.assertEqual(self.answer(answer)[0].startswith("Right."), right)

	def test_preposition(self):
		example = {"de": "Das Buch liegt auf dem Tisch.", "translation": "Книжка лежить на столі.", "preposition": "auf dem"}
		word = makeWord("tisch", "Tisch", "стіл", article=("der",), example=example, prepositionAlso=("auf einem",))
		self.start(exercises.PREPOSITION, word)
		self.assertEqual(self.view.label, "&Answer, the preposition and its article:")
		self.assertEqual(self.view.question, "Книжка лежить на столі. Das Buch liegt ___ ___ Tisch.")
		self.assertIn("Words 4, 5 of 6 are missing.", self.speech())
		speech, _braille, played = self.answer("auf den")
		self.assertIn("Word 5", speech)
		self.assertIn("m is needed instead of n", speech)
		self.assertEqual(played, ["Das Buch liegt auf dem Tisch."])
		question = exercises.PREPOSITION.ask("s", [word])[0]
		for answer, right in (("auf dem", True), ("Auf dem.", True), ("auf einem", True), ("auf, dem", True), ("auf", False), ("in dem", False), ("", False)):
			self.assertIs(exercises.PREPOSITION.check(question, answer).match.right, right, answer)
		self.assertEqual(exercises.PREPOSITION.getWords([AMT, GEHEN]), [])

	def test_article_elsewhere_in_the_sentence_stays(self):
		example = {"de": "Die Post ist um die Ecke.", "translation": "Пошта за рогом.", "preposition": "um die"}
		self.start(exercises.PREPOSITION, makeWord("post", "Post", "пошта", article=("die",), example=example))
		self.assertEqual(self.view.question, "Пошта за рогом. Die Post ist ___ ___ Ecke.")

	def test_other_words_for_the_gap(self):
		word = replace(AUSFUELLEN, exampleAlso=("trage ein",))
		self.start(exercises.SENTENCE_GAP, word)
		self.assertEqual(self.answer("trage ein")[0], "Right.")

	def test_dictation(self):
		self.start(exercises.SENTENCE_BY_EAR, AMT)
		self.assertEqual(self.view.question, "Listen and type the sentence.")
		self.assertEqual(self.do(self.trainer.pronounce)[2], ["Das Amt öffnet um acht."])
		speech, _braille, played = self.answer("Das Amt öfnet um elf")
		self.assertEqual(
			speech,
			"Wrong. Word 3, öffnet. Missing letter: f, letter 2. Word 5: acht is needed instead of elf. The right answer:",
		)
		self.assertEqual(played, ["Das Amt öffnet um acht."])
		self.do(self.trainer.proceed)
		self.assertEqual(self.answer("Der Mann geht")[0], "Wrong. The right answer:")
		self.do(self.trainer.proceed)
		self.assertEqual(self.answer("das amt öffnet um acht")[0], "Right. But German nouns begin with a capital letter.")

	def test_only_whole_sentences_are_recorded(self):
		pronunciation = module("pronunciation")
		recorded = pronunciation.Pronunciation("Ich fülle das Formular aus.", pronunciation.RecordingKind.SENTENCE)
		for exercise in SENTENCES:
			question, = exercise.ask("s", [AUSFUELLEN])
			self.assertEqual(exercise.getAnswerSound(question), recorded)
			sound = exercise.getSound(question, exercise.makePuzzle(question))
			self.assertEqual(sound == recorded, exercise is exercises.SENTENCE_BY_EAR)
			self.assertEqual(sound.kind is None, exercise is not exercises.SENTENCE_BY_EAR)

	def test_mixed_words(self):
		self.assertEqual(exercises.SENTENCE_FROM_WORDS.getWords([AUSFUELLEN, HEUTE]), [AUSFUELLEN])
		question, = exercises.SENTENCE_FROM_WORDS.ask("s", [AUSFUELLEN])
		right = ["Ich", "fülle", "das", "Formular", "aus"]
		for _number in range(100):
			mixed = exercises.SENTENCE_FROM_WORDS.makePuzzle(question).split(", ")
			self.assertEqual((mixed[0], sorted(mixed)), ("Ich", sorted(right)))
			self.assertNotEqual(mixed, right)
		self.start(exercises.SENTENCE_FROM_WORDS, AUSFUELLEN)
		played = self.do(self.trainer.repeatQuestion)[2]
		# The order is the same while the question is repeated
		self.assertEqual(self.do(self.trainer.repeatQuestion)[2], played)
		self.assertEqual(self.view.question, f"Я заповнюю бланк. {played[0]}")
		self.assertEqual(self.answer("Ich fülle aus das Formular")[0], "Wrong. All words are right, but their order is different in this sentence. The right answer:")

	def test_hints_tell_the_words(self):
		self.start(exercises.SENTENCE_BY_EAR, HEUTE)
		hints = [self.do(self.trainer.hint)[1] for _number in range(3)]
		self.assertEqual(hints, ["Next word: Heute", "Next word: ist", "Last word: Montag"])

	def test_only_the_missing_word_is_in_the_daily_path(self):
		path = module("daily").getPath(AMT)
		self.assertIs(path[-1], exercises.SENTENCE_GAP)
		self.assertFalse({exercises.SENTENCE_BY_EAR, exercises.SENTENCE_FROM_WORDS} & set(path))

	def test_daily_training_asks_until_the_right_answer(self):
		daily, repetition = module("daily"), module("repetition")
		wordSet = module("wordsets").WordSet(id="s", version=1, level="A1", title={"uk": "x"}, words=(AMT,))
		progress = repetition.Progress()
		progress.cards["s", "amt", "uk2de"] = repetition.Card(3, TODAY + timedelta(days=90), TODAY)
		for exercise in daily.getPath(AMT)[3:-1]:
			for skill in exercise.skills:
				progress.cards["s", "amt", skill] = repetition.Card(3, TODAY + timedelta(days=90), TODAY)
		day = TODAY + timedelta(days=1)

		def ask():
			return [question.exercise for question in daily.DailyPlan.create(progress, [wordSet], day).due]

		self.assertEqual(ask(), [exercises.SENTENCE_GAP])
		progress.cards["s", "amt", "sentenceGap"] = repetition.Card(0, day, TODAY)
		self.assertEqual(ask(), [exercises.SENTENCE_GAP])
		progress.cards["s", "amt", "sentenceGap"] = repetition.Card(1, day, TODAY)
		self.assertEqual(ask(), [])

	def test_dictation_does_not_change_the_daily_path(self):
		daily, repetition = module("daily"), module("repetition")
		wordSet = module("wordsets").WordSet(id="s", version=1, level="A1", title={"uk": "x"}, words=(AMT,))
		later, progress = TODAY + timedelta(days=90), repetition.Progress()
		for exercise in daily.getPath(AMT)[2:-1]:
			for skill in exercise.skills:
				progress.cards["s", "amt", skill] = repetition.Card(3, later, TODAY)
		progress.cards["s", "amt", "sentenceByEar"] = repetition.Card(1, later, TODAY)
		due = daily.DailyPlan.create(progress, [wordSet], TODAY + timedelta(days=1)).due
		self.assertEqual([question.exercise for question in due], [exercises.SENTENCE_GAP])

	def test_words_learned_before_the_update_do_not_crowd_out_the_others(self):
		daily, repetition, wordsets = module("daily"), module("repetition"), module("wordsets")
		words = [replace(AMT, id=f"a{number}", de=f"Amt{number}", example=AMT.example | {"form": "Amt"}) for number in range(300)]
		progress = repetition.Progress()
		for number, word in enumerate(words):
			for exercise in daily.getPath(word)[2:-1]:
				for skill in exercise.skills:
					isDue = number < 20 and skill == "uk2de"
					progress.cards["s", word.id, skill] = repetition.Card(
						3, TODAY - timedelta(days=1) if isDue else TODAY + timedelta(days=90), TODAY - timedelta(days=30),
					)
		new = [replace(HEUTE, id=f"h{number}", de=f"heute{number}") for number in range(10)]
		wordSet = wordsets.WordSet(id="s", version=1, level="A1", title={"uk": "x"}, words=(*words, *new))
		chosen = [question.exercise for question in daily.DailyPlan.create(progress, [wordSet], TODAY).choose("s", 40, 7)]
		self.assertEqual(
			[chosen.count(exercise) for exercise in (exercises.UK_TO_DE, exercises.SENTENCE_GAP, exercises.DE_TO_UK)], [20, 10, 7],
		)

	def test_missing_word_waits_for_the_repetitions_of_the_same_word(self):
		daily, repetition = module("daily"), module("repetition")
		word = replace(GEHEN, example={"de": "Wir gehen nach Hause.", "translation": "Ми йдемо додому."})
		wordSet = module("wordsets").WordSet(id="s", version=1, level="A1", title={"uk": "x"}, words=(word,))
		learned = [skill for exercise in daily.getPath(word)[2:-1] for skill in exercise.skills]
		for due in ({"preterite1": 0}, {"uk2de": 0, "sentenceGap": 2}, {"sentenceGap": 0}):
			with self.subTest(due=due):
				progress = repetition.Progress()
				for skill in (*learned, *due):
					day = TODAY - timedelta(days=due[skill]) if skill in due else TODAY + timedelta(days=90)
					box = 0 if skill == "sentenceGap" else 3
					progress.cards["s", "gehen", skill] = repetition.Card(box, day, TODAY - timedelta(days=5))
				question, = daily.DailyPlan.create(progress, [wordSet], TODAY).due
				self.assertIn(next(iter(due)), question.skills)

	def test_no_digits_in_the_dictation(self):
		word = replace(HEUTE, example={"de": "Er ist 1990 gestorben.", "translation": "x"})
		self.assertEqual(exercises.SENTENCE_BY_EAR.getWords([word]), [])
