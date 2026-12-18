"""Checks buzz matching against a saved GDELT response (no network needed)."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import poll_buzz as pb  # noqa: E402

BILL = {"congress": 119, "type": "s", "number": 4103, "title": "Save Our Sequoias Act"}
ARTICLES = json.loads((HERE / "fixtures" / "buzz" / "gdelt_sequoias.json").read_text())["articles"]


class BuzzTests(unittest.TestCase):
    def test_counts_title_and_number_dedupes_and_drops_noise(self):
        bill = dict(BILL, type="hr")
        # 2 syndicated copies count once, "H.R. 4103" counts, the unrelated hikers headline and H.R. 41030 do not
        self.assertEqual(pb.count(ARTICLES, bill), 2)

    def test_low_numbers_need_a_name(self):
        b = {"type": "hr", "number": 1, "title": "One Big Beautiful Bill Act"}
        self.assertFalse(pb.matches("H.R. 1 vote today", b))
        self.assertTrue(pb.matches("One Big Beautiful Bill Act passes", b))

    def test_alias_matches(self):
        b = {"type": "hr", "number": 4405, "title": "Epstein Files Transparency Act", "aliases": ["Epstein bill"]}
        self.assertTrue(pb.matches("House votes on the Epstein bill", b))

    def test_short_title(self):
        self.assertEqual(pb.short_title("Farm, Food, and National Security Act of 2026"), "Farm, Food, and National Security Act")


if __name__ == "__main__":
    unittest.main()
