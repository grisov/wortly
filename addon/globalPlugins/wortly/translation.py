# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The translation of the texts. This module does not depend on NVDA: the plugin gives it the translations.

All modules with translatable texts import the functions from here, so the texts can also be written
in the modules that know nothing about NVDA.
"""

from gettext import NullTranslations

_translations = NullTranslations()


def load(translations: NullTranslations) -> None:
	"""Use the translations of the add-on into the language of NVDA or the chosen one. Until then the texts are in English.

	:param translations: the translations
	"""
	global _translations
	_translations = translations


def _(text: str) -> str:
	"""Translate a text.

	:param text: the English text
	:return: the translated text
	"""
	return _translations.gettext(text)


def ngettext(singular: str, plural: str, count: int) -> str:
	"""Translate a text that depends on a number.

	:param singular: the English text for one
	:param plural: the English text for any other number
	:param count: the number
	:return: the translated text in the form for the number
	"""
	return _translations.ngettext(singular, plural, count)
