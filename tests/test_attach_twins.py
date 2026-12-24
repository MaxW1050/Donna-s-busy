"""Checks how twins are attached to tracked bills, frozen once a bill is law, and pruned (saved responses, no network).

Run: python3 -m unittest discover -s tests
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import update_bills as ub  # noqa: E402

TODAY = "2026-12-19"
S4631 = {"congress": 119, "type": "s", "number": 4631}
HR5578 = {"congress": 119, "type": "hr", "number": 5578}
TEXT_TWIN = {"type": "hr", "number": 5578, "how": "text"}
STALE_TWIN = {"id": "hr5578", "number": "H.R. 5578", "stage": "introduced", "how": "text"}


def fresh():
    return {"pairs": {}, "done": []}


def build(entry):
    return ub.build_bill(entry)


class AttachTests(unittest.TestCase):
    def setUp(self):
        old = ub.OFFLINE_DIR
        self.addCleanup(setattr, ub, "OFFLINE_DIR", old)
        ub.OFFLINE_DIR = str(HERE / "fixtures")

    def attach(self, watch, bills, old_by_id=None, cache=None):
        cache = cache if cache is not None else fresh()
        ub.attach_twins(watch, bills, cache, old_by_id or {}, TODAY)
        return cache

    def test_twin_is_attached_in_slim_form(self):
        bill = build(S4631)
        self.attach([S4631], [bill])
        twin = bill["twin"]
        self.assertEqual((twin["number"], twin["origin"], twin["how"]), ("H.R. 5578", "house", "text"))
        self.assertNotIn("events", twin)
        self.assertNotIn("summary", twin)
        self.assertGreaterEqual(set(twin), {"id", "number", "origin", "title", "stage", "updated", "tips", "congressUrl", "how"})

    def test_a_twin_on_the_page_is_reused_not_rebuilt(self):
        bills = [build(S4631), build(HR5578)]
        with mock.patch.object(ub, "build_bill", side_effect=AssertionError("must not rebuild")):
            self.attach([S4631, HR5578], bills)
        self.assertEqual(bills[0]["twin"]["id"], "hr5578")

    def test_twin_build_skips_the_summary_request(self):
        bill = build(S4631)
        with mock.patch.object(ub, "summary_from_api", side_effect=AssertionError("no summary needed")):
            self.attach([S4631], [bill])
        self.assertIn("twin", bill)

    def test_failed_refresh_keeps_previous_twin(self):
        bill = build(S4631)
        with mock.patch.object(ub, "build_bill", side_effect=OSError("down")):
            self.attach([S4631], [bill], {"s4631": {"twin": STALE_TWIN}})
        self.assertEqual(bill["twin"], STALE_TWIN)

    def test_failed_search_without_a_previous_twin_leaves_none(self):
        bill = build(S4631)
        with mock.patch.object(ub, "find_twin", side_effect=OSError("down")):
            self.attach([S4631], [bill])
        self.assertNotIn("twin", bill)

    def test_known_twin_is_refreshed_not_searched_again(self):
        bill = build(S4631)
        with mock.patch.object(ub, "find_twin", side_effect=AssertionError("no search for a known twin")):
            self.attach([S4631], [bill], {"s4631": {"twin": STALE_TWIN}})
        self.assertEqual(bill["twin"]["stage"], build(HR5578)["stage"])  # the fixture's real stage, not the stale one
        self.assertNotEqual(bill["twin"]["stage"], "introduced")

    def test_settled_bill_is_frozen(self):
        law = {"congress": 119, "type": "hr", "number": 2347}
        bill = build(law)
        self.assertEqual(bill["stage"], "law")
        with mock.patch.object(ub, "find_twin", return_value=TEXT_TWIN):
            cache = self.attach([law], [bill])
        self.assertIn("hr2347", cache["done"])
        kept = bill["twin"]
        again = build(law)
        with mock.patch.object(ub, "find_twin", side_effect=AssertionError("frozen")), \
                mock.patch.object(ub, "build_bill", side_effect=AssertionError("frozen")):
            self.attach([law], [again], {"hr2347": bill}, cache)
        self.assertEqual(again["twin"], kept)

    def test_a_cut_short_search_does_not_freeze_a_settled_bill(self):
        law = {"congress": 119, "type": "hr", "number": 2347}
        bill = build(law)
        with mock.patch.object(ub, "find_twin", side_effect=ub.Deferred()):
            cache = self.attach([law], [bill])
        self.assertNotIn("hr2347", cache["done"])  # the budget ran out: look again next run

    def test_settled_twin_is_not_refreshed(self):
        bill = build(S4631)
        signed = {**STALE_TWIN, "stage": "law"}
        with mock.patch.object(ub, "find_twin", side_effect=AssertionError("known twin")), \
                mock.patch.object(ub, "build_bill", side_effect=AssertionError("settled twin")):
            self.attach([S4631], [bill], {"s4631": {"twin": signed}})
        self.assertEqual(bill["twin"], signed)

    def test_a_settled_twin_claiming_an_unrecorded_signature_is_built_again(self):
        bill = build(S4631)
        claims = {**STALE_TWIN, "stage": "law", "status": "President signed the bill. It became Public Law 119-200."}
        self.attach([S4631], [bill], {"s4631": {"twin": claims}})
        self.assertNotEqual(bill["twin"].get("status"), claims["status"])

    def test_vetoed_bill_and_vetoed_twin_keep_updating(self):
        bill = build(S4631)
        bill["vetoed"] = True  # a veto can still be overridden, so the bill is not settled
        self.assertFalse(ub.is_settled(bill))
        vetoed_twin = {**STALE_TWIN, "vetoed": True, "stage": "second"}
        cache = self.attach([S4631], [bill], {"s4631": {"twin": vetoed_twin}}, {"pairs": {"hr5578|s4631": {"sim": 0.99}}, "done": []})
        self.assertNotIn("s4631", cache["done"])
        self.assertEqual(bill["twin"]["stage"], build(HR5578)["stage"])  # rebuilt, so an override that makes it law would show
        ub.prune_cache(cache, [S4631], [bill])
        self.assertIn("hr5578|s4631", cache["pairs"])

    def test_the_bills_title_is_not_fetched_again_when_it_has_no_custom_title(self):
        bill = build(S4631)
        asked = []
        real_fetch = ub.fetch
        with mock.patch.object(ub, "fetch", lambda path, **kw: asked.append(path) or real_fetch(path, **kw)):
            self.attach([S4631], [bill])
        self.assertIn("twin", bill)
        self.assertNotIn("bill/119/s/4631", asked)  # build_bill already has the API title

    def test_a_custom_title_is_not_used_to_match_candidates(self):
        bill = build({**S4631, "title": "My own name for it"})
        self.attach([{**S4631, "title": "My own name for it"}], [bill])
        self.assertEqual(bill["twin"]["number"], "H.R. 5578")  # still matched on the official title

    def test_bill_without_twin_has_no_twin_key(self):
        bill = build(S4631)
        with mock.patch.object(ub, "find_twin", return_value=None):
            self.attach([S4631], [bill])
        self.assertNotIn("twin", bill)

    def test_one_budget_is_shared_across_the_whole_run(self):
        watch = [{"congress": 119, "type": "s", "number": n} for n in range(1, 8)]
        bills = [{"id": f"s{n}", "stage": "introduced", "title": f"Bill {n}"} for n in range(1, 8)]
        seen = []

        def fake(entry, cache, today, budget, title=None):
            seen.append(budget[0])
            budget[0] -= 1
            return None
        with mock.patch.object(ub, "find_twin", fake):
            self.attach(watch, bills)
        self.assertEqual(ub.MAX_COMPARISONS_PER_RUN, 5)
        self.assertEqual(seen, [5, 4, 3, 2, 1, 0, -1])


class PruneTests(unittest.TestCase):
    def test_prune_cache(self):
        cache = {"pairs": {"hr5578|s4631": {"sim": 1.0}, "hr1|s1": {"sim": 1.0}, "hr2|s2": {"sim": 1.0}}, "done": ["s1", "gone", "s1"]}
        watch = [{"congress": 119, "type": "s", "number": 4631}, {"congress": 119, "type": "s", "number": 1}]
        bills = [{"id": "s4631", "stage": "second"}, {"id": "s1", "stage": "law"}]
        ub.prune_cache(cache, watch, bills)
        self.assertEqual(list(cache["pairs"]), ["hr5578|s4631"])
        self.assertEqual(cache["done"], ["s1"])


class StorageTests(unittest.TestCase):
    def test_load_and_save_twins(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "twins.json"
            with mock.patch.object(ub, "TWINS", path):
                self.assertEqual(ub.load_twins(), {"pairs": {}, "done": []})
                cache = {"pairs": {"a|b": {"sim": 0.99}}, "done": ["s1"]}
                ub.save_twins(cache)
                self.assertEqual(ub.load_twins(), cache)
                os.utime(path, (1, 1))
                ub.save_twins(cache)  # nothing changed, so the file is left alone
                self.assertEqual(path.stat().st_mtime, 1)


if __name__ == "__main__":
    unittest.main()
