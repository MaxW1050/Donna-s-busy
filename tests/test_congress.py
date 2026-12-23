"""The pollers follow the Congress that is actually sitting, so old bills stop collecting notes and headlines
once their Congress ends (the 119th ends on Jan 3, 2027).

Run: python3 -m unittest discover -s tests
"""
import json
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import update_bills as ub  # noqa: E402
import poll_live as pl  # noqa: E402
import poll_buzz as pb  # noqa: E402
import update_index as ui  # noqa: E402

LIVE = HERE / "fixtures" / "live"


class CongressDates(unittest.TestCase):
    def test_current_congress(self):
        self.assertEqual(ub.current_congress(date(2025, 1, 2)), 118)
        for d in (date(2025, 1, 3), date(2026, 12, 20), date(2027, 1, 2)):
            self.assertEqual(ub.current_congress(d), 119, d)
        self.assertEqual(ub.current_congress(date(2027, 1, 3)), 120)

    def test_session_of(self):
        self.assertEqual(ub.session_of(date(2025, 6, 1)), 1)
        self.assertEqual(ub.session_of(date(2026, 12, 20)), 2)
        self.assertEqual(ub.session_of(date(2027, 1, 2)), 2)
        self.assertEqual(ub.session_of(date(2027, 1, 10)), 1)

    def test_session_year(self):
        # Jan 1 and 2 still belong to the session that began the year before (its vote list holds that year's votes)
        self.assertEqual(ub.session_year(date(2027, 1, 2)), 2026)
        self.assertEqual(ub.session_year(date(2027, 1, 10)), 2027)

    def test_sitting_keeps_only_the_current_congress(self):
        bills = [{"congress": 119, "type": "hr", "number": 1}, {"congress": 120, "type": "s", "number": 2}, {"type": "s", "number": 3}]
        self.assertEqual([b["number"] for b in ub.sitting(bills, date(2027, 2, 1))], [2, 3])
        self.assertEqual([b["number"] for b in ub.sitting(bills, date(2026, 2, 1))], [1, 3])


class LivePollerAfterTheCongressEnds(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        page = self.tmp / "bills.js"
        page.write_text(ub.PREFIX + json.dumps({"bills": [{"id": "hr11270", "congress": 119}, {"id": "hr185", "congress": 119}]}) + ";")
        patch = mock.patch.object(ub, "OUT", page)
        patch.start()
        self.addCleanup(patch.stop)

    def serve_fixtures(self, urls):
        def fake_get(url, offline_name=None):
            urls.append(url)
            name = "house_20261217.xml" if "clerk.house.gov" in url else "senate_votes.xml" if "vote_menu" in url else "senate_schedule.json"
            return (LIVE / name).read_bytes()
        return fake_get

    def test_reads_the_sitting_congress_vote_list(self):
        urls = []
        with mock.patch.object(pl, "get", self.serve_fixtures(urls)):
            pl.collect(datetime(2027, 1, 10, 9, 0))
        self.assertTrue(any(u.endswith("vote_menu_120_1.xml") for u in urls), urls)

    def test_ended_congress_bills_get_no_notes(self):
        with mock.patch.object(pl, "get", self.serve_fixtures([])):
            self.assertEqual(pl.collect(datetime(2027, 1, 10, 9, 0))["bills"], {})

    def test_votes_read_on_jan_2_keep_last_years_dates(self):
        with mock.patch.object(pl, "get", self.serve_fixtures([])):
            notes = pl.collect(datetime(2027, 1, 2, 9, 0))["bills"]
        self.assertFalse([n for n in notes.values() if n["at"].startswith("2027")], notes)

    def test_sitting_congress_bills_still_get_notes(self):
        with mock.patch.object(pl, "get", self.serve_fixtures([])):
            self.assertIn("hr11270", pl.collect(datetime(2026, 12, 18, 9, 0))["bills"])


class BuzzPollerAfterTheCongressEnds(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = (pb.OUT, pb.LIBRARY, pb.FEEDS)
        pb.OUT, pb.LIBRARY, pb.FEEDS = (self.tmp / n for n in ("buzz.js", "headlines.json", "feeds.json"))
        (self.tmp / "index.json").write_text(json.dumps({"congress": 119, "fields": ui.FIELDS, "bills": [
            ["hr", 11270, "Farm, Food, and National Security Act of 2026", "2026-12-18", "Presented to President.", "second"]]}))
        pb.FEEDS.write_text(json.dumps({"feeds": [{"name": "Wire", "url": "https://example.invalid/feed"}]}))
        (self.tmp / "wire.xml").write_text(
            "<rss><channel><item><title>Senate passes the Farm, Food, and National Security Act</title><pubDate>Fri, 01 Jan 2027 12:00:00 GMT</pubDate></item></channel></rss>")

    def tearDown(self):
        pb.OUT, pb.LIBRARY, pb.FEEDS = self.saved

    def run_on(self, day):
        with mock.patch.object(pb, "today_eastern", lambda: day):
            self.assertEqual(pb.main(["--offline", str(self.tmp)]), 0)
        return pb.read_buzz()["counts"]

    def test_json_copy_catches_up_on_a_run_that_changes_nothing(self):
        self.run_on(date(2027, 1, 2))
        pb.OUT.with_suffix(".json").unlink()
        self.run_on(date(2027, 1, 2))  # nothing new, so buzz.js is not rewritten
        self.assertEqual(json.loads(pb.OUT.with_suffix(".json").read_text())["counts"], {"hr11270": 1})

    def test_ended_congress_bill_gets_no_new_headlines(self):
        self.assertEqual(self.run_on(date(2027, 1, 10)), {})

    def test_a_bill_on_no_page_still_counts(self):
        self.assertEqual(self.run_on(date(2027, 1, 2)), {"hr11270": 1})


if __name__ == "__main__":
    unittest.main()
