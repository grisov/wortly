# Wortly

* Author: Oleksandr Gryshchenko
* Version: 0.0.1 (in development)
* NVDA compatibility: 2026.1 and beyond
* Download: [releases of the add-on][1]

Wortly helps blind and visually impaired people learn German words with NVDA. The add-on speaks a word in Ukrainian or plays it in German, and you type the answer. Learning is based on flashcards and spaced repetition: the words you get wrong come back more often, and the words you know well come back less often.

This is an early development version with 19 word sets, 444 entries in total.

## Getting started
Open the NVDA menu, Tools, Wortly. You can also assign a gesture to the command "Open Wortly" in the NVDA Input gestures dialog, category "Wortly - German vocabulary trainer".

The focus is on the button "Today's training", so press Enter to begin: the add-on chooses the words and the exercises itself, see below. To begin even faster, assign a gesture to the command "Start today's training of Wortly".

For a separate exercise choose a word set and an exercise, then press Start. The add-on remembers your last choice. The list of word sets also tells how many words are to be repeated today in the chosen exercise; to find a set, press the first letter of its title, several times if needed. If a set does not suit the chosen exercise, for example it has only verbs and the exercise is about nouns, the list says "not for this exercise", and the Start button tells what to choose instead. The training window opens with the focus in the answer field. Type the answer and press Enter to check it, then press Enter again to go to the next word.

## Today's training
One training over all word sets, enough for every day. The button tells how many words are to be repeated and how many new ones will be added from the chosen word set, so choose the set from which you want to learn. If the set has no new words left, the add-on suggests another one.

* A new word goes from easy to hard exercises: from German into Ukrainian, missing letters, from Ukrainian into German, then dictation, for nouns with the article, and the plural of nouns or the three forms of irregular verbs. The next exercise begins on another day, after the previous one is answered right and nothing else about the word is to be repeated.
* The first two exercises only prepare for the translation into German: here they are not repeated after a right answer, a harder exercise follows instead. All the other exercises that you have started are repeated on their days, also those you train separately.
* A word is asked about once a day. If the same German word is in several sets, it is asked once, and it is not new if you know it from another set.
* The conjugation is repeated too if you have started it separately, but it takes at most a quarter of a training. A verb that was asked only in the conjugation is still a new word.
* A training has at most 40 questions, you can change this limit in the settings. The words overdue for the longest time come first, new words are added only if there is room. After a long pause you will not get hundreds of questions at once: the result tells how many words are left, and the button "Continue the training" goes on with them.
* The limit and the number of new words work together: every new word brings repetitions on the following days, so each 20 questions of the limit leave room for about one new word a day, that is about 2 with the limit of 40 and about 6 with 120; the option with the number of new words only sets how many may be added at once.
* The exercise may change with every question. Its short name is spoken when it changes, and the label of the answer field tells what to type. The answers in Ukrainian come last, so you change the keyboard layout only once.

## Getting to know the words
The button "Get to know the words" in the start dialog opens the words of the chosen set, so you can listen to them before the training. The first control is the list of words, for example "der Arzt - лікар". The next one is a read-only field with everything about the selected word: the article, the plural or the three forms of a verb, all translations, the synonyms, an example with its translation and your progress in each exercise. A word begins at level 0, each right repetition raises it, and the highest level is 5.

* F3 or Enter in the list: pronunciation of the word with its article.
* F4: pronunciation of the plural of a noun or of the three forms of a verb.
* F5: spell the word.
* F6: pronunciation of the example, always by a German voice of Windows or by NVDA.
* Escape: return to the start dialog.

## Statistics
The button "Statistics" in the start dialog opens a window that first tells how many words you have started and learned, and how many answers you gave today and in the last 7 days with the share of right ones. A word is learned when its translation from Ukrainian into German is at level 4 or 5. A word that is in several sets is counted once in the total. A verb that was asked only in the conjugation is not counted as started.

Then there are two lists: the word sets with the same numbers for each, and up to 20 words in which you made the most mistakes in the last 30 days. The button "Practise the hard words" starts a training with them: each word is asked in the exercise that was the hardest one for it. Escape returns to the start dialog.

## Word sets
The words of level A1 are grouped by situation, not by category: words of one category, for example only colours or only fruit, are easily confused when they are learned together. The irregular verbs are grouped by the pattern in which their vowel changes, so the pattern itself is learned too.

* Level A1: getting to know each other, the family, the home, shopping, at the restaurant, in the city, transport and travel, time and the daily routine, work, learning, weather and clothes, free time, at an office and a bank, telephone and computer, at the doctor.
* Irregular verbs, levels A1-A2: the preterite with a; ei - ie and ie - o; a - u and a - ie; the most important and special ones.

## Exercises
The exercises go from the easiest to the hardest.

