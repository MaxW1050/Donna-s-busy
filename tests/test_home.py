"""Which bills the home screen gets (no network needed)."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import update_bills as ub  # noqa: E402
import update_index as ui  # noqa: E402


def row(btype, number, day, stage="committee"):
    return [btype, number, f"Bill {number}", day, "text", stage]


def index(*rows):
    return {"congress": 119, "fields": ui.FIELDS, "bills": list(rows)}


class HomeEntriesTests(unittest.TestCase):
    def names(self, entries):
        return [f"{e['type']}{e['number']}" for e in entries]

    def test_only_bills_that_moved_newest_first(self):
        listed = index(row("hr", 1, "2026-12-01"), row("hr", 2, "2026-12-03", "law"),
                       row("s", 3, "2026-12-09", "introduced"), row("s", 4, "2026-12-02", "first"))
        self.assertEqual(self.names(ub.home_entries([], listed)), ["hr2", "s4", "hr1", "s3"])  # just filed ones fill up

    def test_introduced_bills_only_fill_what_moved_ones_leave(self):
        listed = index(*[row("hr", n, "2026-12-01") for n in range(1, 101)], row("s", 1, "2026-12-09", "introduced"))
        self.assertNotIn("s1", self.names(ub.home_entries([], listed)))

    def test_no_more_than_a_hundred(self):
        listed = index(*[row("hr", n, "2026-12-01") for n in range(1, 151)])
        self.assertEqual(len(ub.home_entries([], listed)), 100)

    def test_hand_corrections_still_apply_but_picks_add_nothing(self):
        watch = [{"congress": 119, "type": "HR", "number": 1, "title": "My title"},
                 {"congress": 119, "type": "hr", "number": 99},
                 {"congress": 118, "type": "s", "number": 4, "title": "Old Congress"}]
        entries = ub.home_entries(watch, index(row("hr", 1, "2026-12-01"), row("s", 4, "2026-11-01")))
        self.assertEqual(entries, [watch[0], {"congress": 119, "type": "s", "number": 4}])

    def test_before_there_is_a_list_the_picked_bills_stay(self):
        watch = [{"congress": 119, "type": "hr", "number": 99}]
        self.assertEqual(ub.home_entries(watch, None), watch)


class RunTests(unittest.TestCase):
    """Only bills whose line in the list changed are built again, a few at a time."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.watchlist = root / "watchlist.json"
        self.watchlist.write_text(json.dumps({"bills": []}))
        self.out, self.built, self.listed = root / "bills.js", [], None
        for patch in (mock.patch.object(ub, "ROOT", root), mock.patch.object(ub, "OUT", self.out),
                      mock.patch.object(ub, "TWINS", root / "twins.json"), mock.patch.object(ub, "OFFLINE_DIR", None),
                      mock.patch.object(ub, "WATCHLIST", root / "watchlist.json"),
                      mock.patch.object(ub, "build_bill", self.build_bill),
                      mock.patch.object(ub, "find_twin", lambda *a, **k: None),
                      mock.patch.object(ub, "summary_from_api", lambda *a: ""),
                      mock.patch.object(ub, "fetch", side_effect=OSError("no network in tests")),
                      mock.patch.object(ui, "read_published", lambda remote: self.listed),
                      mock.patch.dict("os.environ", {"CONGRESS_API_KEY": "x"})):
            patch.start()
            self.addCleanup(patch.stop)

    def build_bill(self, entry, old=None, with_summary=True):
        name = f"{entry['type']}{entry['number']}"
        self.built.append(name)
        return {"id": name, "title": name, "stage": "committee"}

    def run_once(self):
        self.built = []
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ub.run([]), 0)
        return sorted(self.built)

    def shown(self):
        return [b["id"] for b in ub.read_js(self.out, ub.PREFIX)["bills"]]

    def test_an_unchanged_bill_is_not_built_again(self):
        self.listed = index(row("hr", 1, "2026-12-02"), row("hr", 2, "2026-12-01"))
        self.assertEqual(self.run_once(), ["hr1", "hr2"])
        self.assertEqual(self.run_once(), [])
        self.listed["bills"][1][4] = "something new"
        self.assertEqual(self.run_once(), ["hr2"])
        self.assertEqual(self.shown(), ["hr1", "hr2"])

    def test_a_first_fill_takes_several_runs_newest_first(self):
        self.listed = index(*[row("hr", n, f"2026-11-{n:02}") for n in range(1, 31)])
        self.assertEqual(len(self.run_once()), ub.HOME_BUILDS)
        self.assertEqual(self.shown()[0], "hr30")
        self.assertEqual(len(self.run_once()), 30 - ub.HOME_BUILDS)
        self.assertEqual(len(self.shown()), 30)

    def test_a_companion_that_moves_rebuilds_the_bill(self):
        self.listed = index(row("hr", 1, "2026-12-02"), row("s", 2, "2026-12-01"))
        with mock.patch.object(ub, "find_twin", lambda e, *a, **k: {"type": "s", "number": 2, "how": "text"}
                               if e["number"] == 1 else None):
            self.run_once()
            self.listed["bills"][1][4] = "something new"
            self.assertIn("hr1", self.run_once())

    def test_a_companion_search_cut_short_is_tried_again(self):
        self.listed = index(row("hr", 1, "2026-12-02"))
        with mock.patch.object(ub, "find_twin", side_effect=ub.Deferred()):
            self.run_once()
        looked = []
        with mock.patch.object(ub, "find_twin", lambda e, *a, **k: looked.append(e["number"])):
            self.assertEqual(self.run_once(), [])  # only the search is repeated, not the bill
            self.assertEqual(looked, [1])
            self.run_once()
            self.assertEqual(looked, [1])  # and once it has run, not again

    def test_a_hand_correction_is_built_only_when_it_changes(self):
        self.listed = index(row("hr", 1, "2026-12-02"))
        entry = {"congress": 119, "type": "hr", "number": 1, "title": "Mine"}
        self.watchlist.write_text(json.dumps({"bills": [entry]}))
        self.assertEqual(self.run_once(), ["hr1"])
        self.assertEqual(self.run_once(), [])
        self.watchlist.write_text(json.dumps({"bills": [dict(entry, title="Mine now")]}))
        self.assertEqual(self.run_once(), ["hr1"])


    def test_a_changed_bill_past_the_limit_is_still_built_later(self):
        self.listed = index(row("hr", 1, "2026-10-01"))
        with mock.patch.object(ub, "find_twin", side_effect=ub.Deferred()):
            self.run_once()  # hr1 now waits for its companion search
        newer = [row("s", n, "2026-12-01") for n in range(1, ub.HOME_BUILDS + 1)]
        self.listed = index(row("hr", 1, "2026-10-02"), *newer)
        self.assertNotIn("hr1", self.run_once())
        self.assertIn("hr1", self.run_once())

    def test_a_companion_held_back_by_the_limit_is_still_shown_fresh(self):
        twin = lambda e, *a, **k: {"type": "s", "number": 99, "how": "text"} if e["type"] == "hr" else None
        self.listed = index(row("hr", 1, "2026-12-30"), row("s", 99, "2026-09-01"))
        with mock.patch.object(ub, "find_twin", twin):
            self.run_once()
            newer = [row("s", n, "2026-12-01") for n in range(1, ub.HOME_BUILDS)]
            self.listed = index(row("hr", 1, "2026-12-30"), row("s", 99, "2026-09-02"), *newer)
            self.listed["bills"][0][4] = "something new"
            built = self.run_once()
        self.assertEqual(built.count("s99"), 1)  # not copied from its out-of-date card

    def test_one_broken_bill_does_not_fail_the_run(self):
        self.listed = index(row("hr", 1, "2026-12-02"))
        with mock.patch.object(ub, "build_bill", side_effect=OSError("down")), contextlib.redirect_stderr(io.StringIO()):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ub.run([]), 0)

    def test_an_empty_new_congress_leaves_the_page_as_it_is(self):
        self.listed = index(row("hr", 1, "2026-12-02"))
        self.run_once()
        self.listed = index()
        self.run_once()
        self.assertEqual(self.shown(), ["hr1"])

    def test_a_missing_description_is_asked_for_again_once_a_day(self):
        self.listed = index(row("hr", 1, "2026-12-02"))
        build = lambda e, *a, **k: {"id": "hr1", "title": "hr1", "stage": "committee", "summary": "Sponsored by X."}
        with mock.patch.object(ub, "build_bill", build), \
                mock.patch.object(ub, "summary_from_api", side_effect=["", "This bill does things."]) as asked:
            self.run_once()
            self.run_once()
            self.run_once()
            self.assertEqual(asked.call_count, 1)  # once today, not every run
            data = self.out.read_text().replace('"summaryTried": "', '"summaryTried": "x')
            self.out.write_text(data)
            self.run_once()
        self.assertEqual(ub.read_js(self.out, ub.PREFIX)["bills"][0]["summary"], "This bill does things. Sponsored by X.")

    def test_only_a_few_descriptions_are_asked_for_in_one_run(self):
        self.listed = index(*[row("hr", n, "2026-12-02") for n in range(1, 16)])
        with mock.patch.object(ub, "summary_from_api", return_value="") as asked:
            self.run_once()
            self.assertEqual(asked.call_count, ub.DESCRIBE_PER_RUN)
            self.run_once()
            self.assertEqual(asked.call_count, 15)

    def test_a_correction_with_its_own_id_still_follows_the_list(self):
        self.listed = index(row("hr", 1, "2026-12-02"))
        self.watchlist.write_text(json.dumps({"bills": [{"congress": 119, "type": "hr", "number": 1, "id": "mine"}]}))
        build = lambda e, *a, **k: self.built.append("hr1") or {"id": "mine", "title": "t", "stage": "committee"}
        with mock.patch.object(ub, "build_bill", build):
            self.run_once()
            self.listed["bills"][0][4] = "something new"
            self.assertEqual(self.run_once(), ["hr1"])


