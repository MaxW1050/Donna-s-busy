"""Checks the stage logic against saved Congress.gov responses (no network needed).

Run: python3 -m unittest discover -s tests
"""
import sys
import unittest
from unittest import mock
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import update_bills as ub  # noqa: E402
import update_index  # noqa: E402

ub.OFFLINE_DIR = str(HERE / "fixtures")


def build(btype, number, **extra):
    return ub.build_bill({"congress": 119, "type": btype, "number": number, **extra})


class PassageWordingTests(unittest.TestCase):
    """Congress.gov words a passage three ways."""

    def stage(self, origin, text):
        bill = {"originChamber": origin, "introducedDate": "2026-12-01"}
        return ub.analyze(bill, [{"actionDate": "2026-12-20", "text": text}], origin)[0]

    def test_passed_without_the_agreed_to_wording(self):
        self.assertEqual(self.stage("Senate", "Passed Senate: Introduced in the Senate, read twice, considered, read "
                                    "the third time, and passed without amendment by Unanimous Consent."), "first")
        self.assertEqual(self.stage("Senate", "Passed House: On motion to suspend the rules and pass the bill Agreed "
                                    "to by the Yeas and Nays: 331 - 0 (Roll no. 382)."), "second")

    def test_a_resolution_agreed_to(self):
        self.assertEqual(self.stage("Senate", "Agreed to in Senate: Submitted in the Senate, considered, and agreed to "
                                    "without amendment by Unanimous Consent."), "first")


class WordlessActionTests(unittest.TestCase):
    """Congress.gov can list an action with no text, such as the "Intro-H" entry of H.Res. 212."""

    def test_the_bill_is_still_built(self):
        card = build("hres", 212)
        self.assertEqual(card["stage"], "first")
        self.assertEqual(card["status"], "House passed the bill.")


SENATE_CLOTURE = ("Cloture on the motion to proceed to the measure not invoked in Senate by Yea-Nay Vote. 49 - 50. "
                  "Record Vote Number: 234. (CR S4706)")
SUSPENSION = ("On motion to suspend the rules and pass the bill Failed by the Yeas and Nays: (2/3 required): 205 - 216 "
              "(Roll no. 366).")


def acts(*texts):
    return [{"actionDate": f"2026-09-{n:02}", "text": t} for n, t in enumerate(texts, 1)]


class StalledTests(unittest.TestCase):
    """A bill whose latest floor vote lost, with no later vote passing it."""

    def test_cloture_names_the_60_it_needed(self):
        self.assertEqual(ub.stalled(acts(SENATE_CLOTURE)), "Blocked in Senate, 49-50 (needed 60)")

    def test_suspension_needs_two_thirds(self):
        self.assertEqual(ub.stalled(acts("Failed of passage/not agreed to in House " + SUSPENSION, SUSPENSION)),
                         "Failed in House, 205-216 (needed two-thirds)")

    def test_an_ordinary_passage_vote(self):
        self.assertEqual(ub.stalled(acts("Failed of passage in Senate by Yea-Nay Vote. 47 - 53. Record Vote Number: 1.")),
                         "Failed in Senate, 47-53")
        self.assertEqual(ub.stalled(acts("On passage Failed by the Yeas and Nays: 210 - 215 (Roll no. 1).")),
                         "Failed in House, 210-215")

    def test_the_vote_to_take_it_up(self):
        self.assertEqual(ub.stalled(acts("Motion to proceed to consideration of measure rejected in Senate by Voice Vote.")),
                         "Blocked in Senate by voice vote")

    def test_a_later_vote_that_passes_it_lifts_the_mark(self):
        for later in ("Cloture on the motion to proceed to the measure invoked in Senate by Yea-Nay Vote. 61 - 39.",
                      "Passed Senate without amendment by Voice Vote.",
                      "On passage Passed by the Yeas and Nays: 220 - 210 (Roll no. 2)."):
            self.assertEqual(ub.stalled(acts(SENATE_CLOTURE, later)), "", later)

    def test_winning_the_vote_on_the_other_chambers_changes_lifts_the_mark(self):
        for later in ("Resolving differences -- Senate actions: Senate agreed to the House amendment to S. 5 with an "
                      "amendment (SA 12) by Yea-Nay Vote. 60 - 40.",
                      "On motion that the House agree to the Senate amendment Agreed to by the Yeas and Nays: 220 - 200.",
                      "Passed Senate with an amendment (SA 5) by Voice Vote."):
            self.assertEqual(ub.stalled(acts(SENATE_CLOTURE, later)), "", later)

    def test_reconsidering_does_not_pass_it(self):
        again = ("Motion by Senator Thune to reconsider the vote (Record Vote No. 195) by which cloture was not invoked "
                 "on the motion to proceed to the measure agreed to in Senate by Voice Vote.")
        self.assertEqual(ub.stalled(acts(SENATE_CLOTURE, again)), "Blocked in Senate, 49-50 (needed 60)")

    def test_a_numbered_cloture_vote(self):
        for text in ("Third cloture motion on the motion to proceed to the measure not invoked in Senate by Yea-Nay Vote. 47 - 50.",
                     "Upon reconsideration, the second cloture on the motion to proceed to the measure not invoked in Senate "
                     "by Yea-Nay Vote. 47 - 50."):
            self.assertEqual(ub.stalled(acts(text)), "Blocked in Senate, 47-50 (needed 60)", text)

    def test_taking_up_the_motion_to_reconsider_does_not_pass_it(self):
        again = ("Motion to proceed to consideration of the motion to reconsider the vote by which S. 2882 failed of "
                 "passage (Record Vote No. 527) agreed to in Senate by Voice Vote.")
        self.assertEqual(ub.stalled(acts(SENATE_CLOTURE, again)), "Blocked in Senate, 49-50 (needed 60)")

    def test_votes_that_are_not_on_the_bill(self):
        for text in ("Cloture on amendment SA 12 not invoked in Senate by Yea-Nay Vote. 49 - 50.",
                     "On motion to recommit Failed by the Yeas and Nays: 210 - 215 (Roll no. 3).",
                     "On agreeing to the Smith amendment Failed by recorded vote: 1 - 400 (Roll no. 4).",
                     "Motion to discharge Senate Committee on Finance rejected by Yea-Nay Vote. 47 - 53.",
                     "Rule H. Res. 1699 failed passage of House.",
                     "On passage, the objections of the President to the contrary notwithstanding Failed by the Yeas "
                     "and Nays: (2/3 required): 248 - 177 (Roll no. 9)."):
            self.assertEqual(ub.stalled(acts(text)), "", text)


