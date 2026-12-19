"""Checks buzz matching against a saved GDELT response (no network needed)."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import poll_buzz as pb  # noqa: E402
import update_bills as ub  # noqa: E402  (its OUT is the data/bills.js that pb.read_stages reads)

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
        self.real = ub.OUT
        ub.OUT = self.tmp / "bills.js"

    def tearDown(self):
        ub.OUT = self.real

    def test_reads_stage_and_updated_by_id(self):
        ub.OUT.write_text('/* AUTO-GENERATED header */\nwindow.TRACKER = {"bills": [{"id": "hr1", "stage": "law", "updated": "2026-12-03", "title": "x"}]};\n')
        self.assertEqual(pb.read_stages(), {"hr1": {"stage": "law", "updated": "2026-12-03"}})

    def test_missing_file_is_empty(self):
        self.assertEqual(pb.read_stages(), {})

    def test_garbage_is_empty(self):
        ub.OUT.write_text("window.TRACKER = {not json};")
        self.assertEqual(pb.read_stages(), {})


def make_bill(n):
    return {"congress": 119, "type": "hr", "number": n, "title": "Bill Number %d Act of 2026" % n}


class CollectTests(unittest.TestCase):
    """collect() with fetch replaced: bill n gets n fresh headlines unless it is listed in `blocked`."""

    def setUp(self):
        self.real_fetch, self.real_sleep = pb.fetch, pb.time.sleep
        self.sleeps, self.fetched, self.blocked = [], [], set()
        pb.time.sleep = self.sleeps.append

        def fake(b, offline):
            self.fetched.append(b["number"])
            if b["number"] in self.blocked:
                raise pb.Blocked("GDELT returned HTTP 429")
            return [{"title": "Bill Number %d Act: story %d" % (b["number"], i)} for i in range(b["number"])]
        pb.fetch = fake

    def tearDown(self):
        pb.fetch, pb.time.sleep = self.real_fetch, self.real_sleep

    def test_fresh_counts_for_active_zero_for_skipped(self):
        bills = [make_bill(n) for n in (1, 2, 3)]
        counts, stale = pb.collect(bills, [bills[0], bills[2]], {"hr2": 99}, None)
        self.assertEqual(counts, {"hr1": 1, "hr2": 0, "hr3": 3})
        self.assertEqual(stale, [])

    def test_blocked_midway_keeps_previous_counts(self):
        bills = [make_bill(n) for n in (1, 2, 3)]
        self.blocked = {2}
        counts, stale = pb.collect(bills, bills, {"hr2": 7, "hr3": 5}, None)
        self.assertEqual(counts, {"hr1": 1, "hr2": 7, "hr3": 5})
        self.assertEqual(stale, ["hr2", "hr3"])
        self.assertEqual(self.fetched, [1, 2])  # no third request after GDELT said no

    def test_blocked_first_request_everything_stale(self):
        bills = [make_bill(n) for n in (1, 2)]
        self.blocked = {1}
        counts, stale = pb.collect(bills, bills, {"hr1": 4, "hr2": 6}, None)
        self.assertEqual(counts, {"hr1": 4, "hr2": 6})
        self.assertEqual(stale, ["hr1", "hr2"])

    def test_missing_previous_defaults_to_zero(self):
        bills = [make_bill(n) for n in (1, 2)]
        self.blocked = {2}
        counts, stale = pb.collect(bills, bills, {}, None)
        self.assertEqual(counts, {"hr1": 1, "hr2": 0})

    def test_ignores_previous_counts_for_bills_not_in_watchlist(self):
        bills = [make_bill(1)]
        counts, _ = pb.collect(bills, bills, {"hr1": 1, "hr77": 50}, None)
        self.assertEqual(counts, {"hr1": 1})

    def test_pauses_between_live_requests_only(self):
        bills = [make_bill(1), make_bill(2)]
        pb.collect(bills, bills, {}, None)
        self.assertEqual(self.sleeps, [pb.PAUSE])
        self.sleeps.clear()
        pb.collect(bills, bills, {}, "some/dir")
        self.assertEqual(self.sleeps, [])

    def test_stops_when_time_budget_is_spent(self):
        clock = [0]
        real = pb.time.monotonic
        pb.time.monotonic = lambda: clock[0]
        self.addCleanup(setattr, pb.time, "monotonic", real)
        inner = pb.fetch

        def slow(b, offline):  # each request "takes" just over half the budget
            clock[0] += pb.BUDGET_SECONDS // 2 + 1
            return inner(b, offline)
        pb.fetch = slow
        bills = [make_bill(n) for n in (1, 2, 3, 4)]
        counts, stale = pb.collect(bills, bills, {"hr3": 5, "hr4": 6}, None)
        self.assertEqual(counts, {"hr1": 1, "hr2": 2, "hr3": 5, "hr4": 6})
        self.assertEqual(stale, ["hr3", "hr4"])
        self.assertEqual(self.fetched, [1, 2])  # hr3 was never requested

    def test_budget_leaves_room_before_the_job_timeout(self):
        self.assertLessEqual(pb.BUDGET_SECONDS, 15 * 60)  # poll-buzz.yml allows 25 min; one bill's retries can take ~8 more

    def test_pause_is_twenty_seconds(self):
        self.assertEqual(pb.PAUSE, 20)


class MainTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = (pb.WATCHLIST, ub.OUT, pb.OUT, pb.fetch, pb.time.sleep)
        pb.WATCHLIST, ub.OUT, pb.OUT = self.tmp / "watchlist.json", self.tmp / "bills.js", self.tmp / "buzz.js"  # no bills.js: all active
        pb.WATCHLIST.write_text(json.dumps({"bills": [make_bill(n) for n in (1, 2, 3)]}))
        pb.time.sleep = lambda s: None
        self.blocked = set()

        def fake(b, offline):
            if b["number"] in self.blocked:
                raise pb.Blocked("GDELT returned HTTP 429")
            return [{"title": "Bill Number %d Act: story %d" % (b["number"], i)} for i in range(b["number"])]
        pb.fetch = fake

    def tearDown(self):
        pb.WATCHLIST, ub.OUT, pb.OUT, pb.fetch, pb.time.sleep = self.saved

    def written(self):
        return json.loads(pb.OUT.read_text()[len(pb.PREFIX):].rsplit(";", 1)[0])

    def test_partial_run_exits_0_and_writes_merged_counts(self):
        pb.OUT.write_text(pb.PREFIX + json.dumps({"window": "7d", "counts": {"hr1": 0, "hr2": 8, "hr3": 9}}) + ";\n")
        self.blocked = {2}
        self.assertEqual(pb.main([]), 0)
        self.assertEqual(self.written()["counts"], {"hr1": 1, "hr2": 8, "hr3": 9})

    def test_no_fresh_data_exits_1_and_leaves_file_untouched(self):
        self.blocked = {1}
        self.assertEqual(pb.main([]), 1)
        self.assertFalse(pb.OUT.exists())
        old = pb.PREFIX + json.dumps({"window": "7d", "counts": {"hr1": 5}}) + ";\n"
        pb.OUT.write_text(old)
        self.assertEqual(pb.main([]), 1)
        self.assertEqual(pb.OUT.read_text(), old)

    def test_unchanged_counts_do_not_rewrite(self):
        self.assertEqual(pb.main([]), 0)
        first = pb.OUT.read_text()
        self.assertEqual(pb.main([]), 0)
        self.assertEqual(pb.OUT.read_text(), first)


FIX = HERE / "fixtures" / "rss"


class ParseFeedTests(unittest.TestCase):
    TODAY = __import__("datetime").date(2026, 12, 19)

    def parse(self, name):
        return pb.parse_feed((FIX / name).read_bytes(), self.TODAY)

    def test_rss_items_titles_and_dates(self):
        items = self.parse("sample_rss.xml")
        self.assertEqual(items[0], {"title": "Senate passes Save Our Sequoias Act", "source": None, "date": "2026-12-18"})
        self.assertEqual(items[1]["title"], "House votes on H.R. 4103 again")  # whitespace collapsed
        self.assertEqual(items[1]["date"], "2026-12-17")

    def test_old_items_are_skipped(self):
        titles = [i["title"] for i in self.parse("sample_rss.xml")]
        self.assertNotIn("Old story about nothing", titles)
        self.assertEqual(len(titles), 3)  # old and blank-title items are gone

    def test_missing_or_garbage_date_is_today(self):
        items = self.parse("sample_rss.xml")
        self.assertEqual([i for i in items if i["title"] == "Undated story"][0]["date"], "2026-12-19")
        garbage = b"<rss><channel><item><title>X story</title><pubDate>not a date</pubDate></item></channel></rss>"
        self.assertEqual(pb.parse_feed(garbage, self.TODAY)[0]["date"], "2026-12-19")

    def test_atom_entries(self):
        items = self.parse("sample_atom.xml")
        self.assertEqual([(i["title"], i["date"]) for i in items],
                         [("Committee advances Save Our Sequoias Act", "2026-12-18"), ("Atom entry with a published date", "2026-12-15")])

    def test_google_news_source_is_stripped_from_title(self):
        items = self.parse("sample_google_news.xml")
        self.assertEqual(items[0], {"title": "Senate passes farm bill", "source": "Reuters", "date": "2026-12-18"})
        self.assertEqual(items[1]["source"], None)

    def test_bad_xml_raises_value_error(self):
        with self.assertRaises(ValueError):
            pb.parse_feed(b"<rss><channel>", self.TODAY)

    def test_norm_ignores_case_and_punctuation(self):
        self.assertEqual(pb.norm("Senate Passes Farm Bill!"), "senatepassesfarmbill")
