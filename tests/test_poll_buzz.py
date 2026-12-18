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


class ActiveBillsTests(unittest.TestCase):
    TODAY = __import__("datetime").date(2026, 12, 18)

    def bill(self, n):
        return {"type": "hr", "number": n}

    def stages(self, **by_id):
        return {k: {"stage": s, "updated": u} for k, (s, u) in by_id.items()}

    def ids(self, bills):
        return [pb.bill_id(b) for b in bills]

    def test_skips_law_older_than_seven_days(self):
        st = self.stages(hr1=("law", "2026-12-10"))  # 8 days ago
        self.assertEqual(pb.active_bills([self.bill(1)], st, self.TODAY), [])

    def test_keeps_law_at_exactly_seven_days(self):
        st = self.stages(hr1=("law", "2026-12-11"))  # exactly 7 days ago
        self.assertEqual(self.ids(pb.active_bills([self.bill(1)], st, self.TODAY)), ["hr1"])

    def test_keeps_non_law_whatever_the_age(self):
        st = self.stages(hr1=("committee", "2025-01-03"))
        self.assertEqual(self.ids(pb.active_bills([self.bill(1)], st, self.TODAY)), ["hr1"])

    def test_orders_newest_first_unknown_last(self):
        st = self.stages(hr1=("first", "2026-12-01"), hr2=("first", "2026-12-17"), hr4=("first", "2026-12-17"))
        bills = [self.bill(n) for n in (1, 3, 2, 4)]  # hr3 has no stage entry
        self.assertEqual(self.ids(pb.active_bills(bills, st, self.TODAY)), ["hr2", "hr4", "hr1", "hr3"])

    def test_unknown_or_malformed_updated_is_active(self):
        st = self.stages(hr1=("law", "garbage"))
        got = pb.active_bills([self.bill(1), self.bill(2)], st, self.TODAY)  # hr2 is not in stages at all
        self.assertEqual(self.ids(got), ["hr1", "hr2"])

    def test_empty_stages_keeps_everything(self):
        bills = [self.bill(n) for n in (5, 3, 9)]
        self.assertEqual(self.ids(pb.active_bills(bills, {}, self.TODAY)), ["hr5", "hr3", "hr9"])


class ReadStagesTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        self.real = pb.STATE
        pb.STATE = self.tmp / "bills.js"

    def tearDown(self):
        pb.STATE = self.real

    def test_reads_stage_and_updated_by_id(self):
        pb.STATE.write_text('/* AUTO-GENERATED header */\nwindow.TRACKER = {"bills": [{"id": "hr1", "stage": "law", "updated": "2026-12-03", "title": "x"}]};\n')
        self.assertEqual(pb.read_stages(), {"hr1": {"stage": "law", "updated": "2026-12-03"}})

    def test_missing_file_is_empty(self):
        self.assertEqual(pb.read_stages(), {})

    def test_garbage_is_empty(self):
        pb.STATE.write_text("window.TRACKER = {not json};")
        self.assertEqual(pb.read_stages(), {})
