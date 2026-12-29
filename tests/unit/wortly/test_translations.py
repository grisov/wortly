# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The translations of the interface and of the documentation are complete and match the English texts."""

import ast
import json
import re
import unittest

from wortlySupport import ROOT
from wortlySupport.case import LANGUAGES


def findTexts():
	"""Find the translatable texts in the source code: the plural by the singular, None if there is no plural."""
	texts = {}
	for file in (ROOT / "buildVars.py", *(ROOT / "addon/globalPlugins/wortly").rglob("*.py")):
		for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
			if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("_", "ngettext"):
				values = [item.value for item in node.args if isinstance(item, ast.Constant)]
				if values:
					texts[values[0]] = values[1] if node.func.id == "ngettext" else None
	return texts


def findImportTimeTexts(tree):
	"""Find the texts translated while a module is imported: outside functions, but also in their decorators and defaults."""
	texts, nodes = [], [tree]
	while nodes:
		node = nodes.pop(0)
		if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("_", "ngettext"):
			texts.append(ast.literal_eval(node.args[0]))
		if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
			nodes += [node.args, *getattr(node, "decorator_list", [])]
		else:
			nodes += ast.iter_child_nodes(node)
	return texts


def readTranslations(language):
	"""Read all forms of the translated texts by the English ones."""
	content = (ROOT / f"addon/locale/{language}/LC_MESSAGES/nvda.po").read_text(encoding="utf-8")
	result = {}
	for block in content.split("\n\n"):
		fields = {}
		for name, value in re.findall(r'^(msg\S+) ((?:".*"\n?)+)', block, re.MULTILINE):
			fields[name] = "".join(json.loads(line) for line in value.splitlines())
		if fields.get("msgid"):
			result[fields["msgid"]] = [text for name, text in fields.items() if name.startswith("msgstr")]
	return result


def describe(text):
	"""What must be the same in every language: the fields to be filled in and the number of access keys."""
	return sorted(set(re.findall(r"\{\w+\}", text))), text.count("&")


class TestTranslations(unittest.TestCase):
	def test_every_language_is_tested(self):
		self.assertEqual({folder.name for folder in (ROOT / "addon/locale").iterdir()}, set(LANGUAGES))

	def test_functions_are_imported(self):
		"""NVDA has its own functions with the same names in builtins, which do not know the texts of the add-on."""
		package = ROOT / "addon/globalPlugins/wortly"
		for file in package.rglob("*.py"):
			if file == package / "translation.py":
				continue
			tree = ast.parse(file.read_bytes())
			# The import relative to the folder of the module, only at the top level
			level = len(file.relative_to(package).parts)
			imported = {
				name.asname or name.name for node in tree.body
				if isinstance(node, ast.ImportFrom) and (node.module, node.level) == ("translation", level) for name in node.names
			}
			used = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
			missing = used & {"_", "ngettext", "pgettext", "npgettext"} - imported
			self.assertEqual(missing, set(), file.relative_to(package))

	def test_nothing_is_translated_at_import(self):
		"""The translations are not loaded yet then, so the text would stay in English."""
		sample = """
a = _("module")
class Example:
	name = _("class")
	@decorate(_("decorator"))
	def method(self, text=_("default")):
		return _("function")
	later = lambda text=ngettext("lambda default", "", 1): _("lambda")
"""
		expected = {"module", "class", "decorator", "default", "lambda default"}
		self.assertEqual(set(findImportTimeTexts(ast.parse(sample))), expected)
		package = ROOT / "addon/globalPlugins/wortly"
		found = {file.relative_to(package).as_posix(): findImportTimeTexts(ast.parse(file.read_bytes())) for file in package.rglob("*.py")}
		# The descriptions of the commands: __init__.py loads the translations before them
		self.assertEqual(
			{name: texts for name, texts in found.items() if texts},
			{"__init__.py": ["Start today's training of Wortly", "Open Wortly"]},
			"A translated text must be in a function or a property",
		)

	def test_interface(self):
		texts = findTexts()
		self.assertGreater(len(texts), 200)
		for language, forms in (("uk", 3), ("de", 2), ("be", 3)):
			translations = readTranslations(language)
			self.assertEqual(set(texts), set(translations), language)
			for text, plural in texts.items():
				self.assertEqual(len(translations[text]), forms if plural else 1, text)
				for translated in translations[text]:
					self.assertTrue(translated.strip(), text)
					self.assertEqual(describe(translated), describe(text), (language, text))

	def test_documentation_has_the_same_structure(self):
		def getStructure(file):
			lines = file.read_text(encoding="utf-8").splitlines()
			return [(match[0] if (match := re.match(r"#+ |\* |\d+\. |\[\d\]: .*", line)) else bool(line)) for line in lines]

		expected = getStructure(ROOT / "readme.md")
		for language in LANGUAGES:
			self.assertEqual(getStructure(ROOT / f"addon/doc/{language}/readme.md"), expected, language)
