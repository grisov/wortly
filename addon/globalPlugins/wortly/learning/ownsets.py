# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The word sets that the user writes as text files. This module does not depend on NVDA.

Each file is a set with the name of the file, each line is a word: "der Garten, die Gärten = сад; садок".
A line that begins with ">" is the example of the word before it, one that begins with "#" is a comment.
"""

import re
import unicodedata
from dataclasses import dataclass, replace
from enum import Enum, auto
from pathlib import Path

from .answers import clean, cleanTranslation
from .wordsets import ARTICLES, Word, WordSet

# The ids of these sets begin with it, so they never coincide with those of the bundled sets
OWN_PREFIX = "own/"
SEPARATOR = "="
EXAMPLE_MARK = ">"
COMMENT_MARK = "#"
# A clarification after the translation that is asked: "замок (на дверях)"
HINT = re.compile(r"\(([^()]*)\)\s*$")
# It ends a phrase, which may begin with an article too: "Das Wetter ist schön."
PHRASE_ENDS = (".", "!", "?", "…")
MAX_FILE_SIZE = 1 << 20
MAX_LENGTH = 200


class Flaw(Enum):
	"""What is wrong in a file."""

	UNREADABLE = auto()
	TOO_LARGE = auto()
	NO_SEPARATOR = auto()
	# There is no German word or no translation
	EMPTY_PART = auto()
	TOO_LONG = auto()
	# There is something else than "die ..." after the comma
	WRONG_PLURAL = auto()
	REPEATED = auto()
	# An example before the first word, or the second one of the same word
	EXTRA_EXAMPLE = auto()


@dataclass(frozen=True)
class Problem:
	"""A line that is skipped."""

	file: str
	flaw: Flaw
	# From 1, 0 if the whole file is skipped
	line: int = 0


class _LineError(ValueError):
	def __init__(self, flaw: Flaw) -> None:
		super().__init__(flaw.name)
		self.flaw = flaw


def _splitLine(line: str) -> tuple[str, str]:
	"""Divide a line into the German part and the translation."""
	if len(line) > MAX_LENGTH * 2:
		raise _LineError(Flaw.TOO_LONG)
	german, separator, translation = line.partition(SEPARATOR)
	if not separator:
		raise _LineError(Flaw.NO_SEPARATOR)
	german, translation = " ".join(german.split()), " ".join(translation.split())
	if not any(map(str.isalpha, german)) or not any(map(str.isalnum, translation)):
		raise _LineError(Flaw.EMPTY_PART)
	if max(len(german), len(translation)) > MAX_LENGTH:
		raise _LineError(Flaw.TOO_LONG)
	return german, translation


def _parseNoun(german: str) -> tuple[str, str, str | None] | None:
	"""Read the article, the noun and its plural, None if it is not a noun with an article."""
	singular, comma, plural = (part.strip() for part in german.partition(","))
	article, _space, noun = singular.partition(" ")
	article = article.lower()
	if article not in ARTICLES or not noun[:1].isupper():
		return None
	if not comma:
		return article, clean(noun), None
	pluralArticle, _space, pluralNoun = plural.partition(" ")
	if pluralArticle.lower() != "die" or not pluralNoun[:1].isupper():
		raise _LineError(Flaw.WRONG_PLURAL)
	return article, clean(noun), clean(pluralNoun)


def _parseWord(line: str, language: str) -> Word:
	german, translation = _splitLine(line)
	noun = None if german.endswith(PHRASE_ENDS) else _parseNoun(german)
	# A comma may belong to a phrase: "Ja, bitte = Так, будь ласка"
	separators = "[;,]" if noun or " " not in german else ";"
	# There may be a comma in a clarification too
	parts = re.split(rf"{separators}(?![^()]*\))", translation)
	# A clarification alone is not a translation
	first, *others = [text for part in parts if cleanTranslation(text := clean(part))] or [""]
	if not first:
		raise _LineError(Flaw.EMPTY_PART)
	found = HINT.search(first)
	hint = found[1].strip() if found else ""
	translations = (first[: found.start()].strip() if found else first, *others)
	if noun is None:
		kind = "phrase" if " " in german else "other"
		return Word(german, kind, german, translations, hint=hint, language=language)
	article, singular, plural = noun
	return Word(
		id=f"{article} {singular}",
		type="noun",
		de=singular,
		translations=translations,
		article=(article,),
		plural=plural,
		pluralOnly=article == "die" and plural == singular,
		hint=hint,
		language=language,
	)


def parseOwnSet(name: str, text: str, language: str) -> tuple[WordSet | None, list[Problem]]:
	"""Read the text of a file, wrong lines are skipped.

	:param name: the name of the file without the extension, it is the title of the set
	:param text: the text of the file
	:param language: the language of the translations
	:return: the set, None if there are no words in it, and the skipped lines
	"""
	words: dict[str, Word] = {}
	problems: list[Problem] = []
	# The word to which an example may belong: not one from a skipped line
	current = ""
	# Invisible characters may be copied with a text, e.g. soft hyphens, but nobody types them
	text = "".join(char for char in unicodedata.normalize("NFC", text) if unicodedata.category(char) != "Cf")
	for number, item in enumerate(text.splitlines(), 1):
		line = item.strip()
		if not line or line.startswith(COMMENT_MARK):
			continue
		try:
			if line.startswith(EXAMPLE_MARK):
				german, translation = _splitLine(line[len(EXAMPLE_MARK) :])
				if not current or words[current].example:
					raise _LineError(Flaw.EXTRA_EXAMPLE)
				example = {"de": german, "translation": translation}
				words[current] = replace(words[current], example=example)
				continue
			current = ""
			word = _parseWord(line, language)
			if word.id in words:
				raise _LineError(Flaw.REPEATED)
			words[word.id] = word
			current = word.id
		except _LineError as error:
			problems.append(Problem(name, error.flaw, number))
	if not words:
		return None, problems
	wordSet = WordSet(OWN_PREFIX + name, 1, "", {language: name}, tuple(words.values()), language)
	return wordSet, problems


def _readText(file: Path) -> str:
	"""Read a file saved by Notepad in any Unicode encoding."""
	# The name becomes a part of the saved progress
	file.name.encode("utf-8")
	data = file.read_bytes()
	return data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")


def loadOwnSets(folder: Path, language: str) -> tuple[list[WordSet], list[Problem]]:
	"""Load the word sets of the user.

	:param folder: the folder with the text files, it may not exist
	:param language: the language of the translations
	:return: the sets in the order of their names, and what is skipped
	"""
	wordSets: list[WordSet] = []
	problems: list[Problem] = []
	for file in sorted(folder.glob("*.txt"), key=lambda item: item.name.lower()):
		try:
			if file.stat().st_size > MAX_FILE_SIZE:
				problems.append(Problem(file.stem, Flaw.TOO_LARGE))
				continue
			text = _readText(file)
		except (OSError, ValueError):
			problems.append(Problem(file.stem, Flaw.UNREADABLE))
			continue
		wordSet, skipped = parseOwnSet(file.stem, text, language)
		problems += skipped
		if wordSet:
			wordSets.append(wordSet)
	return wordSets, problems
