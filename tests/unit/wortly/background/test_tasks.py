# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""The timer of the background tasks."""

from unittest.mock import patch

from wortlySupport import errors, module
from wortlySupport.case import AddonTestCase

tasks = module("tasks")


class TestPeriodicTask(AddonTestCase):
	def test_failure_does_not_stop_the_task(self):
		class Task(tasks.PeriodicTask):
			looks = 0

			def _look(self):
				self.looks += 1
				raise RuntimeError("unexpected")

			def _getInterval(self):
				return 5

		with patch.object(tasks.core, "callLater") as callLater:
			task = Task(1)
			for looks in (1, 2):
				callLater.call_args.args[1]()
				self.assertEqual((task.looks, callLater.call_count, callLater.call_args.args[0]), (looks, looks + 1, 5))
			self.assertEqual(errors, ["Task of Wortly failed"] * 2)
			task.terminate()
			callLater.call_args.args[1]()
			self.assertEqual(task.looks, 2)
