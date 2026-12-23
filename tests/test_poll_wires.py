"""The watcher's GitHub job: AP, Reuters and the Senate, read from saved files."""
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import poll_live  # noqa: E402
import poll_wires  # noqa: E402

VOTES = b"""<vote_summary><votes>
<vote><vote_date>17-Dec</vote_date><issue>S. 4103</issue><question>On Passage of the Bill</question><result>Bill Passed</result><vote_tally><yeas>60</yeas><nays>40</nays></vote_tally></vote>
<vote><vote_date>17-Dec</vote_date><issue>H.R. 11270</issue><question>On the Cloture Motion</question><result>Agreed to</result><vote_tally><yeas>92</yeas><nays>7</nays></vote_tally></vote>
<vote><vote_date>16-Dec</vote_date><issue>S.J.Res. 49</issue><question>On the Joint Resolution</question><result>Joint Resolution Defeated</result><vote_tally><yeas>40</yeas><nays>60</nays></vote_tally></vote>
</votes></vote_summary>"""
IDS = [("s4103", "S. 4103"), ("hr11270", "H.R. 11270"), ("sjres49", "S.J.Res. 49")]


class SenateTest(unittest.TestCase):
    def test_only_passage_votes_are_results(self):
        results = poll_wires.senate_results(VOTES, IDS, 2026)
        self.assertEqual(sorted(results), ["s4103", "sjres49"])
        self.assertEqual(results["s4103"], {"chamber": "Senate", "passed": True, "final": True,
                                            "at": "2026-12-17T12:00:00-05:00", "note": "Senate passed 60-40, Dec 17"})
        self.assertEqual((results["sjres49"]["passed"], results["sjres49"]["note"]), (False, "Senate rejected 40-60, Dec 16"))


class CollectTest(unittest.TestCase):
    FEEDS = [{"name": "Associated Press", "url": "https://news.google.com/a"}, {"name": "Reuters", "url": "https://news.google.com/r"},
             {"name": "The Hill", "url": "https://thehill.com/feed/"}]

    def collect(self, get):
        with mock.patch.object(poll_live, "get", get):
            return poll_wires.collect(datetime(2026, 12, 18, 9, 0), self.FEEDS, IDS)

    def test_reads_the_two_wires_and_the_senate(self):
        asked = []

        def get(url, name=None):
            asked.append(url)
            if "vote_menu" in url:
                return VOTES
            if "floor_schedule" in url:
                return (ROOT / "tests/fixtures/live/senate_schedule.json").read_bytes()
            return b'<rss><item><title>Senate passes farm bill - Reuters</title><source>Reuters</source><pubDate>Fri, 18 Dec 2026 20:00:00 GMT</pubDate></item></rss>'

        sent = self.collect(get)
        self.assertEqual([w["feed"] for w in sent["wires"]], ["Associated Press", "Reuters"])
        self.assertEqual(sent["wires"][0], {"feed": "Associated Press", "title": "Senate passes farm bill", "url": "",
                                            "published": "Fri, 18 Dec 2026 20:00:00 GMT"})
        self.assertNotIn("https://thehill.com/feed/", asked)
        self.assertEqual(sent["senate"]["next"], "2026-12-18T10:00:00-05:00")
        self.assertEqual(sent["senate"]["notes"]["hr11270"]["note"], "Senate cloture agreed 92-7, Dec 17")
        self.assertIn("s4103", sent["senate"]["results"])

    def test_a_refused_source_does_not_stop_the_others(self):
        def get(url, name=None):
            if "senate.gov" in url:
                raise poll_live.Blocked("403")
            if url.endswith("/a"):
                raise poll_live.Blocked("429")
            return b"<rss><item><title>X</title></item></rss>"

        sent = self.collect(get)
        self.assertNotIn("senate", sent)  # the watcher keeps what it had
        self.assertEqual([w["feed"] for w in sent["wires"]], ["Reuters"])


if __name__ == "__main__":
    unittest.main()
