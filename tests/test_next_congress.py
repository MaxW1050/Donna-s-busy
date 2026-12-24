"""The 119th Congress stays up beside the 120th: ids that do not collide, both lists and both sets of cards, and late
actions on 119th bills until Jan 31 (no network needed)."""
import contextlib
import io
import json
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import poll_live  # noqa: E402
import publish_data as pd  # noqa: E402
import update_bills as ub  # noqa: E402
import update_cards as uc  # noqa: E402
import update_index as ui  # noqa: E402


def row(number, day="2026-12-01", stage="committee", action="text", btype="hr"):
    return [btype, number, f"Bill {number}", day, action, stage]


def listed(congress, *rows):
    return {"congress": congress, "generatedAt": "2027-01-01T00:00:00Z", "fields": ui.FIELDS, "bills": list(rows)}


def api_bill(number, action, day):
    return {"type": "HR", "number": str(number), "title": f"Bill {number}", "latestAction": {"actionDate": day, "text": action}}


class IdTests(unittest.TestCase):
    def test_a_119th_bill_keeps_its_id_and_a_later_one_carries_its_congress(self):
        self.assertEqual(ub.entry_id({"congress": 119, "type": "HR", "number": 1}), "hr1")
        self.assertEqual(ub.entry_id({"congress": 120, "type": "hr", "number": 1}), "120-hr1")

    def test_both_read_back_as_type_and_number(self):
        self.assertEqual(ub.parse_ref("hr1"), ("hr", 1))
        self.assertEqual(ub.parse_ref("120-hjres7"), ("hjres", 7))
        self.assertIsNone(ub.parse_ref("120-"))

    def test_rows_of_a_list_know_their_congress(self):
        rows = ub.list_rows(listed(120, row(1)))
        self.assertEqual(ub.entry_id(rows[0]), "120-hr1")

    def test_floor_notes_go_to_the_sitting_bills_own_id(self):
        self.assertEqual(poll_live.tracked([{"congress": 120, "type": "hr", "number": 1}]), [("120-hr1", "H.R. 1")])


class HomeTests(unittest.TestCase):
    def test_the_front_page_takes_both_lists_newest_movement_first(self):
        new = listed(120, row(1, "2027-02-01", "committee"), row(2, "2027-02-02", "introduced"))
        old = listed(119, row(1, "2026-12-01", "first"), row(3, "2026-12-30", "law"))
        entries = ub.home_entries(new, {}, old)
        self.assertEqual([ub.entry_id(e) for e in entries], ["120-hr1", "hr3", "hr1", "120-hr2"])

    def test_119th_bills_give_way_as_120th_bills_move(self):
        new = listed(120, *[row(n, "2027-03-01") for n in range(1, ub.HOME_COUNT)])
        old = listed(119, row(1, "2026-12-30"), row(2, "2026-12-29"))
        ids = [ub.entry_id(e) for e in ub.home_entries(new, {}, old)]
        self.assertIn("hr1", ids)
        self.assertNotIn("hr2", ids)

    def test_news_counts_for_one_congress_do_not_add_the_others_bill(self):
        new = listed(120, *[row(n, "2027-03-01") for n in range(1, ub.HOME_COUNT + 1)])
        old = listed(119, row(1, "2026-12-30"))
        ids = [ub.entry_id(e) for e in ub.home_entries(new, {"120-hr101": 3, "hr1": 2}, old)]
        self.assertEqual(ids[0], "hr1")
        self.assertEqual(len(ids), ub.HOME_COUNT + 1)


