# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The word sets bundled with the add-on: loading and validation. This module does not depend on NVDA."""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, cast

from .numbers import FORMAT as NUMBER_FORMAT

# The version of the format of the index and of the word sets
FORMAT = 1
INDEX_FILE = "index.json"
# The word sets themselves have the translations into this language. Those into the others are in separate files:
# <folder of the word sets>/translations/<language>/<id of the set>.json
BASE_LANGUAGE = "uk"
TRANSLATIONS_FOLDER = "translations"
LANGUAGE = re.compile(r"[a-z]{2,3}")
WORD_TYPES = ("noun", "verb", "adjective", "adverb", "phrase", "other")
ARTICLES = ("der", "die", "das")
VERB_FORMS = ("present3", "preterite", "participle", "auxiliary")
TENSES = ("present", "preterite")
# ich, du, er/sie/es, wir, ihr, sie/Sie
PERSON_COUNT = 6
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
	"""A German word with its translations into one language."""

	id: str
	type: str
	de: str
	# Accepted translations, the first one is spoken as the question
	translations: tuple[str, ...]
	# Empty for a word without an article
	article: tuple[str, ...] = ()
	plural: str | None = None
	# Other right plural forms
	pluralAlso: tuple[str, ...] = ()
	# Whether the noun is used only in the plural, so its article is always the same
	pluralOnly: bool = False
	# Other accepted translations, the user is not told them as the right answer
	translationsAlso: tuple[str, ...] = ()
	# Accepted German synonyms
	deAlso: tuple[Synonym, ...] = ()
	# A clarification spoken with the question, in the language of the translations
	hint: str = ""
	# The language of the translations
	language: str = BASE_LANGUAGE
	# The same in digits if the word is a number, a time or a price, in the format of the module numbers
	number: str = ""
	forms: Mapping[str, str] = field(default_factory=dict[str, str], hash=False)
	# The accepted forms of a verb by the tense and the number of the person; empty for an impersonal verb
	conjugation: Mapping[str, tuple[tuple[str, ...], ...]] = field(
		default_factory=dict[str, tuple[tuple[str, ...], ...]],
		hash=False,
	)
	# A sentence "de", its "translation" and "form": how the word is written in the sentence, if not as de.
	# "preposition" is the one to be learned with the sentence, together with its article if there is one: "auf dem"
	example: Mapping[str, str] = field(default_factory=dict[str, str], hash=False)
	# Other words that fit into the gap in the sentence and have the same meaning there, in the form it needs
	exampleAlso: tuple[str, ...] = ()
	# Other prepositions, or the same with another article, that fit instead of "preposition" in the example
	prepositionAlso: tuple[str, ...] = ()
	# The same sentence with other right orders of its words, the first word is the same
	exampleOrders: tuple[str, ...] = ()

	@property
	def isNoun(self) -> bool:
		"""Whether the word is a noun, which has an article and a capital letter."""
		return self.type == "noun"

	@property
	def full(self) -> str:
		"""The word with its article, e.g. "der Arzt"; every variant if there is more than one article."""
		return _addArticle(self.article, self.de)

	@property
	def fullPlural(self) -> str:
		"""The main plural form with its article, e.g. "die Ärzte"; empty if there is no plural."""
		return f"die {self.plural}" if self.plural else ""


@dataclass(frozen=True)
class WordSet:
	"""A set of words on one topic."""

	id: str
	version: int
	level: str
	title: Mapping[str, str]
	words: tuple[Word, ...]
	# The language of the translations, there is always a title in it
	language: str = BASE_LANGUAGE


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


def _checkTexts(values: object, where: str, optional: bool = False) -> tuple[str, ...]:
	if not isinstance(values, list) or not (optional or values):
		raise WordSetError(f"{where} must be a list of texts")
	for value in cast(list[object], values):
		_check(isinstance(value, str) and bool(value.strip()), f"{where} has an empty or wrong item")
	return tuple(cast(list[str], values))


def _getTexts(data: Mapping[str, Any], key: str, where: str, optional: bool = False) -> tuple[str, ...]:
	return _checkTexts(data.get(key, [] if optional else None), f"{where}: {key!r}", optional)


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


def _parseConjugation(data: object, where: str) -> dict[str, tuple[tuple[str, ...], ...]]:
	tenses = _getDict(data, f"{where}: 'conjugation'")
	result: dict[str, tuple[tuple[str, ...], ...]] = {}
	for tense in TENSES:
		persons = tenses.get(tense)
		if not isinstance(persons, list) or len(cast(list[object], persons)) != PERSON_COUNT:
			raise WordSetError(f"{where}: {tense!r} must have {PERSON_COUNT} persons")
		result[tense] = tuple(
			_checkTexts(forms, f"{where}: {tense!r}, person {number}")
			for number, forms in enumerate(cast(list[object], persons), 1)
		)
	return result


def _parseExample(data: object, where: str) -> dict[str, str]:
	where = f"{where}: 'example'"
	example = _getDict(data, where)
	result = {"de": _getText(example, "de", where), "translation": _getText(example, BASE_LANGUAGE, where)}
	for key in ("form", "preposition"):
		if key in example:
			result[key] = _getText(example, key, where)
	return result