* From German into Ukrainian, by ear: the German word is played, you type any of its Ukrainian translations. Rarer translations are accepted too, although the right answer does not list them.
* Missing letters: NVDA speaks the Ukrainian translation and spells the German word with gaps instead of some letters, you type the whole word. The window and a braille display show the gaps as "_". A hint fills the next gap.
* From Ukrainian into German: NVDA speaks the Ukrainian translation, you type the German word. A noun may be typed with its article; a wrong article is mentioned, but the word still counts as right.
* Dictation, by ear: any German word is played, you type it. A synonym is not accepted.
* Nouns with the article, by ear: a noun is played without its article, you type both, for example "der Arzt".
* Nouns with the article, from Ukrainian: the same answer, but the question is the Ukrainian translation. A synonym is accepted too, with its own article.
* Plural of nouns: NVDA speaks the translation, then the noun is played with its article, for example "der Arzt"; you type the plural, "Ärzte" or "die Ärzte". The plural itself is always said by a German voice of Windows or by NVDA. Nouns without a plural are not asked. A wrong article is only a remark, but if the plural looks like the singular, as in "die Enkel", it is a mistake: "der Enkel" is the singular.
* Conjugation of verbs, a separate exercise for each tense: present (Präsens), future (Futur I), perfect (Perfekt) and preterite (Präteritum). NVDA speaks the translation, the tense and the person, then the infinitive is played. For "gehen, Präteritum, du" you type "gingst" or "du gingst"; for "er/sie/es" and "sie/Sie" any of the pronouns is accepted. The answer is said by a German voice of Windows or by NVDA. Impersonal verbs such as "regnen" are not asked.
* Three forms of verbs: the question is the translation and the infinitive, you type the present, the preterite and the perfect, for example "geht, ging, ist gegangen". Separate them with commas or spaces. "ist" or "hat" may be omitted, but if it is typed, it must be right. For a separable verb type "steigt ein, stieg ein, ist eingestiegen". If there is a mistake, the add-on tells which form is wrong and why.

In the conjugation a training mixes different verbs and persons, where possible the persons of one verb are not asked in a row. After "ich ging" the answer "er ging" would be only copied, while with a mix you have to remember every form.

Nouns used only in the plural, such as "Eltern", are not asked in the exercises with articles and in the plural of nouns. In the two exercises with articles the article and the word are judged and repeated separately. They share the same progress: a word learned in one of them is also learned in the other.

## Keys of the training window
* Enter: check the answer, then go to the next word.
* F2: repeat the question, in today's training with the name of the exercise.
* F3: pronunciation. Before the answer is checked it works only if the question itself is a German word.
* F4: hint, one more letter each time. In the exercises with articles the first hint is the article, in missing letters a hint fills the next gap, in three forms of verbs it tells the next form.
* F5: spell the right answer after your answer is checked.
* F6: progress of the training.
* Escape: close the window. All checked answers are already saved.

The same actions are available as buttons. The window also has read-only fields with the question and with the result, where you can review the text letter by letter.

## Typing the answers
* Without a German keyboard layout type ae, oe, ue and ss instead of ä, ö, ü and ß. A plain a, o or u instead of a letter with an umlaut is a mistake.
* A noun without its capital letter is accepted with a remark.
* The case, the stress mark and the kind of apostrophe do not matter in Ukrainian answers. You may type several translations separated by commas, then all of them must be right.
* If a letter of another keyboard layout is typed, for example a Latin i in a Ukrainian word, the add-on tells about it: such letters may sound the same.
* If you do not know the answer, leave the field empty and press Enter: the right answer is shown and counts as a mistake.

## Repetition
Each word has separate progress in translation into German, in translation into Ukrainian, in missing letters, in dictation, in the plural, in three forms of verbs, and in the exercises with articles, where the article and the word have their own progress. In the conjugation the progress is separate for each verb, tense and person. A right answer moves the next repetition to 1, 3, 7, 14 and then 30 days later. After a mistake the word comes back in the same training after about three other words, until you answer it right, and then the next day. An answer given with a hint does not increase the interval.

If the hints revealed the whole answer before you typed it, it counts as a mistake even when it is typed right: the add-on says so, and the word comes back in the same training. In the exercises with articles this applies to the article and to the word separately. The first hint there is the whole article, so after it the article counts as a mistake.

A training contains all words to be repeated today and several new ones. If there is nothing to repeat, you can practise anyway; right answers then do not change the dates of the next repetitions.

The progress is stored in the folder `wortly` of the NVDA user configuration: `progress.json` and the history of answers `history.jsonl`. If the progress file is damaged, it is kept under another name.

## German pronunciation
The words are played from recordings, if you have them, otherwise with a German voice of Windows. The synthesizer of NVDA is not changed. If there is no German voice, NVDA speaks the word itself. You can add a German voice in the Windows settings: Time & language, Speech.

## Settings
The panel "Wortly - German vocabulary trainer" in the NVDA settings has these options:

* Voice of the recordings: the female and the male voice take turns by default, or choose one of them. If a word is not recorded with this voice, another recording is played.
* German voice for the words without recordings.
* Folder with recordings of words: by default `wortly\audio` in the NVDA user configuration.
* The largest number of new words in a training: from 1 to 20, 7 by default. In the conjugation it is the number of new forms.
* The largest number of questions in today's training: from 10 to 200, 40 by default.

## Change log
The history of changes for each version of the add-on is published on the [Releases page][1] of the add-on repository.

## Altering of add-on source code
You may clone this repo to make alterations to Wortly.

Requirements:

* [uv](https://docs.astral.sh/uv/) - manages Python and all development tools of the add-on;
* [GNU Gettext tools](https://mlocati.github.io/articles/gettext-iconv-windows.html) (`msgfmt` and `xgettext` in the `PATH`) - compile translations and generate the template of translatable strings.

Run the following commands from the root of the repository:

1. `uv sync` - install the development dependencies;
2. `uv run prek run --all-files` - run all code checks: linting and formatting with ruff, type checking with ty and other checks;
3. `uv run python -m unittest discover -s tests -v` - run the unit tests;
4. `uv run scons` - build the add-on, the created `.nvda-addon` file is placed in the root of the repository;
5. `uv run scons pot` - generate the `.pot` file with all translatable strings of the add-on (optional).

[1]: https://github.com/grisov/wortly/releases
