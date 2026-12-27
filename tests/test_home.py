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


class CongressCountsTests(unittest.TestCase):
    def listed(self, *rows, congress=119):
        return {"congress": congress, "fields": ui.FIELDS, "bills": list(rows)}

    def counted(self, number, action, stage, veto=None):
        return ["hr", number, f"Bill {number}", "2026-12-01", action, stage] + ([veto] if veto else [])

    def test_each_way_a_bill_can_count(self):
        listed = self.listed(
            self.counted(1, "Became Public Law No: 119-1.", "law"),
            self.counted(2, "Star Print ordered on report 119-147.", "law"),
            self.counted(3, "Presented to President.", "law"),  # the list of laws is ahead of the latest action
            self.counted(4, "Presented to President.", "second"),
            self.counted(5, "Vetoed by President.", "second", "veto"),
            self.counted(6, "The Chair directed the Clerk to notify the Senate.", "second", "veto"),
            self.counted(7, "Presented to President.", "second", "pocket"),
            self.counted(8, "Referred.", "introduced"))
        self.assertEqual(ub.congress_counts([listed], []), [{"congress": 119, "law": 3, "desk": 1, "vetoed": 3, "second": 0, "first": 0, "committee": 0, "introduced": 1, "rejected": 0, "agreed": 0, "rejectedAfterPassing": 0, "overridden": 0, "concurrent": 0}])

    def test_a_bill_on_the_page_counts_as_the_page_has_it(self):
        listed = self.listed(self.counted(8, "Referred.", "introduced"))
        self.assertEqual(ub.congress_counts([listed], [{"id": "hr8", "stage": "law", "presented": True}])[0]["law"], 1)

    def test_a_bill_voted_down_after_passing_a_chamber_is_noted(self):
        listed = self.listed(self.counted(1, "Held at the desk.", "first"), self.counted(2, "Referred.", "introduced"))
        page = [{"id": "hr1", "stage": "first", "rejected": True}, {"id": "hr2", "stage": "introduced", "rejected": True}]
        count = ub.congress_counts([listed], page)[0]
        self.assertEqual((count["rejected"], count["rejectedAfterPassing"]), (2, 1))

    def test_an_overridden_veto_is_noted_among_the_laws(self):
        listed = self.listed(self.counted(1, "Became Public Law No: 119-1.", "law", "override"),
                             self.counted(2, "Became Public Law No: 119-2.", "law"),
                             self.counted(3, "Became Public Law No: 119-3.", "law", ""))
        count = ub.congress_counts([listed], [{"id": "hr2", "stage": "law", "overridden": True}])[0]
        self.assertEqual((count["law"], count["overridden"], count["vetoed"]), (3, 2, 0))

    def test_a_cleared_concurrent_resolution_is_noted_as_never_going_to_the_president(self):
        listed = self.listed(["hconres", 1, "t", "2026-12-01", "Cleared for White House.", "second"],
                             ["sconres", 2, "t", "2026-12-01", "Referred.", "introduced"],
                             self.counted(3, "Presented to President.", "second"))
        count = ub.congress_counts([listed], [])[0]
        self.assertEqual((count["desk"], count["concurrent"]), (2, 1))

    def test_bills_still_moving_are_counted_by_the_station_reached(self):
        listed = self.listed(
            self.counted(1, "Cleared for White House.", "second"),
            self.counted(2, "Message on Senate action sent to the House.", "second"),
            self.counted(3, "Held at the desk.", "first"), self.counted(4, "Held at the desk.", "first"),
            self.counted(5, "Ordered to be Reported.", "committee"), self.counted(6, "Referred.", "introduced"))
        count = ub.congress_counts([listed], [])[0]
        self.assertEqual([count[k] for k in ("desk", "second", "first", "committee", "introduced")], [1, 1, 2, 1, 1])

    def test_a_signed_bill_awaiting_its_law_number_counts_as_on_the_desk(self):
        listed = self.listed(self.counted(1, "Signed by President.", "second"))
        self.assertEqual(ub.congress_counts([listed], [])[0]["desk"], 1)

    def test_passed_simple_resolutions_are_also_counted_as_agreed(self):
        listed = self.listed(["hres", 1, "t", "2026-12-01", "Agreed to.", "first"],
                             ["sres", 2, "t", "2026-12-01", "Referred.", "introduced"],
                             self.counted(3, "Held at the desk.", "first"))
        count = ub.congress_counts([listed], [])[0]
        self.assertEqual((count["first"], count["agreed"]), (2, 1))

    def test_each_congress_is_counted_alone_in_the_order_given(self):
        new = self.listed(self.counted(1, "Referred.", "introduced"), congress=120)
        old = self.listed(self.counted(1, "Became Public Law No: 119-1.", "law"))
        self.assertEqual([(c["congress"], c["law"]) for c in ub.congress_counts([new, old], [])], [(120, 0), (119, 1)])


