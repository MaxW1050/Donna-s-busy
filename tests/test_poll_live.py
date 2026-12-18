"""Checks the live feed parsing against saved House and Senate responses (no network needed).

Run: python3 -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import poll_live as pl  # noqa: E402

FIX = HERE / "fixtures" / "live"
IDS = [("hr11270", "H.R. 11270"), ("hr185", "H.R. 185"), ("hr2625", "H.R. 2625")]


class LiveTests(unittest.TestCase):
    def test_senate_vote_found(self):
        got = pl.parse_senate_votes((FIX / "senate_votes.xml").read_bytes(), IDS, 2026)
        self.assertIn("98-1", got["hr185"]["note"])
        self.assertEqual(got["hr185"]["chamber"], "Senate")
        self.assertEqual(got["hr11270"]["at"], "2026-12-17T00:00")

    def test_house_action_found(self):
        got = pl.parse_house((FIX / "house_20261216.xml").read_bytes(), IDS)
        self.assertTrue(all(v["chamber"] == "House" and v["at"] for v in got.values()))

    def test_label_does_not_match_longer_number(self):
        self.assertIsNone(pl.label_re("H.R. 185").search("H.R. 1850 passed"))
        self.assertTrue(pl.label_re("H.R. 185").search("H.R. 185 passed"))

    def test_senate_convene(self):
        self.assertEqual(pl.parse_senate_schedule((FIX / "senate_schedule.json").read_bytes()), "2026-12-18T10:00")
        self.assertEqual(pl.parse_senate_schedule(b"junk"), "")


    def test_house_next_session(self):
        got = pl.parse_house_next((FIX / "house_20261217.xml").read_bytes())
        self.assertEqual(got, "2026-12-21T09:00")
        self.assertEqual(pl.eastern(got), "2026-12-21T09:00:00-05:00")
        self.assertEqual(pl.eastern("2026-07-06T09:00"), "2026-07-06T09:00:00-04:00")
        self.assertEqual(pl.parse_house_next(b"<x/>"), "")


if __name__ == "__main__":
    unittest.main()