class FloorVoteStageTests(unittest.TestCase):
    def analyze(self, origin, *texts):
        return ub.analyze({"originChamber": origin, "introducedDate": "2026-05-11"}, acts(*texts), origin)

    def test_a_senate_vote_on_a_house_bill_means_it_passed_the_house(self):
        self.assertEqual(self.analyze("House", SENATE_CLOTURE)[0], "first")

    def test_a_vote_in_its_own_chamber_puts_it_past_committee(self):
        stage, _events, tips, *_rest = self.analyze("Senate", SENATE_CLOTURE)
        self.assertEqual(stage, "committee")
        self.assertEqual(tips["committee"], "Skipped. No committee vote.")

    def test_a_senate_committee_reporting_its_own_bill_is_a_committee_step(self):
        stage, _events, tips, *_rest = self.analyze(
            "Senate", "Committee on Armed Services. Original measure reported to Senate by Senator Wicker. With written "
            "report No. 119-127.", SENATE_CLOTURE)
        self.assertEqual(stage, "committee")
        self.assertEqual(tips["committee"], "Reported by the Committee on Armed Services, Sep 1, 2026.")


class StalledCardTests(unittest.TestCase):
    """A card built before the mark existed is built again once."""

    def card(self, **extra):
        return {"stage": "committee", "listed": [{}, ["2026-09-15", SENATE_CLOTURE], None], **extra}

    def test_a_card_without_its_mark_is_built_again(self):
        self.assertTrue(ub.miswritten(self.card()))
        self.assertFalse(ub.miswritten(self.card(stalled="Blocked in Senate, 49-50 (needed 60)")))
        self.assertFalse(ub.miswritten(self.card(rejected=True)))

    def test_a_lost_vote_followed_by_paperwork_is_found_in_the_history(self):
        tabled = self.card(listed=[{}, ["2026-09-15", "Motion to reconsider laid on the table Agreed to without objection."], None],
                           events=[{"text": "House voted the bill down, 210-215."}])
        self.assertTrue(ub.miswritten(tabled))
        self.assertFalse(ub.miswritten({**tabled, "stalled": ""}), "and only once")


class ReferralTests(unittest.TestCase):
    """A bill still at "Introduced" says which committee it was sent to, and when."""

    def tips_for(self, origin, actions):
        bill = {"originChamber": origin, "introducedDate": "2026-05-11"}
        stage, _events, tips, *_rest = ub.analyze(bill, actions, origin)
        return stage, tips

    def test_senate_bill_names_its_committee_and_date(self):
        stage, tips = self.tips_for("Senate", [
            {"actionDate": "2026-05-11", "text": "Read twice and referred to the Committee on Finance."}])
        self.assertEqual(stage, "introduced")
        self.assertEqual(tips["committee"], "Referred to the Committee on Finance, May 11, 2026.")

    def test_house_bill_keeps_the_chamber_in_the_name(self):
        _stage, tips = self.tips_for("House", [
            {"actionDate": "2026-05-12", "text": "Referred to the House Committee on Agriculture."}])
        self.assertEqual(tips["committee"], "Referred to the House Committee on Agriculture, May 12, 2026.")

    def test_a_bill_sent_to_several_committees_names_the_first(self):
        _stage, tips = self.tips_for("House", [
            {"actionDate": "2026-05-12", "text": "Referred to the Committee on Ways and Means, and in addition to the "
                                                  "Committees on Agriculture and Armed Services, for a period to be determined."}])
        self.assertEqual(tips["committee"], "Referred to the Committee on Ways and Means, May 12, 2026.")

    def test_a_subcommittee_referral_does_not_replace_the_committee(self):
        _stage, tips = self.tips_for("House", [
            {"actionDate": "2026-05-12", "text": "Referred to the House Committee on Agriculture."},
            {"actionDate": "2026-06-02", "text": "Referred to the Subcommittee on Livestock, Dairy, and Poultry."}])
        self.assertEqual(tips["committee"], "Referred to the House Committee on Agriculture, May 12, 2026.")

    def test_a_committee_name_with_commas_is_kept_whole(self):
        for name in ("Commerce, Science, and Transportation", "Health, Education, Labor, and Pensions",
                     "Banking, Housing, and Urban Affairs", "Agriculture, Nutrition, and Forestry"):
            _stage, tips = self.tips_for("Senate", [
                {"actionDate": "2026-05-11", "text": f"Read twice and referred to the Committee on {name}."}])
            self.assertEqual(tips["committee"], f"Referred to the Committee on {name}, May 11, 2026.")

    def test_no_referral_no_tip(self):
        _stage, tips = self.tips_for("Senate", [])
        self.assertNotIn("committee", tips)

    def test_a_bill_that_skipped_committee_keeps_the_skipped_note(self):
        b = build("s", 4631)
        self.assertEqual(b["tips"]["committee"], "Skipped. No committee vote.")