class NewCongressTests(unittest.TestCase):
    def test_nothing_is_carried_over_to_a_bill_with_the_same_number(self):
        previous = [{"id": "hr1", "congress": 119, "summary": "Old.", "twin": {"id": "s2"}, "listed": []}]
        cache = {"pairs": {"hr1|s2": {"sim": 1.0}}, "done": ["hr1"]}
        entry, seen = {"congress": 120, "type": "hr", "number": 1}, []

        def build(e, old=None, with_summary=True):
            seen.append(old)
            return {"id": "hr1", "congress": 120, "title": "New", "stage": "committee", "summary": "New."}
        with mock.patch.object(ub, "build_bill", build), mock.patch.object(ub, "find_twin", lambda *a: None), \
                contextlib.redirect_stdout(io.StringIO()):
            bills = ub.refresh([entry], previous, {"hr1": ["2027-01-04", "text"]}, cache)
        self.assertEqual(seen, [None])
        self.assertNotIn("twin", bills[0])
        self.assertEqual(cache, {"pairs": {}, "done": []})


class FollowedTests(unittest.TestCase):
    def test_the_pollers_follow_the_bills_on_the_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "bills.js")
            out.write_text(ub.PREFIX + json.dumps({"bills": [
                {"id": "hr1", "congress": 119, "title": "Page Act"}, {"id": "s2", "congress": 119, "title": "Old name"}]}) + ";")
            watch = [{"congress": 119, "type": "s", "number": 2, "aliases": ["The Two"]},
                     {"congress": 119, "type": "s", "number": 3}]
            with mock.patch.object(ub, "OUT", out):
                got = ub.followed(watch)
        self.assertEqual(got, [{"congress": 119, "type": "hr", "number": 1, "title": "Page Act"},
                               {"congress": 119, "type": "s", "number": 2, "title": "Old name", "aliases": ["The Two"]},
                               {"congress": 119, "type": "s", "number": 3}])


class UnreadableListTests(unittest.TestCase):
    def test_nothing_is_written_when_the_list_cannot_be_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "bills.js")
            err = subprocess.CalledProcessError(128, ["git"], stderr="no network")
            with mock.patch.object(ui, "read_published", side_effect=err), mock.patch.object(ub, "OUT", out), \
                    mock.patch.object(ub, "OFFLINE_DIR", None), \
                    mock.patch.object(ub, "fetch", side_effect=OSError("no network in tests")) as fetch, \
                    mock.patch.object(ub, "TWINS", Path(tmp, "twins.json")), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch.dict("os.environ", {"CONGRESS_API_KEY": "x"}), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ub.run([]), 1)
                fetch.assert_not_called()  # stopped before building any bill
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
