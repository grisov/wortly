# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The word sets bundled with the add-on: loading and validation. This module does not depend on NVDA."""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

# The version of the format of the index and of the word sets
FORMAT = 1
INDEX_FILE = "index.json"
WORD_TYPES = ("noun", "verb", "adjective", "adverb", "phrase", "other")
ARTICLES = ("der", "die", "das")
VERB_FORMS = ("present3", "preterite", "participle", "auxiliary")
# Identifiers are used as folder and file names of the recordings and as keys of the saved progress
SET_ID = re.compile(r"[a-z0-9_-]+(/[a-z0-9_-]+)*")
WORD_ID = re.compile(r"[a-z0-9_-]+")


class WordSetError(ValueError):
	"""The data of a word set are not valid."""


def _addArticle(article: tuple[str, ...], de: str) -> str:
	return ", ".join(f"{item} {de}" for item in article) or de


@dataclass(frozen=True)
class Synonym:
	"""Another German word accepted instead of the word being learned."""

	de: str
	# Empty for a word without an article
	article: tuple[str, ...] = ()

	@property
	def full(self) -> str:
		"""The synonym with its article, e.g. "der Doktor"."""
		return _addArticle(self.article, self.de)


@dataclass(frozen=True)
class Word:
	"""A German word with its translations."""

	id: str
	type: str
	de: str
	# Accepted Ukrainian translations, the first one is spoken as the question
	uk: tuple[str, ...]
	# Empty for a word without an article
	article: tuple[str, ...] = ()
	plural: str | None = None
	# Accepted German synonyms
	deAlso: tuple[Synonym, ...] = ()
	# A clarification in Ukrainian spoken with the question
	hint: str = ""
	forms: Mapping[str, str] = field(default_factory=dict[str, str], hash=False)
	example: Mapping[str, str] = field(default_factory=dict[str, str], hash=False)

	@property
	def isNoun(self) -> bool:
		"""Whether the word is a noun, which has an article and a capital letter."""
		return self.type == "noun"

	@property
	def full(self) -> str:
		"""The word with its article, e.g. "der Arzt"; every variant if there is more than one article."""
		return _addArticle(self.article, self.de)


@dataclass(frozen=True)
class WordSet:
	"""A set of words on one topic."""

	id: str
	version: int
	level: str
	title: Mapping[str, str]
	words: tuple[Word, ...]


def _check(condition: bool, message: str) -> None:
	if not condition:
		raise WordSetError(message)


def _getDict(data: object, where: str) -> dict[str, Any]:
	if not isinstance(data, dict):
		raise WordSetError(f"{where}: an object is expected")
	return cast(dict[str, Any], data)


def _getText(data: Mapping[str, Any], key: str, where: str, optional: bool = False) -> str:
	value = data.get(key, "" if optional else None)
	if not isinstance(value, str) or not (optional or value.strip()):
		raise WordSetError(f"{where}: {key!r} must be a text")
	return value


def _getTexts(data: Mapping[str, Any], key: str, where: str, optional: bool = False) -> tuple[str, ...]:
	values = data.get(key, [] if optional else None)
	if not isinstance(values, list) or not (optional or values):
		raise WordSetError(f"{where}: {key!r} must be a list of texts")
	for value in values:
		_check(isinstance(value, str) and bool(value.strip()), f"{where}: {key!r} has an empty or wrong item")
	return tuple(cast(list[str], values))


def _getTextDict(data: Mapping[str, Any], key: str, names: tuple[str, ...], where: str) -> dict[str, str]:
	values = _getDict(data.get(key), f"{where}: {key!r}")
	return {name: _getText(values, name, f"{where}: {key!r}") for name in names}


def _checkHeader(data: Mapping[str, Any], where: str) -> None:
	_check(data.get("format") == FORMAT, f"{where}: unsupported format {data.get('format')!r}")


def _getArticle(data: Mapping[str, Any], isNoun: bool, where: str) -> tuple[str, ...]:
	article = _getTexts(data, "article", where, optional=True)
	_check(all(value in ARTICLES for value in article), f"{where}: unknown article in {article!r}")
	_check(len(set(article)) == len(article), f"{where}: a repeated article")
	_check(not article or isNoun, f"{where}: only a noun has an article")
	return article


def _parseSynonyms(data: object, isNoun: bool, where: str) -> tuple[Synonym, ...]:
	if not isinstance(data, list):
		raise WordSetError(f"{where}: 'deAlso' must be a list")
	synonyms: list[Synonym] = []
	for item in cast(list[object], data):
		synonym = _getDict(item, f"{where}: a synonym")
		article = _getArticle(synonym, isNoun, f"{where}: a synonym")
		_check(bool(article) or not isNoun, f"{where}: a synonym of a noun has no article")
		synonyms.append(Synonym(_getText(synonym, "de", f"{where}: a synonym"), article))
	return tuple(synonyms)