class StageTests(unittest.TestCase):
    def test_signed_law(self):
        b = build("hr", 2347)
        self.assertEqual(b["stage"], "law")
        self.assertEqual(b["origin"], "house")
        self.assertEqual(b["next"], "")
        self.assertEqual(b["status"], "President signed the bill. It became Public Law 119-155.")
        self.assertIn("Public Law 119-155", b["events"][-1]["text"])
        self.assertIn("41-0", b["tips"]["committee"])
        # Each chamber's station shows the latest thing that chamber did
        self.assertEqual(b["tips"]["first"], "House agreed to the Senate amendment, 249-176, Dec 1, 2026.")
        self.assertEqual(b["tips"]["second"], "Senate passed the bill with an amendment, 62-33, Nov 19, 2026.")
        self.assertNotIn("cleared", b["tips"])
        self.assertTrue(b["presented"])
        self.assertIs(b["signed"], True)  # Congress.gov records "Signed by President."

    def test_law_without_a_recorded_signature_claims_none(self):
        actions = [{"actionDate": "2026-12-31", "text": "Became Public Law No: 119-200."},
                   {"actionDate": "2026-12-18", "text": "Presented to President."}]
        stage, events, tips, *_ = ub.analyze({"originChamber": "House", "introducedDate": "2025-01-03"}, actions, "House")
        self.assertEqual(stage, "law")
        self.assertIn("It became Public Law 119-200.", [e["text"] for e in events])
        self.assertFalse([e for e in events if "signed" in e["text"]])
        self.assertEqual(tips["law"], "It became Public Law 119-200, Dec 31, 2026.")

    def test_a_card_claiming_a_signature_without_the_flag_is_built_again(self):
        card = {"events": [{"text": "President signed the bill. It became Public Law 119-200."}]}
        self.assertTrue(ub.miswritten(card))
        self.assertFalse(ub.miswritten({**card, "signed": True}))

    def test_a_companion_claiming_a_signature_without_the_flag_is_miswritten(self):
        twin = ub.slim_twin({"id": "s9", "stage": "law", "status": "President signed the bill. It became Public Law 119-200."}, "identical")
        self.assertTrue(ub.miswritten(twin))
        signed = ub.slim_twin({"id": "s9", "stage": "law", "status": twin["status"], "signed": True}, "identical")
        self.assertFalse(ub.miswritten(signed))

    def test_cleared_senate_bill_skipped_committee(self):
        b = build("s", 4631)
        self.assertEqual(b["stage"], "second")
        self.assertTrue(b["cleared"])
        self.assertEqual(b["origin"], "senate")
        self.assertNotIn("presented", b)  # cleared, but not yet sent to the President
        self.assertEqual(b["tips"]["committee"], "Skipped. No committee vote.")
        self.assertIn("Senate agreed to the House amendment", b["tips"]["first"])  # the Senate's latest action
        self.assertIn("President", b["next"])

    def test_passed_one_chamber(self):
        b = build("hr", 11270)
        self.assertEqual(b["stage"], "first")
        self.assertIn("376-43", b["tips"]["first"])
        self.assertEqual(b["status"], "House passed the bill, 376-43.")  # not the raw last entry, which is Senate paperwork
        self.assertEqual(b["next"], "Next is a vote in the Senate.")

    def test_latest_update_is_plain_language_not_paperwork(self):
        # Congress.gov's raw last entry for this bill is "Message on Senate action sent to the House."
        b = build("s", 4631)
        self.assertEqual(b["status"], "Senate agreed to the House amendment by unanimous consent.")
        self.assertEqual(b["updated"], "2026-12-15")

    def test_events_are_in_date_order(self):
        for args in (("hr", 2347), ("s", 4631), ("hr", 11270)):
            dates = [e["date"] for e in build(*args)["events"]]
            self.assertEqual(dates, sorted(dates))


def presented_bill(presented="2026-12-18", extra=(), today=date(2026, 12, 24), adjourned=None):
    """A House bill on the President's desk, built from made-up API responses."""
    actions = [{"actionDate": presented, "text": "Presented to President."}, *extra]
    bill = {"title": "Desk Act", "originChamber": "House", "introducedDate": "2026-01-05"}

    sessions = [{"chamber": c, "number": 2, **({"endDate": adjourned} if adjourned else {})} for c in ("House of Representatives", "Senate")]

    def fetch(path, **params):
        if path.startswith("congress/"):
            return {"congress": {"sessions": sessions}}
        return {"actions": actions[::-1]} if path.endswith("/actions") else {"bill": bill}

    ub.forget_fetches()
    with mock.patch.object(ub, "fetch", fetch):
        return ub.build_bill({"congress": 119, "type": "hr", "number": 1}, None, False, today)


class SigningDeadlineTests(unittest.TestCase):
    """The President has ten days, not counting Sundays, from the day a bill is presented."""

    def test_the_tenth_day_after_skips_sundays(self):
        self.assertEqual(ub.signing_deadline(date(2026, 12, 18)), date(2026, 12, 30))

    def test_a_window_that_crosses_new_year(self):
        self.assertEqual(ub.signing_deadline(date(2026, 12, 22)), date(2027, 1, 2))

    def test_a_bill_on_the_desk_says_when_the_window_ends(self):
        self.assertEqual(presented_bill()["signBy"], "2026-12-30")

    def test_a_signed_or_vetoed_bill_has_no_deadline(self):
        for text in ("Signed by President.", "Vetoed by President.", "Became Public Law No: 119-200."):
            with self.subTest(text):
                self.assertFalse(presented_bill(extra=[{"actionDate": "2026-12-21", "text": text}]).get("signBy"))

    def test_a_companion_carries_its_deadline(self):
        self.assertEqual(ub.slim_twin(presented_bill(), "text")["signBy"], "2026-12-30")

    def test_a_card_on_the_desk_without_a_deadline_is_built_again(self):
        card = presented_bill()
        self.assertFalse(ub.miswritten(card, date(2026, 12, 24)))
        del card["signBy"]
        self.assertTrue(ub.miswritten(card, date(2026, 12, 24)))
        self.assertTrue(ub.miswritten({"id": "s1", "twin": card}, date(2026, 12, 24)))


