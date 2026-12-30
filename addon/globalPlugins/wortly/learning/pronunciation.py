# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""What can be played in German. This module does not depend on NVDA."""

from enum import StrEnum
from typing import NamedTuple


class RecordingKind(StrEnum):
	"""What is recorded: the word alone, with its article, in the plural, the three forms of a verb,
	its forms in the present and in the preterite or the example sentence."""

	WORD = "word"
	ARTICLE = "article"
	PLURAL = "plural"
	FORMS = "forms"
	# Every recording is described with its text, e.g. "du gingst"
	CONJUGATION = "conjugation"
	SENTENCE = "sentence"


class Pronunciation(NamedTuple):
	"""A German text to be played."""

	# Spoken by a German voice if there is no recording
	text: str
	# Which recordings of the word contain the text, None if it is never recorded
	kind: RecordingKind | None = None
