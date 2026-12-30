"""Tests for listing every album / notice, not just the newest 100."""
from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

try:
    import fetch
except ImportError:  # pragma: no cover - requests not installed
    fetch = None


@unittest.skipIf(fetch is None, "requests not installed")
class ListAllTest(unittest.TestCase):
    def test_all_albums_although_kidsnote_ignores_the_cursor(self):
        items = [{"id": i} for i in range(274)]

        def get(url, **_):
            size = int(parse_qs(urlparse(url).query)["page_size"][0])
            body = {"results": items[:size], "next": "abc" if size < len(items) else None}
            return mock.Mock(json=lambda: body)
        self.assertEqual(len(fetch._list_albums(mock.Mock(get=get), 1)), 274)

    def ids(self, reports, notices):
        def rows(days):
            return [{"id": d, "created": d + "T09:00:00+09:00"} for d in days]
        return [n["id"] for n in fetch._notices_while_enrolled(rows(notices), rows(reports))]

    def test_notices_before_and_after_enrolment_are_dropped(self):
        self.assertEqual(
            self.ids(["2018-07-10", "2021-02-20"],
                     ["2018-05-01", "2018-06-15", "2020-01-01", "2021-03-10", "2021-06-01"]),
            ["2018-06-15", "2020-01-01", "2021-03-10"])

    def test_current_child_keeps_new_notices_after_a_long_vacation(self):
        def ago(n):
            return (datetime.now() - timedelta(days=n)).date().isoformat()
        self.assertEqual(self.ids([ago(400), ago(60)], [ago(900), ago(1)]), [ago(1)])

    def test_no_reports_keeps_everything(self):
        self.assertEqual(self.ids([], ["2020-01-01"]), ["2020-01-01"])


if __name__ == "__main__":
    unittest.main()