class CompanionTests(unittest.TestCase):
    def test_a_pair_scored_in_one_congress_is_not_used_in_the_other(self):
        related = [{"congress": 120, "type": "s", "number": 2, "title": "Same Act", "kinds": []}]
        cache = {"pairs": {"hr1|s2": {"sim": 1.0}}, "done": []}
        with mock.patch.object(ub, "related_bills", return_value=related), \
                mock.patch.object(ub, "text_urls", return_value=[]):
            self.assertIsNone(ub.find_twin({"congress": 120, "type": "hr", "number": 1}, cache, "2027-02-01", [5], "Same Act"))

    def test_building_the_120th_keeps_what_is_known_about_the_119th(self):
        old = {"id": "hr1", "congress": 119, "stage": "law", "twin": {"id": "s2", "how": "text"}}
        cache = {"pairs": {}, "done": ["hr1"]}
        entries = [{"congress": 119, "type": "hr", "number": 1}, {"congress": 120, "type": "hr", "number": 1}]

        def build(entry, prior=None, with_summary=True):
            return {"id": ub.entry_id(entry), "congress": entry["congress"], "stage": "committee", "title": "T"}

        with mock.patch.object(ub, "build_bill", build), mock.patch.object(ub, "find_twin", return_value=None), \
                contextlib.redirect_stdout(io.StringIO()):
            bills = ub.refresh(entries, [old], None, cache)
        self.assertEqual([b["id"] for b in bills], ["hr1", "120-hr1"])
        self.assertEqual(bills[0]["twin"], old["twin"])
        self.assertNotIn("twin", bills[1])
        self.assertEqual(cache["done"], ["hr1"])


class Branches(unittest.TestCase):
    """The published branches, in memory."""

    def setUp(self):
        self.branches, self.writes = {}, []
        for patch in (mock.patch.object(ui, "read_published", self.read),
                      mock.patch.object(ui, "publish", self.publish)):
            patch.start()
            self.addCleanup(patch.stop)

    def read(self, remote, branch=ui.BRANCH, name=ui.NAME):
        return json.loads(self.branches[branch]) if branch in self.branches else None

    def publish(self, text, remote, branch=ui.BRANCH, name=ui.NAME):
        self.writes.append(branch)
        self.branches[branch] = text

    def put(self, branch, data):
        self.branches[branch] = json.dumps(data)

    def ids(self, branch):
        return [(r[0], r[1], r[5]) for r in self.read("origin", branch)["bills"]]


class ListTests(Branches):
    def run_index(self, day, changes=None):
        """`changes`: {congress: [bills the API would send]}."""
        def fetch(path, **params):
            bills = (changes or {}).get(int(path.split("/")[1]), [])
            return {"bills": bills, "pagination": {"count": len(bills)}, "actions": []}

        now = datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc)
        return ui.update(day, now, "origin", fetch, pause=0)

    def test_building_the_120th_list_leaves_the_119th_published(self):
        self.put(ui.BRANCH, listed(119, row(1)))
        self.run_index(date(2027, 1, 4), {120: [api_bill(1, "Referred.", "2027-01-03")]})
        self.assertEqual(self.read("origin")["congress"], 120)
        self.assertEqual(self.read("origin", "bill-index-119")["congress"], 119)
        self.assertEqual(self.ids("bill-index-119"), [("hr", 1, "committee")])
        self.assertEqual(self.writes[0], "bill-index-119")  # saved before it is replaced

    def test_a_late_signature_reaches_the_119th_list(self):
        self.put(ui.BRANCH, listed(120, row(5)))
        self.put("bill-index-119", listed(119, row(1, stage="second")))
        self.run_index(date(2027, 1, 31), {119: [api_bill(1, "Became Public Law No: 119-300.", "2027-01-12")]})
        self.assertEqual(self.ids("bill-index-119"), [("hr", 1, "law")])

    def test_the_119th_list_is_left_alone_after_january_31(self):
        self.put(ui.BRANCH, listed(120, row(5)))
        self.put("bill-index-119", listed(119, row(1, stage="second")))
        self.run_index(date(2027, 2, 1), {119: [api_bill(1, "Became Public Law No: 119-300.", "2027-01-12")]})
        self.assertNotIn("bill-index-119", self.writes)

    def test_until_the_120th_has_bills_the_119th_is_updated_where_it_is(self):
        self.put(ui.BRANCH, listed(119, row(1, stage="second")))
        self.run_index(date(2027, 1, 3), {119: [api_bill(1, "Became Public Law No: 119-300.", "2027-01-03")]})
        self.assertEqual(self.ids(ui.BRANCH), [("hr", 1, "law")])
        self.assertEqual(self.writes, [ui.BRANCH])

    def test_both_lists_are_read_newest_congress_first(self):
        self.put(ui.BRANCH, listed(120, row(5)))
        self.put("bill-index-119", listed(119, row(1)))
        self.assertEqual([x["congress"] for x in ui.read_lists("origin")], [120, 119])


