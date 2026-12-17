"""Offline regression tests. Run with python3 -B .github/test_stats.py."""

from datetime import date, timedelta
import json
import os
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import refresh_stats as stats


def calendar_page(start, days, active):
    cells = "".join(
        f'<td data-level="{int(i < active)}" data-date="{start + timedelta(days=i)}"></td>'
        for i in range(days)
    )
    return f'<h2 id="js-contribution-activity-description">{active} contributions</h2>' + cells


class Tests(unittest.TestCase):
    @patch.object(stats, "TODAY", date(2025, 1, 1))
    def test_leap_year_and_january(self):
        pages = [
            calendar_page(date(2024, 1, 1), 366, 45).replace("45 contributions", "1,234 contributions"),
            calendar_page(date(2025, 1, 1), 1, 0),
            calendar_page(date(2024, 1, 1), 365, 45),
        ]
        with patch.object(stats, "public", side_effect=pages):
            self.assertEqual(stats.calendar(2024), (1234, 45))
            self.assertEqual(stats.calendar(2025), (0, 0))
            with self.assertRaises(ValueError):
                stats.calendar(2024)

    @patch.dict(os.environ, {"GH_TOKEN": ""})
    def test_pagination_and_forks(self):
        page = [
            dict(id=i, owner={"login": stats.USER}, private=False, fork=i < 6, language="Python")
            for i in range(100)
        ]
        last = [dict(page[-1], id=100, language=None)]
        with patch.object(stats, "public", side_effect=map(json.dumps, (page, last))):
            self.assertEqual(stats.repositories(), (101, {"Python": 94, "Other or unclassified": 1}))

    @patch.dict(os.environ, {"GH_TOKEN": ""})
    def test_fail_closed(self):
        with patch.object(stats, "public", return_value='[{"private":true}]'):
            with self.assertRaises(ValueError):
                stats.repositories()
        with patch.object(stats, "public", return_value="<html>Try later</html>"):
            with self.assertRaises(ValueError):
                stats.render()

    @patch.object(stats, "TODAY", date(2027, 1, 1))
    @patch.object(stats, "repositories", return_value=(5, {"C & C++": 3}))
    @patch.object(stats, "calendar", return_value=(0, 0))
    def test_rolling_years_and_valid_svg(self, calendar, repos):
        output = stats.render()
        self.assertEqual([c.args[0] for c in calendar.call_args_list], [2024, 2025, 2026, 2027])
        self.assertEqual(set(output), {"README.md", "overview.svg", "overview-small.svg",
                                      "activity.svg", "activity-small.svg"})
        self.assertIn("01 Jan 2027", output["README.md"])
        self.assertIn("| Public repositories excluding forks | 3 |", output["README.md"])
        for name, data in output.items():
            if name.endswith(".svg"):
                ElementTree.fromstring(data)


if __name__ == "__main__":
    unittest.main()