def parseWord(data: object, where: str) -> Word:
	"""Validate a word of a set.

	:param data: the decoded JSON object
	:param where: the place in the data mentioned in the errors
	:return: the word
	:raises WordSetError: if the data are not valid
	"""
	item = _getDict(data, where)
	wordId = _getText(item, "id", where)
	_check(WORD_ID.fullmatch(wordId) is not None, f"{where}: wrong id {wordId!r}")
	where = f"{where} ({wordId})"
	wordType = _getText(item, "type", where)
	_check(wordType in WORD_TYPES, f"{where}: unknown type {wordType!r}")
	isNoun = wordType == "noun"
	plural = item.get("plural")
	_check(plural is None or (isinstance(plural, str) and bool(plural.strip())), f"{where}: wrong plural")
	return Word(
		id=wordId,
		type=wordType,
		de=_getText(item, "de", where),
		uk=_getTexts(item, "uk", where),
		article=_getArticle(item, isNoun, where),
		plural=plural,
		deAlso=_parseSynonyms(item.get("deAlso", []), isNoun, where),
		hint=_getText(item, "hint", where, optional=True),
		forms=_getTextDict(item, "forms", VERB_FORMS, where) if wordType == "verb" else {},
		example=_getTextDict(item, "example", ("de", "uk"), where) if "example" in item else {},
	)


def parseWordSet(data: object, entry: Mapping[str, Any]) -> WordSet:
	"""Validate a word set and its agreement with the index.

	:param data: the decoded JSON object of the set
	:param entry: the entry of the set in the index
	:return: the word set
	:raises WordSetError: if the data are not valid or differ from the index
	"""
	where = str(entry.get("id"))
	item = _getDict(data, where)
	_checkHeader(item, where)
	for key in ("id", "version", "level", "title"):
		_check(item.get(key) == entry.get(key), f"{where}: {key!r} differs from the index")
	setId = _getText(item, "id", where)
	_check(SET_ID.fullmatch(setId) is not None, f"wrong set id {setId!r}")
	version = item.get("version")
	if not isinstance(version, int) or isinstance(version, bool) or version < 1:
		raise WordSetError(f"{where}: wrong version {version!r}")
	items = item.get("words")
	if not isinstance(items, list) or not items:
		raise WordSetError(f"{where}: there are no words")
	words = tuple(parseWord(word, f"{where}, word {number}") for number, word in enumerate(items, 1))
	_check(len({word.id for word in words}) == len(words), f"{where}: the ids of the words are not unique")
	_check(entry.get("words") == len(words), f"{where}: the number of words differs from the index")
	return WordSet(
		id=setId,
		version=version,
		level=_getText(item, "level", where),
		title=_getTextDict(item, "title", ("uk", "de"), where),
		words=words,
	)


def _readJson(file: Path) -> object:
	return json.loads(file.read_text(encoding="utf-8"))


def loadWordSets(folder: Path) -> tuple[list[WordSet], list[str]]:
	"""Load all word sets listed in the index, a broken set is skipped.

	:param folder: the folder with the index
	:return: the valid word sets in the order of the index and the descriptions of the errors
	"""
	wordSets: list[WordSet] = []
	errors: list[str] = []
	try:
		index = _getDict(_readJson(folder / INDEX_FILE), INDEX_FILE)
		_checkHeader(index, INDEX_FILE)
		entries = index.get("sets")
		if not isinstance(entries, list):
			raise WordSetError(f"{INDEX_FILE}: 'sets' must be a list")
	except (OSError, ValueError) as error:
		return [], [f"Unable to load the index of word sets: {error}"]
	for number, item in enumerate(entries, 1):
		try:
			entry = _getDict(item, f"{INDEX_FILE}, set {number}")
			file = (folder / _getText(entry, "file", f"{INDEX_FILE}, set {number}")).resolve()
			_check(file.is_relative_to(folder.resolve()), f"{file} is outside the folder of word sets")
			wordSet = parseWordSet(_readJson(file), entry)
			_check(all(other.id != wordSet.id for other in wordSets), f"{wordSet.id}: a repeated set")
			wordSets.append(wordSet)
		except (OSError, ValueError) as error:
			errors.append(f"The word set {number} is skipped: {error}")
	return wordSets, errors
