"""data/app/bills.json, the iPhone app's bill file: nothing that comes from the news reaches it (no network needed)."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import update_bills as ub  # noqa: E402
import update_index as ui  # noqa: E402

DAY = "2026-12-09"


def row(btype, number, day, stage="committee"):
    return [btype, number, f"Bill {number}", day, "text", stage]


def index(*rows):
    return {"congress": 119, "fields": ui.FIELDS, "bills": list(rows)}


def passed(name, congress=119):
    return {"id": name, "congress": congress, "origin": "house", "stage": "first",
            "events": [{"date": DAY, "text": "House passed the bill."}]}


# 30 newer bills in committee, so "s1" (older) is picked only when the news names it
CROWD = [row("hr", n, "2026-12-01") for n in range(1, 31)] + [row("s", 1, "2026-02-01")]


class AppFileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out, self.app_file = self.root / "bills.js", self.root / "app" / "bills.json"
        self.listed, self.cards, self.counts, self.extra = index(), None, {}, {}
        for patch in (mock.patch.object(ub, "ROOT", self.root), mock.patch.object(ub, "OUT", self.out),
                      mock.patch.object(ub, "TWINS", self.root / "twins.json"),
                      mock.patch.object(ub, "OFFLINE_DIR", None),
                      mock.patch.object(ub, "HOME_BUILDS", 100),
                      mock.patch.object(ub, "build_bill", self.build_bill),
                      mock.patch.object(ub, "find_twin", lambda *a, **k: None),
                      mock.patch.object(ub, "summary_from_api", lambda *a: ""),
                      mock.patch.object(ub, "buzz_counts", lambda: self.counts),
                      mock.patch.object(ub, "fetch", side_effect=OSError("no network in tests")),
                      mock.patch.object(ui, "read_published", lambda remote, branch=ui.BRANCH, name=ui.NAME:
                                        self.listed if branch == ui.BRANCH else self.cards if branch == "bill-cards" else None),
                      mock.patch.dict("os.environ", {"CONGRESS_API_KEY": "x"})):
            patch.start()
            self.addCleanup(patch.stop)

    def build_bill(self, entry, old=None, with_summary=True):
        name = f"{entry['type']}{entry['number']}"
        stage = next(r["stage"] for r in ub.list_rows(self.listed) if ub.entry_id(r) == name)
        card = passed(name) if stage == "first" else {"id": name, "congress": 119, "stage": stage, "events": []}
        return {**card, "title": name, "summary": "Words.", "origin": "senate" if name.startswith("s") else "house",
                **self.extra.get(name, {})}

    def run_once(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ub.run([]), 0)

    def web(self):
        return ub.read_js(self.out, ub.PREFIX)

    def app(self):
        return json.loads(self.app_file.read_text())

    def app_without_date(self):
        return {k: v for k, v in self.app().items() if k != "generatedAt"}

    def forget(self):
        for path in (self.out, self.app_file, self.root / "twins.json"):
            path.unlink(missing_ok=True)

    def ids(self, bills):
        return [b["id"] for b in bills]

    def test_a_bill_picked_only_for_its_news_is_nowhere_in_the_app_file(self):
        self.listed, self.counts = index(*CROWD), {"s1": 5}
        self.run_once()
        self.assertIn("s1", self.ids(self.web()["bills"]))
        self.assertNotIn("s1", self.app_file.read_text())
        self.assertEqual(self.ids(self.app()["bills"]), self.ids(self.web()["bills"])[1:])  # the rest, in the same order

    def test_the_app_file_has_the_same_shape_as_the_websites(self):
        self.listed = index(*CROWD)
        self.run_once()
        self.assertEqual(list(self.app()), list(self.web()))

    def test_news_counts_do_not_change_what_the_app_gets(self):
        self.listed = index(*CROWD, row("hr", 40, DAY, "first"), row("hr", 41, DAY, "first"))
        self.cards = {"congress": 119, "bills": [passed("hr50"), passed("hr51")]}  # in the groups, not on the page
        self.run_once()
        quiet = self.app_without_date()
        self.forget()
        self.counts = {"s1": 5, "hr41": 9, "hr51": 7}
        self.run_once()
        self.assertEqual(self.web()["moved"]["house"]["all"]["ids"], ["hr41", "hr51", "hr40", "hr50"])  # news order
        self.assertEqual(self.app()["moved"]["house"]["all"]["ids"], ["hr40", "hr41", "hr50", "hr51"])
        self.assertEqual(self.ids(self.app()["movedCards"]), ["hr50", "hr51"])
        self.assertEqual(self.app_without_date(), quiet)

    def test_the_website_file_is_as_it_was_before_the_app_had_one(self):
        self.listed = index(row("hr", 1, DAY, "first"), row("hr", 2, DAY, "first"))
        self.counts = {"hr2": 3}
        self.run_once()
        data = self.web()
        self.assertTrue(data.pop("generatedAt"))
        line = [DAY, "text"]
        card = {**passed("hr1"), "title": "hr1", "summary": "Words."}
        bills = [{**card, "id": name, "title": name, "summaryTried": mock.ANY,
                  "listed": [{"congress": 119, "type": "hr", "number": n}, line, None]} for n, name in ((1, "hr1"), (2, "hr2"))]
        group = {"date": DAY, "ids": ["hr2", "hr1"]}
        self.assertEqual(data, {"source": "Congress.gov API", "congresses": [119],
                                "counts": [{"congress": 119, "law": 0, "desk": 0, "vetoed": 0, "second": 0, "first": 2,
                                            "committee": 0, "introduced": 0, "rejected": 0, "agreed": 0,
                                            "rejectedAfterPassing": 0, "overridden": 0, "concurrent": 0}],
                                "moved": {"house": {"all": group, "house": group}}, "movedCards": [], "bills": bills})

    def test_news_alone_does_not_touch_the_app_file(self):
        self.listed = index(row("hr", 1, DAY, "first"), row("hr", 2, DAY, "first"))
        self.run_once()
        before = self.app_file.read_text().replace(self.app()["generatedAt"], "2000-01-01T00:00:00Z")
        self.app_file.write_text(before)
        self.counts = {"hr2": 3}
        self.run_once()
        self.assertEqual(self.web()["moved"]["house"]["all"]["ids"], ["hr2", "hr1"])  # the website did change
        self.assertEqual(self.app_file.read_text(), before)

    def test_a_missing_app_file_is_written_though_the_website_did_not_change(self):
        self.listed = index(row("hr", 1, DAY, "first"))
        self.run_once()
        website = self.out.read_text()
        self.app_file.unlink()
        self.run_once()
        self.assertEqual(self.ids(self.app()["bills"]), ["hr1"])
        self.assertEqual(self.out.read_text(), website)

    def test_an_unreadable_app_file_is_written_afresh(self):
        self.listed = index(row("hr", 1, DAY, "first"))
        self.run_once()
        for broken in ("<<<<<<< HEAD", "[]"):
            self.app_file.write_text(broken)
            self.run_once()
            self.assertEqual(self.ids(self.app()["bills"]), ["hr1"])

    def test_the_app_counts_from_its_own_list_of_bills(self):
        self.listed, self.counts = index(*CROWD), {"s1": 5}
        self.extra = {"s1": {"rejected": True}}  # only the news bill's card says it was voted down
        self.run_once()
        self.assertEqual(self.web()["counts"][0]["rejected"], 1)
        self.assertEqual(self.app()["counts"][0]["rejected"], 0)
        self.assertEqual(self.app()["counts"][0]["committee"], 31)

    def test_when_the_cards_cannot_be_read_the_app_keeps_its_own_groups_not_the_websites(self):
        self.listed = index(row("hr", 1, DAY, "first"), row("hr", 2, DAY, "first"))
        self.cards, self.counts = {"congress": 119, "bills": [passed("hr9")]}, {"hr2": 3}
        self.run_once()
        self.app_file.unlink()
        self.run_once()
        with mock.patch.object(ub, "published_cards", side_effect=ValueError("bad")):
            self.listed["bills"][0][4] = "something new"
            self.run_once()
        self.assertEqual(self.web()["moved"]["house"]["all"]["ids"], ["hr2", "hr1", "hr9"])
        self.assertEqual(self.app()["moved"]["house"]["all"]["ids"], ["hr1", "hr2", "hr9"])
        self.assertEqual(self.ids(self.app()["movedCards"]), ["hr9"])

    def test_a_bill_news_bills_kept_waiting_takes_its_published_card(self):
        self.listed, self.counts = index(row("hr", 40, "2026-12-30", "first"), *CROWD), {"s1": 5}
        self.cards = {"congress": 119, "bills": [{**passed("hr40"), "title": "published"}]}
        with mock.patch.object(ub, "HOME_BUILDS", 1):  # the news bill uses the run's only build
            self.run_once()
        self.assertEqual(self.ids(self.web()["bills"]), ["s1"])
        self.assertEqual(self.ids(self.app()["bills"]), ["hr40"])

    def test_the_jobs_own_notes_stay_out_of_the_app_file(self):
        self.listed = index(row("hr", 1, DAY, "first"))
        self.cards = {"congress": 119, "bills": [{**passed("hr9"), "listed": [], "twinPending": True,
                                                  "summaryTried": DAY, "titleTried": DAY, "summaryLimit": 600}]}
        with mock.patch.object(ub, "find_twin", side_effect=ub.Deferred()):
            self.run_once()
        for card in self.app()["bills"] + self.app()["movedCards"]:
            self.assertFalse({"listed", "twinPending", "summaryTried", "titleTried", "summaryLimit"} & set(card))

    def test_which_set_holds_a_card_does_not_change_the_order(self):
        both = [passed("hr1"), passed("120-hr1", 120)]  # the same type and number in two Congresses
        build = lambda sets: ub.app_data(index(), None, sets, {}, True)["moved"]
        self.assertEqual(build([both]), build([both[::-1]]))


if __name__ == "__main__":
    unittest.main()
