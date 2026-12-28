"""The list of every bill: stages, merging and publishing (no network needed)."""
import json
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import update_index as ui  # noqa: E402

NOW = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)


class PublishedRowTests(unittest.TestCase):
    """A row already published is judged again, not only one Congress.gov has updated since."""

    def test_a_row_published_at_the_wrong_step_is_moved_on(self):
        stuck = ["hr", 3633, "Clarity", "2026-09-15", "Cloture on the motion to proceed to the measure not invoked in "
                 "Senate by Yea-Nay Vote. 49 - 50.", "introduced"]
        previous = {"congress": 119, "generatedAt": "2026-12-21T11:00:00Z", "fields": ui.FIELDS, "bills": [stuck]}
        index = build(previous, Api([]))
        self.assertEqual(index["bills"][0][5], "first")


class StageTests(unittest.TestCase):
    def check(self, btype, text, stage):
        self.assertEqual(ui.stage_of(btype, text), stage, f"{btype}: {text}")

    def test_waiting_in_committee(self):
        self.check("hr", "Referred to the House Committee on the Judiciary.", "introduced")
        self.check("s", "Read twice and referred to the Committee on Finance.", "introduced")
        self.check("s", "Read the second time. Placed on Senate Legislative Calendar under General Orders.", "introduced")
        self.check("hr", "Forwarded by Subcommittee to Full Committee by Voice Vote.", "introduced")

    def test_out_of_committee(self):
        self.check("hr", "Placed on the Union Calendar, Calendar No. 12.", "committee")
        self.check("s", "Placed on Senate Legislative Calendar under General Orders. Calendar No. 3.", "committee")
        self.check("hr", "Ordered to be Reported by the Yeas and Nays: 20 - 3.", "committee")

    def test_the_other_chamber_having_it_means_the_first_passed_it(self):
        self.check("hr", "Received in the Senate and Read twice and referred to the Committee on Finance.", "first")
        self.check("s", "Held at the desk.", "first")
        self.check("s", "Received in the House.", "first")
        self.check("hr", "Placed on Senate Legislative Calendar under General Orders. Calendar No. 3.", "first")
        self.check("s", "Placed on the Union Calendar, Calendar No. 12.", "first")

    def test_a_passed_bill_placed_straight_on_the_other_calendar(self):
        self.check("hr", "Read the second time. Placed on Senate Legislative Calendar under General Orders.", "first")
        self.check("hr", "Read twice. Placed on Senate Legislative Calendar under General Orders.", "first")

    def test_passage(self):
        self.check("sres", "Submitted in the Senate, considered, and agreed to without amendment.", "first")
        self.check("s", "Passed Senate without amendment by Unanimous Consent.", "first")
        self.check("hr", "Passed Senate with an amendment by Unanimous Consent.", "second")
        self.check("hr", "Motion to reconsider laid on the table Agreed to without objection.", "first")
        self.check("s", "Motion to reconsider laid on the table Agreed to without objection.", "second")
        self.check("hr", "Message on Senate action sent to the House.", "second")

    def test_end_of_the_road(self):
        self.check("s", "Presented to President.", "second")
        self.check("hr", "Became Public Law No: 119-12.", "law")

    def test_a_vote_in_the_other_chamber_means_the_first_passed_it(self):
        self.check("hr", "Cloture on the motion to proceed to the measure not invoked in Senate by Yea-Nay Vote. 49 - 50.", "first")
        self.check("hr", "Motion by Senator Tillis to reconsider the vote by which cloture on the motion to proceed to the "
                         "measure was not invoked (Record Vote No. 234) entered in Senate.", "first")
        self.check("s", "On motion to suspend the rules and pass the bill Failed by the Yeas and Nays: (2/3 required): "
                        "205 - 216 (Roll no. 366).", "first")

    def test_a_vote_in_its_own_chamber_means_it_is_out_of_committee(self):
        self.check("s", "Motion by Senator Thune to reconsider the vote (Record Vote No. 195) by which cloture was not "
                        "invoked on the motion to proceed to the measure agreed to in Senate by Voice Vote.", "committee")
        self.check("hr", "On motion to suspend the rules and pass the bill Failed by the Yeas and Nays: (2/3 required): "
                         "205 - 216 (Roll no. 366).", "committee")
        self.check("sjres", "Motion to proceed to consideration of measure rejected in Senate by Voice Vote.", "committee")
        self.check("sjres", "Failed of passage in Senate by Yea-Nay Vote. 47 - 53. Record Vote Number: 1.", "committee")

    def test_a_failed_vote_on_the_other_chambers_amendment_means_both_passed_it(self):
        self.check("hr", "On motion that the House suspend the rules and agree to the Senate amendment Failed by the Yeas "
                         "and Nays: (2/3 required): 216 - 208 (Roll no. 373).", "second")
        self.check("s", "Motion to proceed to consideration of the House message to accompany S. 1318 rejected in Senate "
                        "by Yea-Nay Vote. 47 - 50. Record Vote Number: 2.", "second")

    def test_a_failed_or_unknown_action_advances_nothing(self):
        self.check("hr", "Rule H. Res. 1699 failed passage of House.", "introduced")
        self.check("sjres", "Motion to discharge Senate Committee on Finance rejected.", "introduced")
        self.check("hr", "", "introduced")
        self.check("s", "Cloture motion on the motion to proceed to the measure presented in Senate.", "introduced")


