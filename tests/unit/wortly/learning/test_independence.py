# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The core of the add-on works without NVDA and wxPython."""

import ast
import sys
import unittest

from wortlySupport import ROOT

ADDON = ROOT / "addon/globalPlugins/wortly"


class TestIndependence(unittest.TestCase):
	def test_only_the_standard_library_is_imported(self):
		files = [*ADDON.glob("learning/**/*.py"), *ADDON.glob("texts/*.py"), ADDON / "translation.py"]
		self.assertGreater(len(files), 15)
		for file in files:
			package = file.relative_to(ADDON.parent).parts[:-1]
			for node in ast.walk(ast.parse(file.read_bytes())):
				with self.subTest(file=file.name, line=getattr(node, "lineno", 0)):
					if isinstance(node, ast.Import):
						for name in node.names:
							self.assertIn(name.name.split(".")[0], sys.stdlib_module_names)
					elif isinstance(node, ast.ImportFrom) and not node.level:
						self.assertIn(node.module.split(".")[0], sys.stdlib_module_names)
					elif isinstance(node, ast.ImportFrom):
						parts = [*package[: len(package) - node.level + 1], *(node.module or "").split(".")]
						self.assertIn(parts[1], ("learning", "texts", "translation"))
