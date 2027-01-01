# Wortly

* Author: Oleksandr Gryshchenko
* Version: 0.6.0
* NVDA compatibility: 2026.3 and beyond
* Download: [releases of the add-on][1]

Wortly helps blind and visually impaired people learn German words with NVDA. The add-on speaks the translation of a word or plays the word in German, and you type the answer. Learning is based on flashcards and spaced repetition: the words you get wrong come back more often, and the words you know well come back less often.

The add-on contains 34 word sets, 798 entries in total. The translations of the words and sentences are in Ukrainian and Belarusian.

## Installation
1. Download the file with the extension `.nvda-addon` from the [releases page][1].
2. Press Enter on it in File Explorer while NVDA is running, confirm the installation and restart NVDA.
3. If you have no German voice in Windows, add one: Windows settings, Time & language, Speech. Without it the words that are not recorded are spoken by NVDA itself.

## The first training
1. Open the NVDA menu, Tools, Wortly. The focus is on the button "Today's training".
2. Press Enter. The add-on chooses the words and the exercises itself. New words are taken from the word set chosen in the list after this button.
3. Listen to the question. New words begin with the easiest exercise: a German word is played, and you type its translation. The focus is already in the answer field.
4. Press Enter to check the answer, and Enter again to go to the next word. If you do not know the answer, leave the field empty and press Enter: the right answer is told and a mistake is counted. After a mistake the add-on asks you to type the right answer, only then does Enter go on.
5. At the end you hear the result. If there were mistakes, there is also a list of the hard words and the button "Practise the mistakes again". Press Escape to close the window and come back tomorrow.

NVDA+W opens the add-on at once, and NVDA+I begins today's training without the start dialog. You can change these gestures in the NVDA Input gestures dialog, category "Wortly".

## Keys of the training window
* Enter: check the answer, then go to the next word. After a mistake first type the right answer; Enter in the empty field tells it again.
* F2: repeat the question. If the exercises change during the training, the name of the exercise is told too.
* F3: pronunciation. Press F3 again to hear the same slowly. Before the answer is checked it works only if the question itself is a German word.
* F4: hint, one more letter each time. In the exercises with articles the first hint is the whole article, in missing letters a hint fills the next gap, in three forms of verbs it tells the next form, in whole sentences the next word. While you type the right answer after a mistake, F4 tells it again.
* F5: spell the right answer after your answer is checked.
* F6: progress of the training.
* F7: your answer is right too. The add-on saves your translation and accepts it from now on. Press F7 again to take it back. After a mistake it is about your first answer, and there is no need to type the right one any more.
* F8: copy the word and your answer to report a mistake. After a mistake it is your first answer too.
* Escape: close the window. All checked answers are already saved.

The same actions are available as buttons. The window also has read-only fields with the question and with the result, where you can review the text letter by letter.

## Your own right answers and mistakes in words
If the add-on does not know your translation, but you are sure that it is right, press F7 after the answer is checked. The mistake is cancelled, also in the progress and in the statistics, and the translation is accepted in all sets that contain this word.

* It works in the exercises in which you translate: from German, into German and nouns with the article by the translation. In the last one type the noun with its article.
* If you typed several translations separated by commas, all the unknown ones are saved.
* F7 can also take back a translation saved earlier: type it again, check the answer and press F7.
* The window "Getting to know the words" lists the saved translations together with the others.

If a word, its translation or its pronunciation is wrong, press F8 after the answer is checked. The word, the exercise, the question, the right answer and your answer are copied to the clipboard. Paste them into a message to the author of the add-on or to the person who gave it to you, and tell what is wrong. The add-on itself sends nothing.

## After a mistake
The add-on explains the mistake, tells the right answer and asks you to type it. The answer field is empty then, and its label is "Type the right answer".

