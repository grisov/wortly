# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Numbers, times and prices typed in digits."""

import unittest

from wortlySupport import module

isSameNumber = module("learning.numbers").isSameNumber


class TestNumbers(unittest.TestCase):
	def check(self, number, right, wrong):
		for answers, expected in ((right, True), (wrong, False)):
			for answer in answers:
				with self.subTest(number=number, answer=answer):
					self.assertIs(isSameNumber(answer, number), expected)

	def test_numbers(self):
		self.check("47", ("47", " 47. ", "047"), ("74", "", "сорок сім", "4 7", "47 1", "-", "4,7", "47 €", "47 Uhr", "47,00"))
		self.check("1200", ("1200", "1 200", "1.200", "1,200", "1\u00a0200"), ("12 00", "120", "12000", "1.2"))
		self.check("1000000", ("1000000", "1 000 000", "1.000.000"), ("1000", "1 000", "1 0000 00"))
		self.check("1989", ("1989", "1989 рік", "1989 р.", "1989 год", "1989року"), ("1998", "1989 годин"))

	def test_whole_prices(self):
		self.check("34,00", ("34", "34 €", "€34", "34,00", "34.00 євро", "34 Euro", "34euro", "34 EUR", "34 еўра"), ("34,50", "43", "34 кг", "34 Cent", "34 Uhr"))
		self.check("1500,00", ("1500 євро", "1500", "1 500,00", "1.500 €"), ("15,00", "150"))

	def test_prices(self):
		self.check(
			"2,50",
			("2,50", "2.50", "2 50", "2,5", "2,50 €", "€ 2.50", "2 Euro 50 Cent", "2euro50", "2 євро 50 центів", "2 еўра, 50 цэнтаў"),
			("250", "2", "50", "2,05", "5,20", "2,500", "", "2:50", "2 Euro 5", "2 Uhr 50", "2 год 50 хв"),
		)
		self.check("5,05", ("5,05", "5 євро 5 центів", "5 Euro 5", "5 € 05"), ("5,5", "5,50", "5", "5 євро 50 центів"))
		self.check("0,89", ("0,89", "0,89 €", "89", "89 центів", "89 Cent", "89ct"), ("0,98", "98", "8,9", "890", "89 €", "89 Euro"))

	def test_times(self):
		self.check(
			"3:15",
			("3:15", "03:15", "15:15", "3.15", "3 15", "315", "1515", "3-15", "3 год 15 хв", "3 h 15", "15:15 Uhr", "3 гадзіны 15 хвілін"),
			("3:45", "3", "4:15", "27:15", "3:5", "", "3,15", "3 Euro 15", "3:15 €"),
		)
		self.check("3:00", ("3", "3:00", "15", "15:00", "300", "3 година", "3 Uhr"), ("13", "3:30", "30", "3 Euro"))
		# Midnight is twelve at night
		self.check("12:30", ("12:30", "0:30", "00:30", "1230"), ("1:30", "24:30", "11:30"))

	def test_exact_times(self):
		self.check("16:30", ("16:30", "1630", "16.30", "16 Uhr 30"), ("4:30", "16", "6:30", "16 Euro 30", "16,30"))
		self.check("18:05", ("18:05", "18 Uhr 5"), ("18:50", "18 Uhr 50"))
		self.check("0:30", ("0:30", "00:30", "030"), ("12:30", "30"))

	def test_pasted_text(self):
		self.check("47", (), ("4" * 5000,))
		self.check("2,50", (), ("2" * 5000,))


if __name__ == "__main__":
	unittest.main()