class PocketVetoTests(unittest.TestCase):
    """A pocket veto: the window closed unsigned after Congress had adjourned for good, so the bill could not go back."""

    PRESENTED = {"actionDate": "2026-12-18", "text": "Presented to President."}

    def assertPocketVetoed(self, b):
        self.assertTrue(b["vetoed"] and b["vetoFinal"] and b["pocketVetoed"])
        self.assertNotIn("signBy", b)
        self.assertEqual(b["stage"], "second")
        self.assertEqual(b["status"], "Pocket vetoed by the President.")
        self.assertTrue(b["tips"]["law"].startswith("Pocket vetoed by the President, "))
        self.assertNotIn("President vetoed the bill.", [e["text"] for e in b["events"]])

    def assertNotPocketVetoed(self, b):
        self.assertNotIn("pocketVetoed", b)
        self.assertNotIn("vetoFinal", b)

    def setUp(self):
        ub.forget_fetches()

    def test_adjournment_is_read_from_the_saved_response(self):
        self.assertEqual(ub.adjourned_for_good(110), date(2009, 1, 3))
        self.assertIsNone(ub.adjourned_for_good(119))  # its second session is still open

    def test_the_first_session_ending_is_not_for_good(self):
        sessions = [{"chamber": c, "number": 1, "endDate": "2026-01-03"} for c in ("House of Representatives", "Senate")]
        with mock.patch.object(ub, "fetch", lambda path: {"congress": {"sessions": sessions}}):
            self.assertIsNone(ub.adjourned_for_good(119))

    def test_unsigned_after_congress_left_is_a_pocket_veto(self):
        b = presented_bill(today=date(2027, 1, 7), adjourned="2026-12-23")
        self.assertPocketVetoed(b)
        self.assertEqual(b["updated"], "2026-12-30")
        self.assertEqual(b["next"], "The pocket veto stands: Congress would have to pass the bill again.")

    def test_a_passed_date_alone_is_not_enough(self):
        for adjourned in (None, "2027-01-03", "2026-12-30"):  # unknown, after the deadline, on it
            with self.subTest(adjourned):
                b = presented_bill(today=date(2027, 1, 20), adjourned=adjourned)
                self.assertNotPocketVetoed(b)
                self.assertNotIn("vetoed", b)
                self.assertEqual(b["signBy"], "2026-12-30")

    def test_the_record_gets_a_week_to_show_a_signature(self):
        self.assertNotPocketVetoed(presented_bill(today=date(2027, 1, 6), adjourned="2026-12-23"))

    def test_a_signed_bill_is_not_pocket_vetoed(self):
        signed = {"actionDate": "2026-12-30", "text": "Signed by President."}
        self.assertNotPocketVetoed(presented_bill(extra=[signed], today=date(2027, 1, 20), adjourned="2026-12-23"))

    def test_a_veto_recorded_after_congress_left_is_a_pocket_veto(self):
        # Congress.gov recorded the 2007 pocket veto of H.R. 1585 only as "Vetoed by President."
        veto = {"actionDate": "2026-12-28", "text": "Vetoed by President."}
        self.assertPocketVetoed(presented_bill(extra=[veto], today=date(2027, 1, 7), adjourned="2026-12-23"))

    def test_a_veto_returned_while_congress_sat_is_an_ordinary_one(self):
        veto = {"actionDate": "2026-12-21", "text": "Vetoed by President."}
        b = presented_bill(extra=[veto], today=date(2027, 1, 20), adjourned="2026-12-23")
        self.assertNotIn("pocketVetoed", b)
        self.assertTrue(b["vetoed"])

    def test_the_record_calling_it_one_is_enough(self):
        veto = {"actionDate": "2026-12-30", "text": "Pocket Vetoed by President."}  # no presentment listed is needed for this
        self.assertPocketVetoed(presented_bill(extra=[veto], today=date(2026, 12, 31)))
        self.assertEqual(update_index.stage_of("hr", veto["text"]), "second")

    def test_a_companion_carries_the_label(self):
        b = presented_bill(today=date(2027, 1, 7), adjourned="2026-12-23")
        self.assertTrue(ub.slim_twin(b, "text")["pocketVetoed"])
        self.assertFalse(ub.miswritten(b, date(2027, 1, 20)))  # settled: not built again


class DeskRebuildTests(unittest.TestCase):
    """Ninety bills can sit on the desk at once, so they are not rebuilt run after run."""

    def setUp(self):
        ub.forget_fetches()

    def stale(self, card, today, adjourned):
        sessions = [{"chamber": c, "number": 2, **({"endDate": adjourned} if adjourned else {})} for c in ("House", "Senate")]
        ub.forget_fetches()
        with mock.patch.object(ub, "fetch", lambda path: {"congress": {"sessions": sessions}}):
            return ub.miswritten(card, today)

    def test_a_passed_date_alone_does_not_rebuild_a_card(self):
        card = presented_bill()
        for adjourned in (None, "2027-01-03"):
            with self.subTest(adjourned):
                self.assertFalse(self.stale(card, date(2027, 1, 20), adjourned))

    def test_a_card_that_could_be_pocket_vetoed_is_built_again(self):
        card = presented_bill()
        self.assertTrue(self.stale(card, date(2027, 1, 7), "2026-12-23"))
        self.assertFalse(self.stale(card, date(2027, 1, 6), "2026-12-23"))  # still waiting for the record

    def test_a_signed_bill_awaiting_its_law_number_is_not_built_every_run(self):
        card = presented_bill(extra=[{"actionDate": "2026-12-23", "text": "Signed by President."}])
        self.assertEqual(card["signBy"], "")
        self.assertFalse(self.stale(card, date(2027, 1, 20), "2026-12-23"))

    def test_bills_that_moved_are_built_before_cards_being_corrected(self):
        entries = [{"congress": 119, "type": "hr", "number": n} for n in (1, 2)]
        old = {"id": "hr1", "stage": "second", "presented": True, "listed": [entries[0], None, None]}
        build = ub.to_build(entries, {"hr1": old}, {}, 1)[0]
        self.assertEqual(build, [entries[1]])


class BriefTests(unittest.TestCase):
    def test_drops_filler_and_calendar_numbers(self):
        self.assertEqual(
            ub.brief("Received in the Senate. Read twice. Placed on Senate Legislative Calendar under General Orders. Calendar No. 721."),
            "Placed on Senate Legislative Calendar.")
        self.assertEqual(ub.brief("Placed on the Union Calendar, Calendar No. 781."), "Placed on the Union Calendar.")

    def test_long_action_is_cut_at_a_word(self):
        self.assertLessEqual(len(ub.brief("Motion to proceed to consideration of the measure agreed to by Yea-Nay vote")), 53)


