"""Checks how a bill's companion is found (saved Congress.gov responses, no network needed).

Run: python3 -m unittest discover -s tests
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import update_bills as ub  # noqa: E402

FIXTURES = HERE / "fixtures"
TODAY = "2026-12-19"
S4631 = {"congress": 119, "type": "s", "number": 4631}


def fresh():
    return {"pairs": {}, "done": []}


def recording_fetch_text():
    """Patch fetch_text so it still reads the saved files but remembers which URLs were asked for."""
    real = ub.fetch_text
    urls = []

    def fake(url):
        urls.append(url)
        return real(url)
    return urls, mock.patch.object(ub, "fetch_text", fake)


class FindTwinTests(unittest.TestCase):
    def setUp(self):
        old = ub.OFFLINE_DIR
        self.addCleanup(setattr, ub, "OFFLINE_DIR", old)
        ub.OFFLINE_DIR = str(FIXTURES)

    def use_fixture_copy(self, **text_files):
        """Point the offline fixtures at a temp copy where the named files are replaced with the given JSON."""
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copytree(FIXTURES, tmp / "f")
        for name, data in text_files.items():
            (tmp / "f" / name).write_text(json.dumps(data))
        ub.OFFLINE_DIR = str(tmp / "f")

    def test_identical_label_needs_no_text(self):
        with mock.patch.object(ub, "fetch_text", side_effect=AssertionError("no text needed")):
            twin = ub.find_twin({"congress": 119, "type": "s", "number": 4103}, fresh(), TODAY, [5])
        self.assertEqual(twin, {"type": "hr", "number": 2709, "how": "congress.gov"})

    def test_related_pair_with_matching_text_is_a_twin(self):
        cache = fresh()
        urls, patched = recording_fetch_text()
        with patched:
            twin = ub.find_twin(S4631, cache, TODAY, [5])
        self.assertEqual(twin, {"type": "hr", "number": 5578, "how": "text"})
        self.assertGreaterEqual(cache["pairs"]["hr5578|s4631"]["sim"], 0.95)
        self.assertNotIn("day", cache["pairs"]["hr5578|s4631"])  # a match is final

    def test_same_chamber_same_title_is_not_a_twin(self):
        urls, patched = recording_fetch_text()
        with patched:
            ub.find_twin(S4631, fresh(), TODAY, [5])
        self.assertTrue(urls)
        self.assertFalse([u for u in urls if "s874" in u])  # S. 874 shares the title but is also a Senate bill

    def test_other_congress_and_other_title_are_skipped(self):
        urls, patched = recording_fetch_text()
        with patched:
            twin = ub.find_twin({"congress": 119, "type": "s", "number": 9}, fresh(), TODAY, [5])
        self.assertIsNone(twin)
        self.assertEqual(urls, [])  # H.R. 80 is from another Congress, H.R. 91 has another title, H.R. 90 has no text

    def test_watchlist_override_wins(self):
        with mock.patch.object(ub, "fetch", side_effect=AssertionError("no requests")):
            twin = ub.find_twin({**S4631, "companion": "hr5578"}, fresh(), TODAY, [5])
        self.assertEqual(twin, {"type": "hr", "number": 5578, "how": "watchlist"})

    def test_cached_scores_make_no_text_requests(self):
        urls, patched = recording_fetch_text()
        with patched:
            hit = {"pairs": {"hr5578|s4631": {"sim": 0.998}}, "done": []}
            self.assertEqual(ub.find_twin(S4631, hit, TODAY, [5])["how"], "text")
            miss_today = {"pairs": {"hr5578|s4631": {"sim": 0.5, "day": TODAY}}, "done": []}
            self.assertIsNone(ub.find_twin(S4631, miss_today, TODAY, [5]))
            self.assertEqual(urls, [])
            miss_yesterday = {"pairs": {"hr5578|s4631": {"sim": 0.5, "day": "2026-12-18"}}, "done": []}
            self.assertEqual(ub.find_twin(S4631, miss_yesterday, TODAY, [5])["how"], "text")
        self.assertTrue(urls)  # yesterday's low score was re-checked

    def test_below_threshold_is_cached_with_the_day_and_rejected(self):
        self.use_fixture_copy(**{"hr_5578_text.json": json.loads((FIXTURES / "hr_5578_text.json").read_text()) | {
            "textVersions": json.loads((FIXTURES / "hr_5578_text.json").read_text())["textVersions"][:1]}})  # only the amended version
        cache = fresh()
        self.assertIsNone(ub.find_twin(S4631, cache, TODAY, [5]))
        entry = cache["pairs"]["hr5578|s4631"]
        self.assertLess(entry["sim"], 0.95)
        self.assertEqual(entry["day"], TODAY)

    def test_budget_limits_new_comparisons(self):
        urls, patched = recording_fetch_text()
        asked = []
        real_fetch = ub.fetch
        with patched, mock.patch.object(ub, "fetch", lambda path, **kw: asked.append(path) or real_fetch(path, **kw)):
            cache = fresh()
            with self.assertRaises(ub.Deferred):  # not "no twin": the search was cut short and must be repeated
                ub.find_twin(S4631, cache, TODAY, [0])
            self.assertEqual(urls, [])
            self.assertEqual(cache["pairs"], {})
            self.assertFalse([p for p in asked if p.endswith("/text")])  # no spending a request on a pair it cannot compare
            budget = [1]
            self.assertEqual(ub.find_twin(S4631, cache, TODAY, budget)["how"], "text")
            self.assertEqual(budget, [0])

    def test_own_text_is_downloaded_once_however_many_candidates(self):
        # two same-title House candidates: the first does not match, the second does
        amended_only = json.loads((FIXTURES / "hr_5578_text.json").read_text())
        amended_only["textVersions"] = amended_only["textVersions"][:1]
        related = json.loads((FIXTURES / "s_4631_relatedbills.json").read_text())
        extra = next(r for r in related["relatedBills"] if r["number"] in (5578, "5578"))
        related["relatedBills"].append({**extra, "number": 9999})
        self.use_fixture_copy(**{"hr_5578_text.json": amended_only, "s_4631_relatedbills.json": related,
                                 "hr_9999_text.json": json.loads((FIXTURES / "hr_5578_text.json").read_text())})
        urls, patched = recording_fetch_text()
        with patched:
            twin = ub.find_twin(S4631, fresh(), TODAY, [5])
        self.assertEqual(twin["number"], 9999)
        self.assertEqual([u for u in urls if u.endswith("s4631es.xml")].__len__(), 1)  # not once per candidate

    def test_no_text_versions_means_no_twin(self):
        self.use_fixture_copy(**{"hr_5578_text.json": {"textVersions": [], "pagination": {"count": 0}}})
        self.assertIsNone(ub.find_twin(S4631, fresh(), TODAY, [5]))


if __name__ == "__main__":
    unittest.main()
