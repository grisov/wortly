# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The folder with the word sets of the user and what is wrong in them."""

import os
from collections.abc import Sequence
from pathlib import Path

import wx
from gui.message import MessageDialog
from logHandler import log

from ..configuration import ADDON_SUMMARY
from ..learning.ownsets import Flaw, Problem
from ..translation import _, ngettext

# More messages would be tiresome, the rest is told after these lines are corrected
MAX_PROBLEMS = 5


def _explainFlaw(flaw: Flaw) -> str:
	match flaw:
		case Flaw.UNREADABLE:
			# Translators: What is wrong in the file of a word set made by the user
			return _("the file can't be read, save it in the encoding UTF-8")
		case Flaw.TOO_LARGE:
			# Translators: What is wrong in the file of a word set made by the user
			return _("the file is too large, divide it into several ones")
		case Flaw.NO_SEPARATOR:
			# Translators: What is wrong in a line of a word set made by the user
			return _("there is no = between the German word and its translation")
		case Flaw.EMPTY_PART:
			# Translators: What is wrong in a line of a word set made by the user
			return _("the German word or its translation is missing")
		case Flaw.TOO_LONG:
			# Translators: What is wrong in a line of a word set made by the user
			return _("the line is too long")
		case Flaw.WRONG_PLURAL:
			# Translators: What is wrong in a line of a word set made by the user
			return _("after the comma there must be the plural with the article die")
		case Flaw.REPEATED:
			# Translators: What is wrong in a line of a word set made by the user
			return _("this word is already in the file")
		case Flaw.EXTRA_EXAMPLE:
			# Translators: What is wrong in a line of a word set made by the user
			return _("an example must follow its word, only one for each word")


def _describe(problem: Problem) -> str:
	if problem.line:
		# Translators: A wrong line in a word set made by the user, {file} is the name of its file
		template = _("{file}, line {line}: {flaw}.")
	else:
		# Translators: A wrong word set made by the user, {file} is the name of its file
		template = _("{file}: {flaw}.")
	return template.format(file=problem.file, line=problem.line, flaw=_explainFlaw(problem.flaw))


def tellProblems(problems: Sequence[Problem]) -> None:
	"""Tell which lines of the files are skipped.

	:param problems: the skipped lines, at least one
	"""
	# Translators: Shown when some lines in the word sets made by the user are wrong, the lines follow
	lines = [_("Your own word sets have mistakes, these lines are skipped:")]
	lines += map(_describe, problems[:MAX_PROBLEMS])
	rest = len(problems) - MAX_PROBLEMS
	if rest > 0:
		# Translators: Added to the list of wrong lines if there are more of them
		lines.append(ngettext("And {count} more line.", "And {count} more lines.", rest).format(count=rest))
	MessageDialog.alert("\n".join(lines), ADDON_SUMMARY)


def _getInstructions() -> tuple[str, str]:
	"""Get the name and the text of the file that explains how to make a word set."""
	# Translators: The name of the file with the instructions, without characters not allowed in names of files
	name = _("How to make a word set")
	lines = [
		# Translators: A line of the instructions in the folder of own word sets
		_("Each text file in this folder is a word set, the name of the file is its name in the list."),
		# Translators: A line of the instructions in the folder of own word sets
		_("Write each word on its own line: the German word, the sign = and the translation."),
		# Translators: A line of the instructions in the folder of own word sets
		_("Nouns are written with the article, and after a comma the plural if you want to learn it."),
		# Translators: A line of the instructions in the folder of own word sets
		_(
			"Separate several translations by a semicolon. A clarification in brackets is spoken with the question.",
		),
		# Translators: A line of the instructions in the folder of own word sets
		_("The next line may be an example sentence, it begins with the sign >."),
		# Translators: A line of the instructions in the folder of own word sets
		_("Lines that begin with the sign # are comments, as all lines of this file. For example:"),
		"",
		# Translators: An example in the instructions, translate only the part after the sign =
		_("der Garten, die Gärten = garden"),
		# Translators: An example in the instructions, translate only the part after the sign =
		_("> Der Garten ist groß. = The garden is big."),
		# Translators: An example in the instructions, translate only the part after the sign =
		_("das Schloss, die Schlösser = lock (on a door)"),
		# Translators: An example in the instructions, translate only the part after the sign =
		_("schnell = fast; quick"),
		"",
		# Translators: A line of the instructions in the folder of own word sets
		_("After you save a file, close the window of Wortly and open it again."),
	]
	return f"{name}.txt", "".join(f"# {line}".rstrip() + "\n" for line in lines)


def openFolder(folder: Path, parent: wx.Window | None) -> None:
	"""Open the folder with the word sets of the user in File Explorer, with the instructions in it.

	:param folder: the folder, it is created if it does not exist
	:param parent: the parent window of the error message
	"""
	try:
		folder.mkdir(parents=True, exist_ok=True)
		name, text = _getInstructions()
		instructions = folder / name
		if not instructions.exists():
			instructions.write_text(text, encoding="utf-8-sig")
		os.startfile(folder)
	except OSError:
		log.error(f"Unable to open {folder}", exc_info=True)
		# Translators: An error message
		MessageDialog.alert(_("The folder of your word sets could not be opened."), ADDON_SUMMARY, parent)