class VetoTests(unittest.TestCase):
    def test_vetoed_bill_is_not_awaiting_a_signature(self):
        b = build("hr", 185)
        self.assertEqual(b["stage"], "second")
        self.assertTrue(b["vetoed"])
        self.assertEqual(b["status"], "President vetoed the bill.")
        self.assertNotIn("signature", b["next"])
        self.assertIn("two-thirds", b["next"])
        self.assertTrue(b["tips"]["law"].startswith("President vetoed the bill"))
        self.assertIn("419-4", b["tips"]["first"])

    def test_signed_bill_is_not_marked_vetoed(self):
        self.assertNotIn("vetoed", build("hr", 2347))

    def test_a_veto_Congress_can_still_override_is_not_final(self):
        b = build("hr", 185)
        self.assertTrue(b["vetoed"])
        self.assertNotIn("vetoFinal", b)

    def test_a_veto_is_final_once_the_congress_has_ended(self):
        entry = {"congress": 119, "type": "hr", "number": 185}
        self.assertNotIn("vetoFinal", ub.build_bill(entry, today=date(2027, 1, 2)))
        self.assertTrue(ub.build_bill(entry, today=date(2027, 1, 3))["vetoFinal"])

    def test_a_signed_bill_is_never_marked_final(self):
        self.assertNotIn("vetoFinal", ub.build_bill({"congress": 119, "type": "hr", "number": 2347}, today=date(2030, 1, 1)))

    OVERRIDDEN = [  # newest first, as Congress.gov sends them (H.R. 185)
        {"actionDate": "2026-12-17", "text": "Became Public Law No: 119-164."},
        {"actionDate": "2026-12-17", "text": "Passed Senate over veto by Yea-Nay Vote. 98 - 1."},
        {"actionDate": "2026-12-17", "text": "Passed House over veto: Passed by the Yeas and Nays: 415 - 5."},
        {"actionDate": "2026-12-16", "text": "Vetoed by President."},
        {"actionDate": "2026-12-04", "text": "Presented to President."}]

    def test_an_overridden_veto_is_not_a_signature(self):
        stage, events, tips, *_ = ub.analyze({"originChamber": "House", "introducedDate": "2025-01-03"}, self.OVERRIDDEN, "House")
        self.assertEqual(stage, "law")
        texts = [e["text"] for e in events]
        self.assertIn("It became Public Law 119-164 over the veto.", texts)
        self.assertFalse([t for t in texts if "signed" in t])
        self.assertEqual(tips["law"], "President vetoed the bill, Dec 16, 2026.")

    def test_a_card_that_does_not_note_its_override_is_built_again(self):
        entry = {"congress": 119, "type": "hr", "number": 185}
        lines = {"hr185": ["2026-12-17", "Became Public Law No: 119-164."]}
        card = {"id": "hr185", "stage": "law", "events": [{"text": "President vetoed the bill."}]}
        card["listed"] = ub.list_mark(entry, card, lines)
        self.assertEqual(ub.to_build([entry], {"hr185": card}, lines)[0], [entry])
        card["overridden"] = True
        self.assertEqual(ub.to_build([entry], {"hr185": card}, lines)[0], [])

    def test_a_card_that_calls_an_override_a_signature_is_built_again(self):
        entry = {"congress": 119, "type": "hr", "number": 185}
        lines = {"hr185": ["2026-12-17", "Became Public Law No: 119-164."]}
        card = {"id": "hr185", "events": [{"text": "President vetoed the bill."},
                                         {"text": "President signed the bill. It became Public Law 119-164."}]}
        card["listed"] = ub.list_mark(entry, card, lines)
        self.assertEqual(ub.to_build([entry], {"hr185": card}, lines)[0], [entry])
        card["events"][1]["text"] = "It became Public Law 119-164 over the veto."
        self.assertEqual(ub.to_build([entry], {"hr185": card}, lines)[0], [])

    def test_a_failed_vote_whose_reconsideration_was_tabled_is_rejected(self):
        b = build("sjres", 49)
        self.assertTrue(b["rejected"])
        self.assertIn("voted down", b["next"])
        self.assertIn("49-49", b["tips"]["first"])

    def test_a_failed_vote_alone_can_be_retried(self):
        failed = [{"actionDate": "2026-05-01", "text": "Failed of passage/not agreed to in Senate: Failed of passage in Senate by Yea-Nay Vote. 49 - 49."}]
        tabled = {"actionDate": "2026-05-01", "text": "Motion to table the motion to reconsider the vote by which S.J. Res. 49 failed of passage agreed to in Senate."}
        self.assertFalse(ub.voted_down(failed, "committee", "Senate"))
        self.assertTrue(ub.voted_down([tabled] + failed, "committee", "Senate"))

    def test_a_suspension_vote_is_never_final(self):
        actions = [{"actionDate": "2026-05-01", "text": "Motion to reconsider laid on the table Agreed to without objection."},
                   {"actionDate": "2026-05-01", "text": "Failed of passage/not agreed to in House: On motion to suspend the rules and pass the bill Failed."}]
        self.assertFalse(ub.voted_down(actions, "committee", "House"))

    def test_a_chamber_that_later_passed_it_is_not_a_rejection(self):
        actions = [{"actionDate": "2026-05-01", "text": "Motion to reconsider laid on the table Agreed to without objection."},
                   {"actionDate": "2026-05-01", "text": "Failed of passage/not agreed to in House: On passage Failed."}]
        self.assertTrue(ub.voted_down(actions, "committee", "House"))
        self.assertFalse(ub.voted_down(actions, "first", "House"))

    def test_a_hand_written_summary_from_before_is_not_kept(self):
        entry = {"congress": 119, "type": "hr", "number": 185}
        old = {"summary": "Typed by hand.", "listed": [{**entry, "summary": "Typed by hand."}, None, None]}
        self.assertNotIn("Typed by hand", ub.build_bill(entry, old)["summary"])
        old["listed"] = [entry, None, None]
        self.assertIn("Typed by hand", ub.build_bill(entry, old)["summary"])

    def test_a_companion_keeps_its_rejected_flag(self):
        self.assertTrue(ub.slim_twin(build("sjres", 49), "identical")["rejected"])

    def test_the_end_of_each_congress(self):
        self.assertEqual(ub.congress_end(119), date(2027, 1, 3))
        self.assertEqual(ub.congress_end(1), date(1791, 1, 3))