* Everything that the exercise accepts is right here too, for example a synonym. If the word that is missing in a sentence was asked, type only this word.
* If there is a mistake again, it is explained, and the right answer is told once more. Enter in the empty field repeats the explanation if you have not heard it to the end, and after that only the right answer. F4 tells it too, and F5 spells it. F3 plays the German word, so if the answer is a translation, use F4 and F5.
* Typing the right answer is only practice: it does not count as a right answer and is not in the statistics. But every new mistake in it counts, so the word comes back more often, see "Repetition".
* If the hints revealed the whole answer and you typed it right, you do not have to type it again.
* If you close the window before the right answer is typed, the word is asked again in the next training of the same day, unless it is already put off until tomorrow.

To go on right after the explanation, clear the check box "Type the right answer after a mistake" in the settings.

## Typing the answers
* Without a German keyboard layout type ae, oe, ue and ss instead of ä, ö, ü and ß. A plain a, o or u instead of a letter with an umlaut is a mistake.
* A noun without its capital letter is accepted with a remark.
* The case, the stress mark and the kind of apostrophe do not matter in the translations. You may type several translations separated by commas, then all of them must be right.
* If a letter of another keyboard layout is typed, for example a Latin i in a Ukrainian or Belarusian word, the add-on tells about it: such letters may sound the same.

## Today's training
One training over all word sets, enough for every day. The button tells how many words are to be repeated and how many new ones will be added from the chosen set. If the set has no new words left, the add-on suggests another one.

* A new word goes from easy to hard exercises: translation from German (a number, a time or a price is typed in digits instead), missing letters, translation into German, dictation (for nouns with the article), and then the plural of nouns or the three forms of irregular verbs, and at the end the missing word in a sentence and its preposition. The next exercise begins on another day, after the previous one is answered right, its mistakes are overcome (see "Repetition") and nothing else about the word is to be repeated.
* The translation from German and the missing letters only prepare for the translation into German, so they are not repeated after a right answer. If there were mistakes, they are asked again the next day or on several days in a row, and only then the word goes on. The same is true of the missing word and the preposition in a sentence: such a question is not repeated after a right answer either, to leave more room for new words; to repeat it, train it separately. It waits until the other repetitions of the same word are done, and together with the conjugation it takes at most a quarter of a training, so after an update to the version with this exercise the words you already know come to it gradually, although the button counts them all at once. All the other exercises that you have started are repeated on their days, also those you train separately.
* Each word is asked only once a day, not counting the repeats after a mistake. If the same German word is in several sets, it is asked once, and it is not new if you know it from another set.
* The conjugation is repeated only if you have started it separately, and it takes at most a quarter of a training. A verb that was asked only in the conjugation is still a new word.
* The exercise may change with every question. Its short name is spoken when it changes, and the label of the answer field tells what to type. The translations from German come last, so you change the keyboard layout only once.
* A training has at most 40 questions. The words overdue for the longest time come first, new words are added only if there is room. If something is left, for example after a long pause, the result tells how many words, and the button "Continue the training" goes on with them. The repeats after mistakes are not counted in this limit.

You can change the limit of questions in the settings. Every new word brings repetitions on the following days, so the limit of 40 leaves room for about 2 new words a day, and 120 for about 6.

## A separate exercise
Choose a word set and an exercise in the start dialog and press Start. The add-on remembers your last choice.

* The list of word sets tells how many words are to be repeated today in the chosen exercise. To find a set, press the first letter of its title, several times if needed.
* If a set does not suit the exercise, for example it has only verbs and the exercise is about nouns, the list says "not for this exercise", and the Start button tells what to choose instead.
* The training contains all words to be repeated today and several new ones. If there is nothing to repeat, you can practise anyway; right answers then do not change the dates of the next repetitions.

## Exercises
There are seventeen exercises, from the easiest to the hardest.

