"""The three groups under "Recently moved": who acted on a bill, and when (no network needed)."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import update_bills as ub  # noqa: E402
import update_index as ui  # noqa: E402


def card(bid, events=(), stage="first", **more):
    number = int("".join(c for c in bid.split("-")[-1] if c.isdigit()))
    return {"id": bid, "origin": "senate" if bid.split("-")[-1].startswith("s") else "house", "number": f"X {number}",
            "stage": stage, "events": [{"date": d, "text": t} for d, t in events], **more}


class ActedTests(unittest.TestCase):
    def acted(self, *events, **more):
        return ub.acted(card("hr1", events, **more))

    def test_a_chamber_acted_when_it_passed_agreed_failed_or_overrode(self):
        for text, chamber in (("House passed the bill by voice vote.", "house"),
                              ("Senate agreed to the House amendment, 60-40.", "senate"),
                              ("Senate voted the bill down, 40-60.", "senate"),
                              ("House passed the bill over the veto, 300-100.", "house")):
            self.assertEqual(self.acted(("2026-12-01", text)), {chamber: "2026-12-01"}, text)

    def test_the_president_acted_when_the_bill_arrived_was_signed_or_vetoed_or_became_law(self):
        for text in ("Presented to the President.", "President signed the bill. It became Public Law 119-1.",
                     "President vetoed the bill.", "Pocket vetoed by the President.",
                     "It became Public Law 119-1.", "Became law."):
            self.assertEqual(self.acted(("2026-12-01", text)), {"president": "2026-12-01"}, text)

    def test_a_law_passed_over_a_veto_is_not_the_presidents_doing(self):
        self.assertEqual(self.acted(("2026-12-01", "It became Public Law 119-1 over the veto.")), {})

    def test_committee_work_and_introduction_are_nobodys_floor_action(self):
        self.assertEqual(self.acted(("2026-12-01", "Introduced in the House by Rep. A (R-TX)."),
                                    ("2026-12-02", "Committee voted to report the bill."),
                                    ("2026-12-03", "Reported by the Committee on Rules."),
                                    ("2026-12-04", "Discharged from the Committee on Rules.")), {})

    def test_each_actor_keeps_its_latest_day(self):
        self.assertEqual(self.acted(("2026-12-09", "House passed the bill."), ("2026-12-01", "House voted the bill down."),
                                    ("2026-12-05", "Senate passed the bill.")),
                         {"house": "2026-12-09", "senate": "2026-12-05"})

    def test_floor_votes_the_history_leaves_out_count_too(self):
        self.assertEqual(self.acted(("2026-12-01", "House passed the bill."), voted={"senate": "2026-12-03"}),
                         {"house": "2026-12-01", "senate": "2026-12-03"})
        self.assertEqual(self.acted(("2026-12-08", "Senate passed the bill."), voted={"senate": "2026-12-03"}),
                         {"senate": "2026-12-08"})

    def test_the_days_of_the_floor_votes_are_read_from_the_actions(self):
        actions = [{"actionDate": "2026-12-01", "text": "Passed/agreed to in House: On passage Passed by voice vote."},
                   {"actionDate": "2026-12-14", "text": "Motion to proceed to measure considered in Senate."},
                   {"actionDate": "2026-12-15", "text": "Cloture on the measure not invoked in Senate by Yea-Nay Vote. 49 - 50."},
                   {"actionDate": "2026-12-16", "text": "Received in the Senate."}]
        self.assertEqual(ub.floor_days(actions), {"house": "2026-12-01", "senate": "2026-12-15"})


class MovedGroupsTests(unittest.TestCase):
    def test_each_actor_shows_the_bills_of_its_last_active_day(self):
        cards = [card("hr1", [("2026-12-01", "House passed the bill."), ("2026-12-08", "Senate passed the bill.")], "second"),
                 card("hr2", [("2026-12-09", "House passed the bill.")]),
                 card("s3", [("2026-12-09", "House passed the bill.")], "second"),
                 card("hr4", [("2026-12-10", "Presented to the President.")], "second")]
        moved = ub.moved_groups(cards, {})
        self.assertEqual(moved["house"]["all"], {"date": "2026-12-09", "ids": ["s3", "hr2"]})
        self.assertEqual(moved["senate"]["all"], {"date": "2026-12-08", "ids": ["hr1"]})
        self.assertEqual(moved["president"]["all"], {"date": "2026-12-10", "ids": ["hr4"]})

    def test_a_chamber_filter_finds_the_last_day_for_that_chambers_bills(self):
        moved = ub.moved_groups([card("hr1", [("2026-12-01", "Senate passed the bill.")], "second"),
                                 card("s2", [("2026-12-05", "Senate passed the bill.")])], {})
        self.assertEqual(moved["senate"]["all"], {"date": "2026-12-05", "ids": ["s2"]})
        self.assertEqual(moved["senate"]["house"], {"date": "2026-12-01", "ids": ["hr1"]})
        self.assertEqual(moved["senate"]["senate"], {"date": "2026-12-05", "ids": ["s2"]})

    def test_only_bills_past_their_first_chamber_are_listed(self):
        cards = [card("hr1", [("2026-12-09", "House voted the bill down.")], "committee"),
                 card("hr2", [("2026-12-01", "House passed the bill.")])]
        self.assertEqual(ub.moved_groups(cards, {})["house"]["all"], {"date": "2026-12-01", "ids": ["hr2"]})

    def test_a_group_nobody_has_acted_in_is_left_out(self):
        moved = ub.moved_groups([card("hr1", [("2026-12-01", "House passed the bill.")])], {})
        self.assertEqual(sorted(moved), ["house"])
        self.assertEqual(sorted(moved["house"]), ["all", "house"])

    def test_the_most_talked_about_come_first_then_the_furthest_along_then_the_number(self):
        def at(bid, stage, **more):
            return card(bid, [("2026-12-01", "House passed the bill.")], stage, **more)
        cards = [at("s1", "first"), at("hr10", "first"), at("hr9", "first"), at("hr2", "second"),
                 at("hr3", "second", cleared=True), at("hr4", "second", vetoed=True), at("hr5", "law"), at("hr6", "first")]
        self.assertEqual(ub.moved_groups(cards, {"hr6": 4})["house"]["all"]["ids"],
                         ["hr6", "hr5", "hr4", "hr3", "hr2", "hr9", "hr10", "s1"])

    def test_a_bill_between_the_home_page_and_its_card_stays_listed(self):
        before = ub.moved_groups([card("hr1", [("2026-12-09", "House passed the bill.")]),
                                  card("hr2", [("2026-12-09", "House passed the bill.")])], {})
        moved = ub.moved_groups([card("hr2", [("2026-12-09", "House passed the bill.")])], {}, before)
        self.assertEqual(moved["house"]["all"], {"date": "2026-12-09", "ids": ["hr2", "hr1"]})
        # a later day, or a card that no longer says so, drops it
        newer = ub.moved_groups([card("hr2", [("2026-12-10", "House passed the bill.")])], {}, before)
        self.assertEqual(newer["house"]["all"]["ids"], ["hr2"])
        corrected = ub.moved_groups([card("hr1"), card("hr2", [("2026-12-09", "House passed the bill.")])], {}, before)
        self.assertEqual(corrected["house"]["all"]["ids"], ["hr2"])


class PreloadTests(unittest.TestCase):
    def test_the_first_few_of_each_group_come_with_the_page(self):
        laws = [["hr", n, f"Bill {n}", "2026-12-20", "text", "law"] for n in range(100, 140)]
        old = [["hr", n, f"Bill {n}", "2025-01-01", "text", "law"] for n in range(1, 9)]
        listed = {"congress": 119, "fields": ui.FIELDS, "bills": laws + old}
        ids = [f"hr{n}" for n in range(1, 9)]
        moved = {"house": {"all": {"date": "2025-01-01", "ids": ids}}}
        names = {ub.entry_id(e) for e in ub.home_entries(listed, {}, None, moved)}
        self.assertLessEqual(set(ids[:ub.MOVED_SHOWN]), names)
        self.assertNotIn(ids[ub.MOVED_SHOWN], names)


if __name__ == "__main__":
    unittest.main()