class SummaryTests(unittest.TestCase):
    def test_summary_drops_the_repeated_title(self):
        text = ub.summary_from_api(119, "hr", 185)
        self.assertTrue(text.startswith("This bill strengthens"))
        self.assertNotIn("&nbsp;", text)


class RepeatedTitleTests(unittest.TestCase):
    TITLED = "Safe Cloud Storage Act This act limits the liability of vendors."

    def test_the_title_over_an_acts_description_is_dropped(self):
        with mock.patch.object(ub, "fetch", return_value={"summaries": [{"text": "<p><strong>Safe Cloud Storage Act</strong></p><p>This act limits it.</p>"}]}):
            self.assertEqual(ub.summary_from_api(119, "hr", 7834), "This act limits it.")

    def test_a_later_sentence_is_not_mistaken_for_the_start(self):
        for text in ("This bill limits liability. This act takes effect later.", "A farm bill. This bill does more."):
            self.assertEqual(ub.untitled(text), text)

    def test_a_saved_description_that_repeats_the_title_is_cleaned(self):
        b = ub.build_bill({"congress": 119, "type": "hr", "number": 11270}, {"summary": self.TITLED})
        self.assertTrue(b["summary"].startswith("This act limits"), b["summary"])

    def test_a_card_saved_that_way_is_built_again(self):
        entry = {"congress": 119, "type": "hr", "number": 7834}
        card = {"id": "hr7834", "summary": self.TITLED}
        card["listed"] = ub.list_mark(entry, card, {})
        self.assertEqual(ub.to_build([entry], {"hr7834": card}, {})[0], [entry])


class SponsorTests(unittest.TestCase):
    def test_every_summary_names_its_sponsor(self):
        b = ub.build_bill({"congress": 119, "type": "hr", "number": 11270}, {"summary": "A farm bill."})
        self.assertEqual(b["summary"], "A farm bill. Sponsored by Rep. Glenn Thompson (R-PA).")

    def test_sponsor_not_added_twice(self):
        b = ub.build_bill({"congress": 119, "type": "hr", "number": 11270},
                          {"summary": "A farm bill. Sponsored by Rep. Glenn Thompson (R-PA)."})
        self.assertEqual(b["summary"].count("Sponsored by"), 1)

    def test_a_fuller_sponsor_line_is_kept(self):
        b = ub.build_bill({"congress": 119, "type": "s", "number": 4631},
                          {"summary": "Protects whistleblowers. Sponsored by Sen. Gary Peters (D-MI) with Sen. Chuck Grassley (R-IA)."})
        self.assertTrue(b["summary"].endswith("with Sen. Chuck Grassley (R-IA)."))


class EarlyDraftTests(unittest.TestCase):
    DRAFT = ("The following analysis is based on draft bill text that was made available by the House of "
             "Representatives and may differ from the bill text as introduced.")
    WHO = "Sponsored by Rep. Brett Guthrie (R-KY)."

    def described(self, answer, summary=None, tried="2026-12-23", **more):
        bill = {"id": "hr3286", "congress": 119, "summary": summary or f"{self.DRAFT} {self.WHO}", "summaryTried": tried, **more}
        with mock.patch.object(ub, "summary_from_api", return_value=answer) as asked:
            ub.describe([bill], "2026-12-24")
        return bill, asked.call_count

    def test_a_description_of_a_draft_is_replaced(self):
        bill, _ = self.described("This bill funds health programs.")
        self.assertEqual(bill["summary"], f"This bill funds health programs. {self.WHO}")

    def test_it_is_not_replaced_by_nothing_or_by_another_draft_description(self):
        for answer in ("", f"{self.DRAFT} More."):
            bill, asked = self.described(answer)
            self.assertEqual((bill["summary"], asked), (f"{self.DRAFT} {self.WHO}", 1))

    def test_it_is_asked_for_at_most_once_a_day(self):
        self.assertEqual(self.described("This bill.", tried="2026-12-24")[1], 0)

    def test_rebuilding_a_moved_bill_does_not_forget_that_today_was_tried(self):
        b = ub.build_bill({"congress": 119, "type": "hr", "number": 11270},
                          {"summary": self.DRAFT, "summaryTried": "2026-12-24"})
        self.assertEqual(b["summaryTried"], "2026-12-24")

    def test_any_other_description_is_left_alone(self):
        summary = f"This bill updates draft registration. {self.WHO}"
        bill, asked = self.described("This bill does something else.", summary=summary, summaryLimit=ub.SUMMARY_LIMIT)
        self.assertEqual((bill["summary"], asked), (summary, 0))


def answer(text):
    return mock.patch.object(ub, "fetch", return_value={"summaries": [{"text": text}]})


class LongSummaryTests(unittest.TestCase):
    SENTENCE = "This bill directs the U.S. Department of Energy to report to Congress on grid reliability. "

    def test_it_keeps_up_to_600_characters_ending_on_a_full_sentence(self):
        with answer(self.SENTENCE * 12):
            text = ub.summary_from_api(119, "hr", 1)
        self.assertEqual(text, (self.SENTENCE * 6).strip())
        self.assertLessEqual(len(text), 600)

    def test_an_abbreviation_is_not_the_end_of_a_sentence(self):
        with answer("This bill is short. " + "It amends title 42 of the U.S. Code " * 20 + "."):
            self.assertEqual(ub.summary_from_api(119, "hr", 1), "This bill is short.")

    def test_a_sentence_may_end_inside_brackets_or_quotes(self):
        self.assertEqual(ub.shortened('It passed (as amended.) Then "more." And the rest of it.', 40),
                         'It passed (as amended.) Then "more."')

    def test_one_endless_sentence_is_cut_at_a_word(self):
        with answer("This bill " + "and more " * 100):
            text = ub.summary_from_api(119, "hr", 1)
        self.assertRegex(text, r" (and|more)\.\.\.$")  # no half word
        self.assertLessEqual(len(text), 603)