* Translation from German, by ear: the German word is played, you type any of its translations. Rarer translations are accepted too, although the right answer does not list them.
* Numbers, times and prices, by ear: a number, a time or a price is played, you type it in digits, for example 47, 3:15 or 2,50. The usual ways of writing are accepted: 3.15 and 15:15 for "Viertel nach drei", 2.50 for 2,50. Hours after twelve and midnight, for example "sechzehn Uhr dreißig", are typed exactly: 16:30. Units may be typed too, but only the right ones: "16 Euro 30" is not a time. In today's training it replaces the translation from German for such words.
* Missing letters: NVDA speaks the translation and spells the German word with gaps instead of some letters, you type the whole word. The window and a braille display show the gaps as "_".
* Translation into German: NVDA speaks the translation, you type the German word. A noun may be typed with its article; a wrong article is mentioned, but the word still counts as right.
* Dictation, by ear: any German word is played, you type it. A synonym is not accepted.
* Nouns with the article, by ear: a noun is played without its article, you type both, for example "der Arzt".
* Nouns with the article, by the translation: the same answer, but the question is the translation. A synonym is accepted too, with its own article.
* Plural of nouns: NVDA speaks the translation, then the noun is played with its article, for example "der Arzt"; you type the plural, "Ärzte" or "die Ärzte". A wrong article is only a remark, but if the plural looks like the singular, as in "die Enkel", it is a mistake: "der Enkel" is the singular.
* Conjugation of verbs, four exercises: present (Präsens), future (Futur I), perfect (Perfekt) and preterite (Präteritum). NVDA speaks the translation, the tense and the person, then the infinitive is played. For "gehen, Präteritum, du" you type "gingst" or "du gingst"; for "er/sie/es" and "sie/Sie" any of the pronouns is accepted. Different verbs and persons are mixed, so that you remember every form instead of copying the previous one.
* Three forms of verbs: the question is the translation and the infinitive, you type the present, the preterite and the perfect, for example "geht, ging, ist gegangen". Separate them with commas or spaces. "ist" or "hat" may be omitted, but if it is typed, it must be right. For a separable verb type "steigt ein, stieg ein, ist eingestiegen". If there is a mistake, the add-on tells which form is wrong and why.
* Missing word in a sentence: NVDA speaks the translation of a sentence and tells which word is missing, then the German sentence is played with a pause instead of it. You type the word in the form that the sentence needs, for example "Sprachen" and not "Sprache". For a separable verb type both parts: "fülle aus" for "Ich ... das Formular ...". In the window and on a braille display the gap is "___".
* Preposition in a sentence: the same, but the preposition is missing, together with its article if there is one. For example, for "Das Buch liegt ... Tisch" type "auf dem": the case of the article depends on the preposition and on whether the sentence tells where something is or where it is going.
* Sentence from mixed words: NVDA speaks the translation, then the words of the sentence are played in a random order, only the first one is in its place. You type the whole sentence. Only sentences of at least four words are asked.
* Dictation of sentences, by ear: a sentence is played, you type it.

In sentences the punctuation does not matter, numbers are typed in words, and a noun without its capital letter brings only a remark. After a mistake the add-on tells which word is missing, extra or wrong, or that only the order of the words is wrong. If more than three words are wrong, it tells only the right answer. The sentences are the examples of the words, recorded with both voices like the words. Only the sentence with a gap and the mixed words are spoken by a German voice of Windows.

Some words are not asked in every exercise: nouns without a plural in the plural of nouns, nouns used only in the plural, such as "Eltern", there and in the exercises with articles, impersonal verbs, such as "regnen", in the conjugation.

## Repetition
* A right answer moves the next repetition to 1, 3, 7, 14, 30, 60, 120 and then 240 days later.
* After a mistake the word comes back in the same training after about three other words, and then the next day. After two mistakes you have to remember it twice in the same training, after three or more three times, and the pauses grow: about three, six and ten other words. An answer with a hint does not count as remembered. A new mistake begins this again. The mistakes in typing the right answer count too.
* After six mistakes in a word it is put off until tomorrow, and the add-on tells about it.
* After two mistakes the word is repeated on the next two days, after three or more on the next three days, and only then after 3, 7 and more days. A right answer with a hint does not count as one of these days.
* A word that you know well, from level 5, does not begin again after one mistake: it goes three levels down, is asked the next day, and then continues from there. If the answer is wrong again before you have remembered the word right, it returns to level 0.
* An answer given with a hint does not increase the interval. If the hints revealed the whole answer, it counts as a mistake even when it is typed right.
* Every exercise has its own progress for each word, and the conjugation has it for each verb, tense and person.
* The two exercises with articles share their progress, but the article and the word are judged and repeated separately, also after hints: the first hint is the whole article, so after it the article counts as a mistake.