def bill(number, action="Referred to the House Committee on Rules.", btype="HR"):
    return {"type": btype, "number": str(number), "title": f"Bill {number}",
            "latestAction": {"actionDate": "2026-12-01", "text": action}}


class Api:
    """Stands in for update_bills.fetch: serves `bills` in pages and records what was asked."""

    def __init__(self, bills, count=None, page=2, laws=(), actions=()):
        self.bills, self.page, self.calls = bills, page, []
        self.laws, self.actions = list(laws), list(actions)
        self.count = len(bills) if count is None else count

    def __call__(self, path, **params):
        self.calls.append((path, params))
        if path.endswith("/actions"):
            return {"actions": [{"text": t} if t else {} for t in self.actions]}  # "" is an entry with no text
        at = params["offset"]
        if path.startswith("law/"):
            return {"bills": self.laws[at:at + self.page], "pagination": {"count": len(self.laws)}}
        return {"bills": self.bills[at:at + self.page], "pagination": {"count": self.count}}


def build(previous, api, congress=119, now=NOW):
    return ui.build(previous, congress, now, api, page=api.page, pause=0)


NOTIFY = "The Chair directed the Clerk to notify the Senate of the action of the House."
REPORT = "Star Print ordered on report 119-147."


class EnactedAndVetoedTests(unittest.TestCase):
    """What a bill's latest action alone does not say."""

    def test_a_law_whose_latest_action_is_later_paperwork_still_counts_as_one(self):
        api = Api([bill(1, REPORT), bill(2), bill(3), bill(4)], laws=[bill(3), bill(4), bill(1, REPORT)])
        self.assertEqual([r[5] for r in build(None, api)["bills"]], ["law", "introduced", "law", "law"])

    def test_a_law_is_marked_on_a_row_that_was_not_updated(self):
        listed = build(None, Api([bill(1, REPORT)]))
        later = build(listed, Api([], laws=[bill(1, REPORT)]), now=NOW + timedelta(hours=1))
        self.assertEqual(later["bills"][0][5], "law")

    def test_the_list_is_still_built_when_the_laws_cannot_be_read(self):
        def fetch(path, **params):
            if path.startswith("law/"):
                raise OSError("down")
            return {"bills": [bill(1)], "pagination": {"count": 1}}
        self.assertEqual(len(ui.build(None, 119, NOW, fetch, pause=0)["bills"]), 1)

    def test_a_recorded_veto_is_marked_and_stays_marked(self):
        listed = build(None, Api([bill(1, "Vetoed by President.")]))
        self.assertEqual(listed["bills"][0][5:], ["second", "veto"])
        later = build(listed, Api([bill(1, REPORT)]), now=NOW + timedelta(hours=1))
        self.assertEqual(later["bills"][0][5:], ["second", "veto"])

    def test_a_veto_mark_becomes_an_override_once_the_bill_is_law(self):
        listed = build(None, Api([bill(1, "Vetoed by President.")]))
        later = build(listed, Api([bill(1, "Became Public Law No: 119-1.")], laws=[bill(1)]), now=NOW + timedelta(hours=1))
        self.assertEqual(later["bills"][0][5:], ["law", "override"])

    def test_each_law_is_checked_once_for_an_overridden_veto(self):
        api = Api([bill(185, "Became Public Law No: 119-164.")], laws=[bill(185)], actions=["Passed House over veto: 415 - 5."])
        listed = build(None, api)
        self.assertEqual(listed["bills"][0][5:], ["law", "override"])
        again = Api([], laws=[bill(185)])
        build(listed, again, now=NOW + timedelta(days=2))
        self.assertEqual([p for p, _ in again.calls if p.endswith("/actions")], [])

    def test_a_law_never_vetoed_is_remembered_as_checked(self):
        listed = build(None, Api([bill(1, "Became Public Law No: 119-1.")], laws=[bill(1)], actions=["Signed by President."]))
        self.assertEqual(listed["bills"][0][5:], ["law", ""])

    def test_a_signed_bill_waiting_for_its_law_number_has_reached_the_president(self):
        self.assertEqual(build(None, Api([bill(1, "Signed by President.")]))["bills"][0][5], "second")

    def test_a_recorded_signature_removes_a_veto_mark(self):
        listed = build(None, Api([bill(1, "Vetoed by President.")]))
        later = build(listed, Api([bill(1, "Signed by President.")]), now=NOW + timedelta(hours=1))
        self.assertEqual(later["bills"][0][5:], ["second"])

    def test_a_veto_behind_a_later_action_is_read_from_the_bills_history(self):
        api = Api([bill(131, NOTIFY), bill(2)], actions=["Vetoed by President."])
        rows = build(None, api)["bills"]
        self.assertEqual([r[5:] for r in rows], [["introduced"], ["second", "veto"]])
        self.assertEqual([p for p, _ in api.calls if p.endswith("/actions")], ["bill/119/hr/131/actions"])

    def test_that_action_without_a_veto_marks_nothing(self):
        api = Api([bill(131, NOTIFY)], actions=["Passed/agreed to in House."])
        self.assertEqual(build(None, api)["bills"][0][5:], ["introduced"])

    def test_an_action_with_no_text_does_not_stop_either_veto_check(self):
        listed = build(None, Api([bill(1, "Became Public Law No: 119-1.")], laws=[bill(1)], actions=[""]))
        self.assertEqual(listed["bills"][0][5:], ["law", ""])
        listed = build(None, Api([bill(131, NOTIFY)], actions=["", "Vetoed by President."]))
        self.assertEqual(listed["bills"][0][5:], ["second", "veto"])

    def test_an_unsigned_bill_is_marked_pocket_vetoed_only_once_congress_has_adjourned(self):
        sent = bill(1, "Presented to President.")
        sent["latestAction"]["actionDate"] = "2026-12-23"
        after = datetime(2027, 1, 20, tzinfo=timezone.utc)
        for end, expected in ((None, ["second"]), (datetime(2027, 1, 3).date(), ["second", "pocket"])):
            with mock.patch.object(ui.ub, "adjourned_for_good", return_value=end):
                self.assertEqual(build(None, Api([sent]), now=after)["bills"][0][5:], expected, end)


