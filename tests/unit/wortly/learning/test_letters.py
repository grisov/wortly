# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The splitting of the messages into the parts in different alphabets."""

import unittest

from wortlySupport import module

splitByAlphabet = module("letters").splitByAlphabet


class TestAlphabets(unittest.TestCase):
	def test_split(self):
		for text, parts in (
			("", [("", False)]),
			("1, 2.", [("1, 2.", False)]),
			("Right.", [("Right.", False)]),
			("«м\u0301’яч» 2", [("«м\u0301’яч» 2", True)]),
			("Right. 1 лікар, урач. der Arzt", [("Right. 1 ", False), ("лікар, урач. ", True), ("der Arzt", False)]),
			("м\u02bcяч", [("м\u02bcяч", True)]),
			("ўчора ä", [("ўчора ", True), ("ä", False)]),
		):
			self.assertEqual(splitByAlphabet(text), parts)
			self.assertEqual("".join(part for part, _isCyrillic in parts), text)