A word begins at level 0, each right repetition raises it, a mistake returns it to level 0, or from level 5 and higher three levels down, and the highest level is 8.

The progress is stored in the folder `wortly` of the NVDA user configuration: `progress.json`, your own right answers `answers.json` and the history of answers `history.jsonl`. If the file of the progress or of your answers is damaged, it is kept under another name.

Once a day of training the add-on also copies the progress and your own answers into the folder `backups` there and keeps the last seven copies. If a file is absent or damaged, it is restored from the newest copy, and a message tells its date. To begin from the very beginning, delete `progress.json` together with the folder `backups`.

## Getting to know the words
The button "Get to know the words" in the start dialog opens the words of the chosen set, so you can listen to them before the training. The first control is the list of words, for example "der Arzt - лікар". The next one is a read-only field with everything about the selected word: the article, the plural or the three forms of a verb, all translations, the synonyms, an example with its translation and your progress in each exercise.

* F3 or Enter in the list: pronunciation of the word with its article. If F3, F4 or F6 is pressed again, the same is played slowly.
* F4: pronunciation of the plural of a noun or of the three forms of a verb.
* F5: spell the word.
* F6: pronunciation of the example.
* Escape: return to the start dialog.

## Statistics
The button "Statistics" in the start dialog opens a window that first tells how many words you have started and learned, and how many answers you gave today and in the last 7 days with the share of right ones. A word is learned when its translation into German is at level 4 or higher. A word that is in several sets is counted once in the total. A verb that was asked only in the conjugation is not counted as started.

Then there are two lists: the word sets, each with the number of words started and learned, and up to 20 words in which you made the most mistakes in the last 30 days. The button "Practise the hard words" starts a training with them: each word is asked in the exercise that was the hardest one for it. Escape returns to the start dialog.

To continue learning on another computer, press "Export the progress": the add-on saves the progress, your own right answers and the history of answers in one file. Copy it, and on the other computer press "Import progress" in the same window. Nothing is lost there: for each word the result of the later answer is kept, so you can learn on two computers and carry the file in both directions. The options of the add-on are not in the file. It contains the answers you have typed, so do not give it to others if you do not want them to see these.

## Word sets
The words of level A1 are grouped by situation, not by category: words of one category, for example only colours or only fruit, are easily confused when they are learned together. The irregular verbs are grouped by the pattern in which their vowel changes, so the pattern itself is learned too.

* Level A1: getting to know each other, the family, the home, shopping, at the restaurant, in the city, transport and travel, time and the daily routine, work, learning, weather and clothes, free time, at an office and a bank, telephone and computer, at the doctor, polite phrases, questions and small words, numbers, larger numbers and years, the time of day, prices, days of the week and holidays, months and seasons, the body and health, food and the kitchen, housework, people and feelings, describing things, everyday activities, nature and animals.
* Irregular verbs, levels A1-A2: the preterite with a; ei - ie and ie - o; a - u and a - ie; the most important and special ones.

## Your own word sets
You can add words yourself, for example those of your textbook. The button "My word sets" in the start dialog opens the folder `sets` in the folder of the add-on, with a file that explains how to write them. Each text file is a word set, and the name of the file is its name in the list. The sets made by you stand at the end of the list.

Write each word on its own line: the German word, the sign `=` and the translation. For example:

```
der Garten, die Gärten = сад; садок
> Der Garten ist groß. = Сад великий.
das Schloss, die Schlösser = замок (на дверях)
schnell = швидко; швидкий
```

