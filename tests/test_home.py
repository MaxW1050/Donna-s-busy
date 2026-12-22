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
        self.assertEqual(self.names(ub.home_entries([], listed)), ["hr2", "s4", "hr1"])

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