class LengthenTests(unittest.TestCase):
    WHO = "Sponsored by Rep. Ann Lee (D-ME)."

    def card(self, number=1, **more):
        return {"id": f"hr{number}", "congress": 119, "summary": f"This bill does a thing. {self.WHO}", **more}

    def describe(self, bills, text="This bill does a thing. It does more too."):
        with mock.patch.object(ub, "summary_from_api", return_value=text) as asked:
            ub.describe(bills, "2026-12-24")
        return asked.call_count

    def test_a_card_cut_the_old_way_is_filled_in(self):
        bill = self.card()
        self.describe([bill])
        self.assertEqual(bill["summary"], f"This bill does a thing. It does more too. {self.WHO}")
        self.assertEqual(bill["summaryLimit"], 600)

    def test_it_is_not_asked_again_once_filled_in(self):
        self.assertEqual(self.describe([self.card(summaryLimit=600)]), 0)

    def test_only_a_few_a_run(self):
        self.assertEqual(self.describe([self.card(n) for n in range(30)]), ub.LENGTHEN_PER_RUN)

    def test_a_description_that_itself_says_sponsored_by_is_not_repeated(self):
        bill = self.card(summary="This bill renames a program Sponsored by the VA. It also reports.")
        self.describe([bill], "This bill does more.")
        self.assertEqual(bill["summary"], "This bill does more.")

    def test_no_answer_keeps_the_old_one_and_waits_a_day(self):
        bill = self.card()
        self.describe([bill], "")
        self.assertEqual((bill["summary"], bill.get("summaryLimit")), (self.card()["summary"], None))
        self.assertEqual(self.describe([bill]), 0)

    def test_a_newly_built_card_is_marked_and_keeps_the_mark(self):
        entry = {"congress": 119, "type": "hr", "number": 185}
        first = ub.build_bill(entry)
        self.assertEqual(first["summaryLimit"], 600)
        self.assertEqual(ub.build_bill(entry, first)["summaryLimit"], 600)


class LongTitleTests(unittest.TestCase):
    TITLES = {"titles": [
        {"titleType": "Display Title", "title": "Lighthouse Act"},
        {"titleType": "Official Title from EH (Engrossed in House) bill text", "title": "To mend lighthouses, as passed."},
        {"titleType": "Official Title as Introduced", "title": "To mend lighthouses, and for other purposes."}]}
    ENTRY = {"congress": 119, "type": "hr", "number": 11270}

    def described(self, **more):
        bill = {"id": "hr1", "congress": 119, "summary": "Sponsored by Rep. Ann Lee (D-ME).", **more}
        fetch = lambda path, **p: self.TITLES if path.endswith("/titles") else {"summaries": []}
        with mock.patch.object(ub, "fetch", fetch):
            ub.describe([bill], "2026-12-24")
        return bill

    def test_a_card_with_no_description_gets_the_official_title(self):
        self.assertEqual(self.described()["longTitle"], "To mend lighthouses, and for other purposes.")

    def test_the_title_as_enacted_wins(self):
        titles = self.TITLES["titles"] + [{"titleType": "Official Title as Enacted", "title": "An act to mend them."}]
        with mock.patch.object(ub, "fetch", return_value={"titles": titles}):
            self.assertEqual(ub.official_title(119, "hr", 1), "An act to mend them.")

    def test_a_failed_request_waits_a_day(self):
        bill = {"id": "hr1", "congress": 119, "summary": ""}
        with mock.patch.object(ub, "fetch", side_effect=OSError) as fetch:
            ub.describe([bill], "2026-12-24")
            ub.describe([bill], "2026-12-24")
        self.assertEqual(fetch.call_count, 2)  # the description once and the titles once
        self.assertNotIn("longTitle", bill)

    def test_it_is_dropped_once_there_is_a_description(self):
        bill = {"id": "hr1", "congress": 119, "summary": "", "longTitle": "To mend."}
        with mock.patch.object(ub, "summary_from_api", return_value="This bill mends."):
            ub.describe([bill], "2026-12-24")
        self.assertNotIn("longTitle", bill)

    def test_rebuilding_keeps_it(self):
        old = {"summary": "", "longTitle": "To mend.", "titleTried": "2026-12-24"}
        with mock.patch.object(ub, "summary_from_api", return_value=""):
            built = ub.build_bill(self.ENTRY, old)
        self.assertEqual((built["longTitle"], built["titleTried"]), ("To mend.", "2026-12-24"))


class HelperTests(unittest.TestCase):
    def test_vote_phrase(self):
        self.assertEqual(ub.vote_phrase("Passed by the Yeas and Nays: 376 - 43 (Roll no. 355)."), ", 376-43")
        self.assertEqual(ub.vote_phrase("Agreed to by voice vote."), " by voice vote")
        self.assertEqual(ub.vote_phrase("passed by Unanimous Consent."), " by unanimous consent")
        self.assertEqual(ub.vote_phrase("Placed on the calendar."), "")

    def test_second_chamber_passing_unchanged_clears_the_bill(self):
        bill = {"originChamber": "Senate", "introducedDate": "2026-01-01"}
        actions = [
            {"actionDate": "2026-02-01", "text": "Passed/agreed to in Senate: Passed Senate with an amendment by Unanimous Consent."},
            {"actionDate": "2026-12-09", "text": "Passed/agreed to in House: On motion to suspend the rules and pass the bill Agreed to by voice vote."},
        ]
        result = ub.analyze(bill, actions, "Senate")
        self.assertEqual(result[0], "second")
        self.assertTrue(result[6])  # cleared: Congress is done, only the President is left

    def test_second_chamber_amending_does_not_clear_the_bill(self):
        bill = {"originChamber": "Senate", "introducedDate": "2026-01-01"}
        actions = [
            {"actionDate": "2026-02-01", "text": "Passed/agreed to in Senate: Passed Senate by Unanimous Consent."},
            {"actionDate": "2026-12-09", "text": "Passed/agreed to in House: On motion to suspend the rules and pass the bill, as amended Agreed to by voice vote."},
        ]
        result = ub.analyze(bill, actions, "Senate")
        self.assertEqual(result[0], "second")
        self.assertFalse(result[6])  # still has to be reconciled

    def test_disagreement_is_not_clearing(self):
        bill = {"originChamber": "House", "introducedDate": "2026-01-01"}
        actions = [
            {"actionDate": "2026-02-01", "text": "Passed/agreed to in House: On passage Passed by the Yeas and Nays: 300 - 100."},
            {"actionDate": "2026-03-01", "text": "Passed/agreed to in Senate: Passed Senate with an amendment by voice vote."},
            {"actionDate": "2026-04-01", "text": "Resolving differences -- House actions: On motion that the House disagree to the Senate amendment Agreed to by voice vote."},
        ]
        stage = ub.analyze(bill, actions, "House")[0]
        self.assertEqual(stage, "second")