class BuildTests(unittest.TestCase):
    def test_first_run_downloads_every_page_in_a_fixed_order(self):
        api = Api([bill(10), bill(2), bill(1, btype="S")])
        index = build(None, api)
        self.assertEqual([(r[0], r[1]) for r in index["bills"]], [("hr", 2), ("hr", 10), ("s", 1)])
        self.assertEqual([p for p, _ in api.calls], ["bill/119", "bill/119", "law/119"])
        self.assertNotIn("fromDateTime", api.calls[0][1])
        self.assertEqual(index["fields"], ["type", "number", "title", "actionDate", "action", "stage", "veto"])

    def test_later_runs_ask_only_for_changes_with_a_day_of_overlap(self):
        first = build(None, Api([bill(1), bill(2)]))
        api = Api([bill(2, "Passed House by voice vote.")])
        index = build(first, api, now=NOW + timedelta(hours=4))
        self.assertEqual(api.calls[0][1]["fromDateTime"], "2026-12-20T12:00:00Z")
        self.assertEqual([r[5] for r in index["bills"]], ["introduced", "first"])
        self.assertNotIn("fullAt", index)

    def test_old_bills_are_never_downloaded_again(self):
        first = build(None, Api([bill(1), bill(2)]))
        api = Api([])
        self.assertIsNone(build(first, api, now=NOW + timedelta(hours=20)))
        self.assertEqual(api.calls[0][1]["fromDateTime"], "2026-12-20T12:00:00Z")

    def test_a_quiet_spell_does_not_widen_the_download(self):
        first = build(None, Api([bill(1)]))
        later = build(first, Api([]), now=NOW + timedelta(days=3))
        self.assertEqual((later["bills"], later["generatedAt"]), (first["bills"], "2026-12-24T12:00:00Z"))

    def test_a_stage_never_moves_backward(self):
        first = build(None, Api([bill(1, "Passed House by voice vote.")]))
        index = build(first, Api([bill(1, "Star Print ordered on the bill.")]), now=NOW + timedelta(hours=4))
        self.assertEqual(index["bills"][0][4:], ["Star Print ordered on the bill.", "first"])

    def test_nothing_new_returns_none(self):
        first = build(None, Api([bill(1)]))
        self.assertIsNone(build(first, Api([bill(1)]), now=NOW + timedelta(hours=4)))
        self.assertIsNone(build(first, Api([]), now=NOW + timedelta(hours=4)))

    def test_a_new_congress_starts_a_fresh_list(self):
        first = build(None, Api([bill(1)]))
        api = Api([bill(7)])
        index = build(first, api, congress=120)
        self.assertEqual([r[1] for r in index["bills"]], [7])
        self.assertEqual(api.calls[0][0], "bill/120")
        self.assertNotIn("fromDateTime", api.calls[0][1])

    def test_an_incomplete_download_raises(self):
        with self.assertRaises(ValueError):
            build(None, Api([bill(1)], count=500))

    def test_repeated_bills_do_not_stand_in_for_missing_ones(self):
        with self.assertRaises(ValueError):
            build(None, Api([bill(1), bill(2), bill(1), bill(2)]))

    def test_no_sort_is_asked_for(self):
        api = Api([bill(1)])  # sorting by date has ties, so pages repeat some bills and skip others
        build(None, api)
        self.assertNotIn("sort", api.calls[0][1])

    def test_one_bill_per_line(self):
        index = build(None, Api([bill(1), bill(2)]))
        text = ui.render(index)
        self.assertEqual(json.loads(text), index)
        self.assertEqual(sum(line.startswith('["hr",') for line in text.splitlines()), 2)


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


class PublishTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.remote, work = f"{tmp.name}/remote", f"{tmp.name}/work"
        git("init", "--bare", "-q", self.remote, cwd=tmp.name)
        git("init", "-q", work, cwd=tmp.name)
        patcher = mock.patch.object(ui, "REPO", work)  # never the project's own repository
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_no_branch_yet(self):
        self.assertIsNone(ui.read_published(self.remote))

    def test_publishing_again_replaces_the_only_commit(self):
        ui.publish('{"bills": [1]}\n', self.remote)
        ui.publish('{"bills": [2]}\n', self.remote)
        self.assertEqual(ui.read_published(self.remote), {"bills": [2]})
        self.assertEqual(git("rev-list", "--count", "bill-index", cwd=self.remote).strip(), "1")
        self.assertEqual(git("ls-tree", "--name-only", "bill-index", cwd=self.remote).split(), ["index.json"])

    def test_publishing_still_works_after_reading(self):
        ui.publish('{"bills": [1]}\n', self.remote)
        ui.read_published(self.remote)
        ui.publish('{"bills": [2]}\n', self.remote)
        self.assertEqual(ui.read_published(self.remote), {"bills": [2]})
        self.assertFalse(Path(ui.REPO, ".git", "shallow").exists())

    def test_an_unreachable_remote_is_an_error_not_an_empty_list(self):
        with self.assertRaises(subprocess.CalledProcessError):
            ui.read_published(self.remote + "/nowhere")


if __name__ == "__main__":
    unittest.main()