def _getExampleTexts(item: Mapping[str, Any], key: str, where: str) -> tuple[str, ...]:
	return _getTexts(item.get("example", {}), key, f"{where}: 'example'", optional=True)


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
	pluralAlso = _getTexts(item, "pluralAlso", where, optional=True)
	_check(isNoun or not (plural or pluralAlso), f"{where}: only a noun has a plural")
	_check(bool(plural) or not pluralAlso, f"{where}: 'pluralAlso' without a plural")
	word = _getText(item, "de", where)
	article = _getArticle(item, isNoun, where)
	pluralOnly = item.get("pluralOnly", False)
	_check(isinstance(pluralOnly, bool), f"{where}: 'pluralOnly' must be true or false")
	_check(
		not pluralOnly or (plural == word and article == ("die",)),
		f"{where}: a noun used only in the plural must have the article die and the same plural",
	)
	number = _getText(item, "number", where, optional=True)
	_check(not number or NUMBER_FORMAT.fullmatch(number) is not None, f"{where}: wrong number {number!r}")
	_check(wordType == "verb" or "conjugation" not in item, f"{where}: only a verb has a conjugation")
	return Word(
		id=wordId,
		type=wordType,
		de=word,
		translations=_getTexts(item, BASE_LANGUAGE, where),
		translationsAlso=_getTexts(item, f"{BASE_LANGUAGE}Also", where, optional=True),
		article=article,
		plural=plural,
		pluralAlso=pluralAlso,
		pluralOnly=pluralOnly,
		deAlso=_parseSynonyms(item.get("deAlso", []), isNoun, where),
		hint=_getText(item, "hint", where, optional=True),
		number=number,
		forms=_getTextDict(item, "forms", VERB_FORMS, where) if wordType == "verb" else {},
		conjugation=_parseConjugation(item["conjugation"], where) if "conjugation" in item else {},
		example=_parseExample(item["example"], where) if "example" in item else {},
		exampleAlso=_getExampleTexts(item, "also", where),
		prepositionAlso=_getExampleTexts(item, "prepositionAlso", where),
		exampleOrders=_getExampleTexts(item, "orders", where),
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
		title=_getTextDict(item, "title", (BASE_LANGUAGE, "de"), where),
		words=words,
	)


def _readJson(file: Path) -> object:
	return json.loads(file.read_text(encoding="utf-8"))


def translateWordSet(wordSet: WordSet, data: object, language: str) -> WordSet:
	"""Replace the translations of a word set with those into another language.

	:param wordSet: the word set
	:param data: the decoded JSON object with the translations
	:param language: their language
	:return: the same words with the other translations
	:raises WordSetError: if the translations are not valid or not complete
	"""
	where = f"{wordSet.id}, {language}"
	item = _getDict(data, where)
	_checkHeader(item, where)
	_check(item.get("set") == wordSet.id, f"{where}: another set {item.get('set')!r}")
	_check(item.get("language") == language, f"{where}: another language {item.get('language')!r}")
	items = _getDict(item.get("words"), f"{where}: 'words'")
	differences = items.keys() ^ {word.id for word in wordSet.words}
	_check(not differences, f"{where}: absent or unknown words {sorted(differences)}")

	def translate(word: Word) -> Word:
		place = f"{where} ({word.id})"
		texts = _getDict(items[word.id], place)
		example = {**word.example, "translation": _getText(texts, "example", place)} if word.example else {}
		return replace(
			word,
			language=language,
			translations=_getTexts(texts, "translations", place),
			translationsAlso=_getTexts(texts, "also", place, optional=True),
			hint=_getText(texts, "hint", place, optional=True),
			example=example,
		)

	return replace(
		wordSet,
		language=language,
		title={**wordSet.title, language: _getText(item, "title", where)},
		words=tuple(map(translate, wordSet.words)),
	)


def findLanguages(folder: Path) -> list[str]:
	"""Find the languages into which the words are translated.

	:param folder: the folder with the index
	:return: the codes of the languages, the base one is the first
	"""
	try:
		names = sorted(item.name for item in (folder / TRANSLATIONS_FOLDER).iterdir() if item.is_dir())
	except OSError:
		names = []
	return [BASE_LANGUAGE, *(name for name in names if LANGUAGE.fullmatch(name) and name != BASE_LANGUAGE)]


def loadWordSets(folder: Path, language: str = BASE_LANGUAGE) -> tuple[list[WordSet], list[str]]:
	"""Load all word sets listed in the index, a broken set is skipped.

	:param folder: the folder with the index
	:param language: the language of the translations, one of findLanguages()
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
			if language != BASE_LANGUAGE:
				translations = folder / TRANSLATIONS_FOLDER / language / f"{wordSet.id}.json"
				wordSet = translateWordSet(wordSet, _readJson(translations), language)
			wordSets.append(wordSet)
		except (OSError, ValueError) as error:
			errors.append(f"The word set {number} is skipped: {error}")
	return wordSets, errors