class VetoOverrideTests(unittest.TestCase):
    """Both chambers passing a bill over a veto makes it law, even before Congress.gov records a Public Law number."""

    def setUp(self):
        self._old = ub.OFFLINE_DIR
        ub.OFFLINE_DIR = str(HERE / "fixtures" / "override")

    def tearDown(self):
        ub.OFFLINE_DIR = self._old

    def test_override_by_both_chambers_becomes_law(self):
        b = build("hr", 185)
        self.assertEqual(b["stage"], "law")
        self.assertNotIn("vetoed", b)
        self.assertEqual(b["next"], "")
        self.assertEqual(b["tips"]["law"], "President vetoed the bill, Dec 16, 2026.")  # the President's own action
        self.assertTrue(any("over the veto" in e["text"] for e in b["events"]))


if __name__ == "__main__":
    unittest.main()


class PresentedWithoutSenateRecordTests(unittest.TestCase):
    """Congress.gov can list "Presented to President" before it lists the second chamber's vote."""

    ACTIONS = [
        {"actionDate": "2026-12-18", "text": "Presented to President."},
        {"actionDate": "2026-12-11", "text": "Passed/agreed to in House: On passage Passed by the Yeas and Nays: 376 - 43 (Roll no. 355)."},
    ]
    BILL = {"originChamber": "House", "introducedDate": "2026-12-09"}

    def test_presentment_text_does_not_become_the_senate_stations_tip(self):
        stage, events, tips, presented, origin, other, cleared = ub.analyze(self.BILL, self.ACTIONS, "House")
        self.assertEqual(stage, "second")  # it is past the Senate, even though the Senate vote is not listed yet
        self.assertTrue(presented)
        self.assertTrue(cleared)
        self.assertNotIn("second", tips)  # not "Presented to the President, Dec 18, 2026."
        self.assertIn("376-43", tips["first"])

    def test_presentment_is_the_presidents_tip(self):
        tips = ub.analyze(self.BILL, self.ACTIONS, "House")[2]
        self.assertEqual(tips["law"], "Presented to the President, Dec 18, 2026.")

    def test_a_signed_bill_keeps_its_signing_tip(self):
        actions = [{"actionDate": "2026-12-19", "text": "Became Public Law No: 119-200."},
                   {"actionDate": "2026-12-19", "text": "Signed by President."}] + self.ACTIONS
        tips = ub.analyze(self.BILL, actions, "House")[2]
        self.assertTrue(tips["law"].startswith("President signed the bill"))


class SecondStationOwnActionsTests(unittest.TestCase):
    """A station only shows what its own chamber did. When Congress.gov has not listed that chamber's vote, the
    station is still marked reached, but it gets no text borrowed from the other chamber or the President."""

    def test_clearing_by_the_origin_chamber_is_not_the_second_chambers_tip(self):
        bill = {"originChamber": "Senate", "introducedDate": "2026-01-01"}
        actions = [
            {"actionDate": "2026-12-15", "text": "Resolving differences -- Senate actions: Senate agreed to House amendment by Unanimous Consent."},
        ]
        stage, events, tips, presented, origin, other, cleared = ub.analyze(bill, actions, "Senate")
        self.assertEqual(stage, "second")
        self.assertTrue(cleared)
        self.assertNotIn("second", tips)  # the House station must not say "Senate agreed to the House amendment"

    def test_the_second_chambers_own_vote_still_shows(self):
        bill = {"originChamber": "Senate", "introducedDate": "2026-01-01"}
        actions = [
            {"actionDate": "2026-12-09", "text": "Passed/agreed to in House: On motion to suspend the rules and pass the bill Agreed to by voice vote."},
            {"actionDate": "2026-02-01", "text": "Passed/agreed to in Senate: Passed Senate with an amendment by Unanimous Consent."},
        ]
        tips = ub.analyze(bill, actions, "Senate")[2]
        self.assertIn("House passed the bill", tips["second"])


class RejectedTests(unittest.TestCase):
    """S.J.Res. 49 failed 49-49 in the Senate and the motion to reconsider was tabled: voted down for good."""

    def setUp(self):
        self.b = build("sjres", 49)
        self.texts = [e["text"] for e in self.b["events"]]

    def test_the_failed_vote_is_in_the_history_once(self):
        self.assertEqual(self.texts.count("Senate voted the bill down, 49-49."), 1)

    def test_the_failed_vote_is_the_latest_update(self):
        self.assertEqual(self.b["status"], "Senate voted the bill down, 49-49.")

    def test_the_station_it_failed_at_says_so(self):
        self.assertEqual(self.b["stage"], "committee")
        self.assertEqual(self.b["tips"]["first"], "Senate voted the bill down, 49-49, Apr 30, 2025.")

    def test_a_discharged_committee_reads_as_discharged(self):
        self.assertIn("Discharged from the Committee on Finance.", self.texts)
        self.assertEqual(self.b["tips"]["committee"], "Discharged from the Committee on Finance, Apr 30, 2025.")

    def test_a_failed_suspension_vote_says_two_thirds_were_needed(self):
        bill = {"originChamber": "House", "introducedDate": "2026-01-01"}
        actions = [{"actionDate": "2026-12-16", "text": "Failed of passage/not agreed to in House: On motion to suspend the rules and pass the bill Failed by the Yeas and Nays: (2/3 required): 204 - 213 (Roll no. 370)."}]
        stage, events = ub.analyze(bill, actions, "House")[:2]
        self.assertEqual(stage, "committee")  # it reached a floor vote, though nothing passed
        self.assertIn("House voted the bill down under suspension of the rules (two-thirds needed), 204-213.", [e["text"] for e in events])

