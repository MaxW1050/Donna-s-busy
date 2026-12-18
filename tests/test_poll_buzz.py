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


class RetryTests(unittest.TestCase):
    def setUp(self):
        import urllib.error, urllib.request
        self.ue, self.ur = urllib.error, urllib.request
        self.real_open, self.real_sleep = self.ur.urlopen, pb.time.sleep
        self.sleeps = []
        pb.time.sleep = self.sleeps.append

    def tearDown(self):
        self.ur.urlopen = self.real_open
        pb.time.sleep = self.real_sleep

    def fake(self, outcomes):
        outcomes = list(outcomes)
        ue = self.ue

        class Resp:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def read(s): return b"ok"

        def opener(req, timeout=0):
            o = outcomes.pop(0)
            if o == "ok":
                return Resp()
            code, hdrs = o if isinstance(o, tuple) else (o, {})
            raise ue.HTTPError("u", code, "x", hdrs, None)
        self.ur.urlopen = opener

    def test_retries_a_429_then_succeeds(self):
        self.fake([429, 429, "ok"])
        self.assertEqual(pb.request(object()), b"ok")
        self.assertEqual(self.sleeps, [15, 30])

    def test_honours_retry_after_but_caps_it(self):
        self.fake([(429, {"Retry-After": "7"}), (429, {"Retry-After": "9999"}), "ok"])
        pb.request(object())
        self.assertEqual(self.sleeps, [7, pb.MAX_RETRY_WAIT])

    def test_gives_up_after_the_last_retry(self):
        self.fake([429] * 4)
        with self.assertRaises(pb.Blocked):
            pb.request(object())
        self.assertEqual(self.sleeps, [15, 30, 45])

    def test_other_errors_are_not_retried(self):
        self.fake([403])
        with self.assertRaises(pb.Blocked):
            pb.request(object())
        self.assertEqual(self.sleeps, [])