* Nouns are written with the article, and after a comma the plural if you want to learn it.
* Several translations are separated by a semicolon, all of them are right answers, and the first one is asked. A clarification in brackets after the first one is spoken with the question.
* The next line may be an example sentence with its translation, it begins with the sign `>`. It is needed for the exercises with sentences.
* Lines that begin with `#` are comments.

After you save the file, close the window of Wortly and open it again. If a line has a mistake, the add-on tells the file, the line and what is wrong, and uses the other lines. Your words are repeated in today's training with all the others and are spoken by the German voice of Windows, as there are no recordings of them. The exercises about the forms of verbs, numbers and prepositions do not work with them.

The progress belongs to the name of the file and to the German word: if you rename the file, its words become new. An exported progress does not contain the files, so copy the folder `sets` to the other computer too.

## German pronunciation
The recordings of the word sets are not a part of the add-on, it downloads them separately. Soon after the start of NVDA a window tells their size and asks whether to download them. It never interrupts a training.

* Download: a window is shown until the recordings are ready, and NVDA beeps or speaks periodically, depending on its settings for progress bars. The button "Continue in the background" or Escape closes the window, but not the download: you can begin a training, and NVDA tells the result later. If NVDA or the computer is switched off in this time, nothing is damaged: the rest is downloaded after the next start. Then the add-on looks for new and corrected recordings once a day and downloads them in the background without questions. When they are updated, NVDA tells it once, after the training if there is one.
* Later or Escape: the question is asked again the next day.
* Do not offer again: the recordings are not downloaded. You can change it in the settings at any time.

The recordings are saved in the folder `%LOCALAPPDATA%\wortly\audio`, so NVDA does not copy them to the logon screen together with its settings. A portable copy of NVDA keeps them in the folder `wortly\audio` of its user configuration. After the download no Internet connection is needed for them. If you have put your own files into the folder of a word set, the add-on does not change this folder; to get the published recordings, delete it. When the add-on is removed, the downloaded recordings are deleted, but your progress and your own files stay. An update deletes nothing. The voices are synthetic.

Until the recordings are downloaded, or if a word is not recorded, a German voice of Windows is used, and if there is none, NVDA speaks the word itself. The synthesizer of NVDA is not changed. Recorded are the words, the nouns with the article and in the plural, the three forms of a verb, the present and the preterite, the example sentences. A German voice always speaks the future and the perfect, the sentence with a missing word and the mixed words.

## Reminder
If you have not trained for the time chosen in the settings and there is something to learn, the add-on reminds you and tells how many words are waiting. A day begins at 5 o'clock in the morning, so nothing disturbs you at midnight.

* By voice: only a phrase. It is spoken when NVDA has been silent and the keyboard and the mouse have not been used for 10 seconds. If nobody has used the computer for more than 5 minutes, the add-on waits until you are back. If neither the keyboard nor the mouse is used during the phrase and for 10 seconds after it, probably nobody has heard it, so the add-on reminds again in an hour. Otherwise the next reminder comes after the time chosen in the settings.
* With a window: it appears after the same pause. The button "Open Wortly" opens the add-on, the button Close or Escape closes the window until the next time.

The reminder never interrupts a training or a dialog of NVDA.

## Settings
The panel "Wortly" in the NVDA settings has four groups of options. NVDA tells the name of the group when you move into it. General: the language and the updates. Pronunciation: from the voice of the recordings to their state. Training: the numbers of words and questions and the correction of mistakes. Reminders: how often and in what way. The options in their order:

* Language of Wortly and of the translations: automatic by default. Then the texts of the add-on are in the language of NVDA. If the add-on has no translation into it, they are in Belarusian on a Belarusian Windows, otherwise in English. The words are translated into the language of NVDA or, if the add-on does not have it, into that of Windows, otherwise into Ukrainian. If you choose Ukrainian or Belarusian here, both the texts and the words are in it. If Belarusian is not used automatically, choose it here: NVDA itself has no such interface. The menu and the names of the commands change after a restart of NVDA, and an open window of Wortly after it is opened again. The progress does not depend on the language, but the translations you saved with F7 belong to theirs. The questions and results in Ukrainian or Belarusian are read in this language even if the voice of NVDA is in another one: the automatic language switching must be on in the speech settings of NVDA, as it is by default, and the synthesizer must know the language, for example eSpeak NG does. The fields and buttons are read by the usual voice.
* Check for updates once a day: on by default, see below.
* Voice of the recordings: the female and the male voice take turns by default, or choose one of them. If a word is not recorded with this voice, another recording is played.
* German voice for the words without recordings.
* Folder with recordings of words: by default `%LOCALAPPDATA%\wortly\audio`, in a portable copy `wortly\audio` in the NVDA user configuration. The recordings are downloaded only into the default folder: clear the field to return to it.
* Download the recordings of words automatically: whether the add-on downloads the recordings and their changes itself.
* Download the recordings now: a button that downloads the absent and changed recordings at once.
* State of the recordings: a read-only field that tells when the add-on last looked for new recordings and when it last downloaded any. If you have refused the download or chosen another folder, it tells about this.
* The largest number of new words in a training: from 1 to 20, 7 by default. In the conjugation it is the number of new forms.
* The largest number of questions in today's training: from 10 to 200, 40 by default.
* Type the right answer after a mistake: on by default. If it is off, Enter goes on to the next word right after the explanation.
* Remind of the training: never, every 3 or 6 hours, once a day, every 2 or 3 days, once a week. Once a day by default.
* Kind of the reminder: by voice when NVDA is silent, or with a window. By voice by default.

## Updates
Once a day the add-on asks GitHub, where it is published, whether there is a newer version. If there is one, a window tells your version and the new one and shows the changes. It never interrupts a training: it waits until the window of the add-on is closed.

* Update: the new version is downloaded and installed, then NVDA asks whether to restart. If something fails, a message tells the address of the page from which you can download it yourself.
* Later or Escape: nothing changes, and the update is offered again after the next daily check.

The requests, also those about the recordings, contain only the name and the version of the add-on, nothing about you, your NVDA or your progress. As with any site, GitHub sees your IP address. To turn the check off, clear the check box "Check for updates once a day" in the settings.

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

### Structure of the code
The add-on is in the folder `addon/globalPlugins/wortly`, and `__init__.py` there connects it to NVDA. One package works in NVDA 2026.3 with Python 3.13 and in NVDA 2027.1 with Python 3.15, so use only what both of them have.

* `learning` - the core: word sets, exercises, check of answers, repetition, a training session, today's training and statistics. It does not depend on NVDA or wxPython.
* `learning/exercises` - each exercise is one class with everything about it: the words, the question, the check of the answer and all its texts.
* `texts` - the other texts of the training and the texts about words and progress, also without NVDA and wxPython.
* `sound` - the recordings, the German voice of Windows and the playback.
* `windows` - the windows: each main one has its own module, the offers and the reminder are together in `offers.py`; `manager.py` decides which of them opens after which, `trainer.py` speaks and checks during the training.
* `background` - what the add-on does itself: the updates, the download of the recordings and the reminder.
* `configuration.py`, `storage.py`, `translation.py` - the options, the files of the user and the translation of the texts.

The word sets are in the folder `words` in the root of the repository, the build copies them into the package. The tests in `tests/unit/wortly` repeat the structure of the code.