class CardsTests(Branches):
    def run_cards(self, day, home=mock.DEFAULT):
        def build(entry, prior=None, with_summary=True):
            return {"id": ub.entry_id(entry), "congress": entry["congress"], "stage": "committee", "title": "T",
                    "summary": "Does things."}

        with mock.patch.object(ub, "build_bill", build), mock.patch.object(ub, "find_twin", return_value=None), \
                (mock.patch.object(ub, "read_js", return_value=None) if home is mock.DEFAULT else contextlib.nullcontext()), \
                mock.patch.object(ub, "load_twins", return_value={"pairs": {}, "done": []}), \
                mock.patch.dict("os.environ", {"CONGRESS_API_KEY": "x"}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(uc.main(day), 0)

    def card_ids(self, branch):
        return [b["id"] for b in self.read("origin", branch)["bills"]]

    def test_the_119th_cards_stay_published_and_the_120th_get_their_own(self):
        self.put(ui.BRANCH, listed(120, row(1)))
        self.put("bill-index-119", listed(119, row(1)))
        self.put(uc.BRANCH, {"congress": 119, "bills": [{"id": "hr1", "congress": 119, "stage": "committee"}]})
        self.run_cards(date(2027, 2, 1))  # after the 119th stopped updating
        self.assertEqual(self.card_ids("bill-cards-119"), ["hr1"])
        self.assertEqual(self.card_ids(uc.BRANCH), ["120-hr1"])

    def test_cards_saved_for_the_119th_are_not_overwritten_by_an_older_copy(self):
        self.put(ui.BRANCH, listed(120, row(1, stage="introduced")))  # nothing of the 120th needs a card yet
        self.put(uc.BRANCH, {"congress": 119, "bills": [{"id": "hr1", "congress": 119}]})
        self.put("bill-cards-119", {"congress": 119, "bills": [{"id": "hr2", "congress": 119}]})
        self.run_cards(date(2027, 2, 1))
        self.assertEqual(self.card_ids("bill-cards-119"), ["hr2"])

    def test_late_actions_reach_the_119th_cards_until_january_31(self):
        self.put(ui.BRANCH, listed(120, row(1, stage="introduced")))
        self.put("bill-index-119", listed(119, row(2, stage="law")))
        self.run_cards(date(2027, 1, 20))
        self.assertEqual(self.card_ids("bill-cards-119"), ["hr2"])

    def test_a_119th_bill_on_the_home_page_is_in_the_119th_cards_too(self):
        # It can drop off the home page after the 119th cards have stopped updating.
        self.put(ui.BRANCH, listed(120, row(1, stage="introduced")))
        self.put("bill-index-119", listed(119, row(2, stage="law")))
        with mock.patch.object(ub, "read_js", return_value={"bills": [{"id": "hr2"}]}):
            self.run_cards(date(2027, 1, 20), home=None)
        self.assertEqual(self.card_ids("bill-cards-119"), ["hr2"])


class PublishTests(unittest.TestCase):
    def collect(self, branches):
        def from_branch(branch, name):
            return branches[branch]

        with mock.patch.object(Path, "read_bytes", return_value=b"{}"):
            return pd.collect(HERE, from_branch, lambda branch: branch in branches, date(2027, 2, 1))

    def test_the_119th_files_are_copied_once_their_branches_exist(self):
        base = {"bill-index": b"new", "bill-cards": b"newcards"}
        self.assertNotIn("/data/index-119.json", self.collect(base))
        files = self.collect({**base, "bill-index-119": b"old", "bill-cards-119": b"oldcards"})
        self.assertEqual((files["/data/index-119.json"], files["/data/cards-119.json"]), (b"old", b"oldcards"))


if __name__ == "__main__":
    unittest.main()
