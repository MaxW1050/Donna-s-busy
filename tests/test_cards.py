"""Full cards for bills that moved lately but are not on the home page (no network needed)."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import update_bills as ub  # noqa: E402
import update_cards as uc  # noqa: E402
import update_index as ui  # noqa: E402

TODAY = date.today()


def ago(days):
    return (TODAY - timedelta(days=days)).isoformat()


def row(btype, number, days, stage="committee"):
    return [btype, number, f"Bill {number}", ago(days), "text", stage]


def index(*rows):
    return {"congress": 119, "fields": ui.FIELDS, "bills": list(rows)}


class CardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.watchlist, self.home = root / "watchlist.json", root / "bills.js"
        self.watchlist.write_text(json.dumps({"bills": []}))
        self.listed, self.cards, self.built, self.published = index(), None, [], 0
        for patch in (mock.patch.object(ub, "WATCHLIST", self.watchlist), mock.patch.object(ub, "OUT", self.home),
                      mock.patch.object(ub, "build_bill", self.build_bill),
                      mock.patch.object(ub, "find_twin", lambda *a, **k: None),
                      mock.patch.object(ub, "summary_from_api", lambda *a: ""),
                      mock.patch.object(ub, "fetch", side_effect=OSError("no network in tests")),
                      mock.patch.object(ui, "read_published", self.read),
                      mock.patch.object(ui, "publish", self.publish),
                      mock.patch.dict("os.environ", {"CONGRESS_API_KEY": "x"})):
            patch.start()
            self.addCleanup(patch.stop)

    def read(self, remote, branch=ui.BRANCH, name=ui.NAME):
        return self.listed if branch == ui.BRANCH else self.cards

    def publish(self, text, remote, branch, name):
        self.assertEqual((branch, name), ("bill-cards", "cards.json"))
        self.cards, self.published = json.loads(text), self.published + 1

    def build_bill(self, entry, old=None, with_summary=True):
        name = f"{entry['type']}{entry['number']}"
        self.built.append(name)
        return {"id": name, "congress": entry["congress"], "title": entry.get("title", name), "stage": "committee",
                "summary": "Does things."}

    def run_once(self):
        self.built = []
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(uc.main(), 0)
        return sorted(self.built)

    def shown(self):
        return [b["id"] for b in self.cards["bills"]]

    def test_only_bills_that_moved_lately_and_are_not_on_the_home_page(self):
        self.listed = index(row("hr", 1, 2), row("hr", 2, 40), row("hr", 3, 2, "introduced"),
                            row("s", 4, 30, "law"), row("s", 5, 1))
        self.home.write_text(ub.PREFIX + json.dumps({"bills": [{"id": "s5"}]}) + ";")
        self.assertEqual(self.run_once(), ["hr1", "s4"])
        self.assertEqual(self.shown(), ["hr1", "s4"])  # newest first

    def test_only_changed_bills_are_built_again_and_nothing_else_is_published(self):
        self.listed = index(row("hr", 1, 2), row("hr", 2, 3))
        self.run_once()
        self.assertEqual(self.run_once(), [])
        self.assertEqual(self.published, 1)
        self.listed["bills"][1][4] = "something new"
        self.assertEqual(self.run_once(), ["hr2"])
        self.assertEqual(self.published, 2)

    def test_a_first_fill_takes_several_runs(self):
        self.listed = index(*[row("hr", n, 2) for n in range(1, uc.CARD_BUILDS + 6)])
        self.assertEqual(len(self.run_once()), uc.CARD_BUILDS)
        self.assertEqual(len(self.run_once()), 5)
        self.assertEqual(len(self.shown()), uc.CARD_BUILDS + 5)

    def test_a_bill_that_goes_quiet_is_dropped(self):
        self.listed = index(row("hr", 1, 2), row("hr", 2, 3))
        self.run_once()
        self.listed["bills"][1][3] = ago(31)
        self.run_once()
        self.assertEqual(self.shown(), ["hr1"])

    def test_hand_corrections_apply(self):
        self.listed = index(row("hr", 1, 2))
        self.watchlist.write_text(json.dumps({"bills": [{"congress": 119, "type": "hr", "number": 1, "title": "Mine"}]}))
        self.run_once()
        self.assertEqual(self.cards["bills"][0]["title"], "Mine")

    def test_with_no_list_yet_nothing_happens(self):
        self.listed = None
        self.assertEqual(self.run_once(), [])
        self.assertEqual(self.published, 0)


if __name__ == "__main__":
    unittest.main()