class HomeEntriesTests(unittest.TestCase):
    def names(self, entries):
        return [f"{e['type']}{e['number']}" for e in entries]

    def test_only_bills_that_moved_newest_first(self):
        listed = index(row("hr", 1, "2026-12-01"), row("hr", 2, "2026-12-03", "law"),
                       row("s", 3, "2026-12-09", "introduced"), row("s", 4, "2026-12-02", "first"))
        self.assertEqual(self.names(ub.home_entries(listed, {})), ["hr2", "s4", "hr1", "s3"])  # just filed ones fill up

    def test_introduced_bills_only_fill_what_moved_ones_leave(self):
        listed = index(*[row("hr", n, "2026-12-01") for n in range(1, 26)], row("s", 1, "2026-12-09", "introduced"),
                       *[row("s", n, "2026-12-10", "introduced") for n in range(2, 27)])
        self.assertNotIn("s1", self.names(ub.home_entries(listed, {})))  # 25 newer introductions fill that status

    def test_no_more_than_25_of_one_status_without_news(self):
        listed = index(*[row("hr", n, "2026-12-01") for n in range(1, 151)])
        self.assertEqual(len(ub.home_entries(listed, {})), 25)

    def test_each_status_gets_its_newest_25_however_long_ago_they_moved(self):
        newer = [row("hr", n, "2026-12-01") for n in range(1, 41)]
        laws = [row("s", n, f"2025-03-{n:02}", "law") for n in range(1, 29)]
        desk = [["hr", 900, "t", "2025-02-01", "Presented to President.", "second"]]
        vetoed = [["hr", 901, "t", "2025-02-01", "text", "second", "veto"]]
        names = self.names(ub.home_entries(index(*newer, *laws, *desk, *vetoed), {}))
        self.assertEqual([n for n in names if n.startswith("s")], [f"s{n}" for n in range(28, 3, -1)])
        self.assertIn("hr900", names)
        self.assertIn("hr901", names)

    def test_bills_in_the_news_are_added_however_long_ago_they_moved(self):
        listed = index(*[row("hr", n, "2026-12-01") for n in range(1, 26)],
                       *[row("s", n, "2026-02-01") for n in range(1, 4)])
        names = self.names(ub.home_entries(listed, {"s1": 2, "s2": 9, "s3": 0, "hr5": 4, "s77": 3}))
        self.assertEqual(names[:2], ["s2", "s1"])  # most talked about first, so they are built first
        self.assertEqual(len(names), 27)
        self.assertEqual(names.count("hr5"), 1)

    def test_only_the_most_talked_about_are_added(self):
        listed = index(*[row("hr", n, "2026-12-01") for n in range(1, 151)])
        counts = {f"hr{n}": n for n in range(101, 151)}
        self.assertEqual(len(ub.home_entries(listed, counts)), ub.HOME_COUNT + ub.HOME_BUZZ)


class RunTests(unittest.TestCase):
    """Only bills whose line in the list changed are built again, a few at a time."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.out, self.built, self.listed, self.cards = root / "bills.js", [], None, None
        for patch in (mock.patch.object(ub, "ROOT", root), mock.patch.object(ub, "OUT", self.out),
                      mock.patch.object(ub, "TWINS", root / "twins.json"), mock.patch.object(ub, "OFFLINE_DIR", None),
                      mock.patch.object(ub, "build_bill", self.build_bill),
                      mock.patch.object(ub, "find_twin", lambda *a, **k: None),
                      mock.patch.object(ub, "summary_from_api", lambda *a: ""),
                      mock.patch.object(ub, "fetch", side_effect=OSError("no network in tests")),
                      mock.patch.object(ui, "read_published", lambda remote, branch=ui.BRANCH, name=ui.NAME:
                                        self.listed if branch == ui.BRANCH else self.cards if branch == "bill-cards" else None),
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
        self.assertEqual(len(self.run_once()), ub.HOME_COUNT - ub.HOME_BUILDS)
        self.assertEqual(len(self.shown()), ub.HOME_COUNT)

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

    def test_the_data_names_the_congresses_of_the_lists(self):
        self.listed = index(row("hr", 1, "2026-12-02"))
        self.run_once()
        data = ub.read_js(self.out, ub.PREFIX)
        self.assertEqual(data["congresses"], [119])
        self.assertEqual([(c["congress"], c["committee"]) for c in data["counts"]], [(119, 1)])  # for the status buttons

    def test_the_data_holds_the_recently_moved_groups_from_the_published_cards(self):
        self.listed = index(row("hr", 1, "2026-12-02"))
        passed = {"id": "hr7", "origin": "house", "stage": "first", "events": [{"date": "2026-12-09", "text": "House passed the bill."}]}
        self.cards = {"congress": 119, "bills": [passed]}
        self.run_once()
        group = {"date": "2026-12-09", "ids": ["hr7"]}
        self.assertEqual(ub.read_js(self.out, ub.PREFIX)["moved"], {"house": {"all": group, "house": group}})
        self.assertEqual([c["id"] for c in ub.read_js(self.out, ub.PREFIX)["movedCards"]], ["hr7"])  # it is not on the page
        with mock.patch.object(ub, "published_cards", side_effect=ValueError("bad")), contextlib.redirect_stderr(io.StringIO()):
            self.run_once()
        self.assertEqual(ub.read_js(self.out, ub.PREFIX)["moved"]["house"]["all"], group)  # left as it was
        self.assertEqual([c["id"] for c in ub.read_js(self.out, ub.PREFIX)["movedCards"]], ["hr7"])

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
            with mock.patch.object(ub, "OUT", out):
                got = ub.followed()
        self.assertEqual(got, [{"congress": 119, "type": "hr", "number": 1, "title": "Page Act"},
                               {"congress": 119, "type": "s", "number": 2, "title": "Old name"}])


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
