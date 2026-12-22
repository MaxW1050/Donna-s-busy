"""Which bills the home screen gets (no network needed)."""
import contextlib
import io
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