### Adding an exercise
1. Create a subclass of `Exercise` in `learning/exercises`, in a suitable module or in a new one. It needs only `id`, `skills`, `name`, `shortName` and `getText()`. By default the German word is typed; everything else, for example the suitable words, the hints, the sound or the check, is changed by overriding what is described in `base.py`. If the answer is not in German, for example in digits, set `isAnswerInGerman = False`. Import `_` from `translation.py` in every module with texts, otherwise they stay in English. Make translated texts properties (`@property`), as in the other exercises: a class attribute is computed before the translations are loaded, so its text stays in English.
2. Add it to the list `EXERCISES` in `learning/exercises/__init__.py`. The order is that of the window and of the path of a new word. A new word goes through the exercise in today's training only if its `isInPath()` allows it.
3. Never change `id` and `skills` after a release: they are in the files of the users.
4. Add the names to `test_saved_names_are_never_changed` in `tests/unit/wortly/learning/test_exercises.py`, and tests of the exercise itself. The same file has small examples.
5. Generate the `.pot` file, translate the new texts in `addon/locale` and describe the exercise in all `readme.md` files.

No other module has to be changed.

An exercise asks only about words of the word sets: the progress and the repetition find a word by its set, so questions made up by the exercise itself, for example random numbers, would never be repeated. To learn numbers or times, add a word set with them and give the digits in `number`: "47", a time "3:15" or a price "2,50", always with cents: "34,00". The exercise "Numbers, times and prices, by ear" asks about such words.

### Adding a word set
1. Create a file in the folder `words`, for example `words/a1/garten.json`, by the example of another set. Its `id` is the path without the extension: `a1/garten`. The title is given in Ukrainian and German, the translations of the words in Ukrainian. The `id` of each word is unique in the set and consists of small Latin letters, digits, `-` and `_`.
2. Add the set to `words/index.json`: the same `id`, `version`, `level` and `title`, the path of the file and the number of words. The order is that of the list in the window.
3. Each word has an example sentence: `de` and its translation `uk`. If the word is written there in another form, give it in `form`, for example "Sprachen" or "fülle aus". `also` lists other words that fit into the same place, `orders` the same sentence with other right orders of words that begins with the same word. In `orders` and `also` every variant must be right German: the exercises with sentences accept them. To ask about a preposition of the sentence, give it in `preposition` with the article that follows it, for example "auf dem", and other right answers in `prepositionAlso`.
4. Run the tests: they check all sets. The add-on skips a set with an error and writes the reason to the NVDA log.
5. Never change the `id` of a set or of a word after a release: the progress and the recordings are found by them.
6. Update the number of sets and words and the list of topics in all `readme.md` files. Recordings are not required: without them a German voice of Windows is used.

### Adding a language of the translations
1. Create a folder with the code of the language, for example `words/translations/pl`, and in it a file for each word set with the same path as that of the set, for example `words/translations/pl/a1/arzt.json`. Follow the Belarusian files.
2. Each file has the title of the set and for the `id` of each word its `translations`, the translation of the sentence `example` and, if necessary, other accepted translations `also` and a clarification `hint`. The first of the `translations` is the question, so words with the same one need a hint. If different German words have any other of the `translations` in common, all of them except one need a hint too, unless they are synonyms from `deAlso`.
3. Translate the texts of the add-on in `addon/locale` and this guide in `addon/doc`: the language is chosen for both the words and the texts.
4. Add the language to the tests `test_wordsets.py`, `test_translations.py` and `tests/wortlySupport/case.py` and run them. After that it appears in the settings by itself, the code is not changed.
5. Whoever adds a word or a word set later translates it into all languages: a set without a complete translation is skipped in that language.

### Recordings of words
The recordings are kept in the folder `wortly-words` next to this repository and are published in the pre-release `audio`, which always stays the same: only its files are replaced. [GitHub CLI](https://cli.github.com/) is required.

1. `uv run python tools/publish_recordings.py` - check the recordings and list the new and changed sets, nothing is sent;
2. `uv run python tools/publish_recordings.py --publish` - upload them.

The WAV files are the originals. `tools/voices/compress.py` makes MP3 files of them in `wortly-words/mp3`, and only these are published. Windows decodes them; in its editions "N" without the Media Feature Pack a German voice is used instead.

New word sets are found by their files `audio.json`. The tools that create synthetic recordings are in the folder `tools/voices`, their usage is described at the beginning of each file.

[1]: https://github.com/grisov/wortly/releases
