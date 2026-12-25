"""Nicknames: what the model suggests is checked before any headline is counted by it.

Run: python3 -m unittest discover -s tests
"""
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import name_bills as nb  # noqa: E402

FARM = {"id": "hr11270", "congress": 119, "title": "Farm, Food, and National Security Act of 2026",
        "summary": "A five-year farm bill funding USDA programs.", "stage": "second"}


def bill(bid, title="Farm Act of 2026", stage="committee", summary=""):
    return {"id": bid, "congress": 119, "title": title, "summary": summary, "stage": stage}


class CleanTests(unittest.TestCase):
    def clean(self, *names, title=FARM["title"], summary=FARM["summary"]):
        return nb.clean(list(names), title, summary)

    def test_a_real_nickname_is_kept(self):
        self.assertEqual(self.clean("Farm Bill"), ["farm bill"])

    def test_words_the_bill_never_uses_are_refused(self):
        self.assertEqual(self.clean("ethanol bill", "tariff act"), [])

    def test_broad_policy_words_alone_are_refused(self):
        self.assertEqual(self.clean("food bill", "security act", title=FARM["title"]), [])

    def test_the_shape_of_a_name(self):
        self.assertEqual(self.clean("farm", "the farm programs", "a very long farm funding programs bill", 7, ""), [])

    def test_a_plural_in_the_title_still_counts(self):
        self.assertEqual(self.clean("Whistleblower Protection Act", title="Expanding Whistleblowers Protections Act", summary=""),
                         ["whistleblower protection act"])


    def test_the_titles_next_word_is_accepted_too(self):
        self.assertEqual(self.clean("Epstein bill", title="Epstein Files Transparency Act", summary=""),
                         ["epstein bill", "epstein files bill"])


    def test_a_subject_alone_does_not_say_which_bill(self):
        for name, title in (("child act", "CHILD Act"), ("broadband act", "PLAN for Broadband Act"),
                            ("crime database act", "Count the Crimes to Cut Act database"),
                            ("wildfire mitigation act", "Wildfire Mitigation Solutions Act"),
                            ("veterans employment act", "Veterans Employment Readiness Act")):
            self.assertEqual(self.clean(name, title=title, summary=""), [], name)
        self.assertEqual(self.clean("sequoia bill", title="Save Our Sequoias Act", summary=""), ["sequoia bill"])


class ResolveTests(unittest.TestCase):
    def entries(self, *pairs):
        return {bid: {"suggested": ["farm bill"], "stage": stage, "title": "Farm Act"} for bid, stage in pairs}

    def names(self, *pairs):
        return {bid: e["names"] for bid, e in nb.resolve(self.entries(*pairs), date(2026, 12, 25)).items()}

    def test_the_bill_furthest_along_gets_a_contested_name(self):
        self.assertEqual(self.names(("hr1", "second"), ("s2", "committee")), {"hr1": ["farm bill"], "s2": []})

    def test_a_bill_and_its_companion_share_it(self):
        self.assertEqual(self.names(("hr1", "first"), ("s2", "first")), {"hr1": ["farm bill"], "s2": ["farm bill"]})

    def test_a_name_three_bills_claim_equally_counts_for_none(self):
        self.assertEqual(set(map(tuple, self.names(("hr1", "first"), ("s2", "first"), ("s3", "first")).values())), {()})


class OldLawTests(unittest.TestCase):
    """A law gives up a shared nickname 30 days after it was enacted."""
    TODAY = date(2026, 12, 25)
    NDAA = "National Defense Authorization Act for Fiscal Year "

    def entry(self, stage, title, **more):
        return {"suggested": ["defense bill"], "stage": stage, "title": title, **more}

    def holders(self, **entries):
        return sorted(bid for bid, e in nb.resolve(entries, self.TODAY).items() if e["names"])

    def law(self, enacted):
        return self.entry("law", self.NDAA + "2026", enacted=enacted)

    def live(self, stage="first"):
        return self.entry(stage, self.NDAA + "2027")

    def test_a_new_law_keeps_it(self):
        self.assertEqual(self.holders(s1=self.law("2026-11-25"), hr2=self.live()), ["s1"])

    def test_after_30_days_a_live_bill_takes_it(self):
        self.assertEqual(self.holders(s1=self.law("2026-11-24"), hr2=self.live("introduced")), ["hr2"])

    def test_an_old_law_keeps_it_when_no_live_bill_claims_it(self):
        self.assertEqual(self.holders(s1=self.law("2025-12-18")), ["s1"])

    def test_a_bill_whose_text_is_already_law_is_not_live(self):
        longer = self.entry("first", "Streamlining Procurement and " + self.NDAA + "2026")
        self.assertEqual(self.holders(s1=self.law("2025-12-18"), s2=self.entry("first", self.NDAA + "2026"), hr3=longer,
                                      hr4=self.live()), ["hr4"])

    def test_a_bill_about_an_enacted_one_is_live(self):
        fix = self.entry("committee", "A bill to make technical corrections to the " + self.NDAA + "2026")
        self.assertEqual(self.holders(s1=self.law("2025-12-18"), s2=fix), ["s2"])

    def test_a_live_bill_keeps_it_when_its_title_only_resembles_a_law(self):
        law = self.entry("law", "Privacy Protection Act", enacted="2025-01-01")
        longer = self.entry("first", "Homebuyers Privacy Protection Act")  # ends with the law's title, not "and <title>"
        self.assertEqual(self.holders(s1=law, hr2=longer), ["hr2"])
        self.assertEqual(self.holders(s1=self.law("2025-12-18"), hr2=self.live()), ["hr2"])  # a later year's bill

    def test_a_follow_up_act_is_live(self):
        first = self.entry("law", "Files Act", enacted="2025-11-19")
        self.assertEqual(self.holders(hr1=first, hr2=self.entry("committee", "Files Act II")), ["hr2"])

    def test_a_dead_bill_ranks_below_the_old_law(self):
        self.assertEqual(self.holders(s1=self.law("2025-12-18"), hr2=dict(self.live(), dead=True)), ["s1"])


class RunTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name, "names.json")
        self.bills, self.asked = [FARM], []
        for patch in (mock.patch.object(nb, "OUT", self.out), mock.patch.object(nb, "carded", lambda: self.bills),
                      mock.patch.object(nb, "ask", self.ask), mock.patch("builtins.print")):
            patch.start()
            self.addCleanup(patch.stop)

    def ask(self, batch):
        self.asked.append([b["id"] for b in batch])
        return {b["id"]: ["farm bill"] for b in batch}

    def saved(self):
        return json.loads(self.out.read_text())["bills"]

    def test_a_bill_is_asked_about_once(self):
        self.assertEqual(nb.main(), 0)
        self.assertEqual(nb.main(), 0)
        self.assertEqual(self.asked, [["hr11270"]])
        self.assertEqual(self.saved()["hr11270"]["names"], ["farm bill"])

    def test_a_retitled_bill_is_asked_about_again(self):
        nb.main()
        self.bills = [dict(FARM, title="Farm Act of 2027")]
        nb.main()
        self.assertEqual(len(self.asked), 2)

    def test_names_stored_earlier_are_held_to_todays_rules(self):
        self.out.write_text(json.dumps({"congress": 119, "bills": {"hr11270": {
            "title": FARM["title"], "stage": "second", "suggested": ["farm bill", "food bill"]}}}))
        nb.main()
        self.assertEqual(self.saved()["hr11270"]["names"], ["farm bill"])
        self.assertEqual(self.asked, [])

    def test_a_run_asks_about_only_so_many(self):
        self.bills = [bill(f"hr{n}") for n in range(100)]
        nb.main()
        self.assertEqual(sum(map(len, self.asked)), nb.PER_RUN)
        self.assertTrue(all(len(b) <= nb.BATCH for b in self.asked))

    def test_when_a_bill_was_enacted_or_died_is_stored(self):
        self.bills = [bill("hr1", stage="law"), bill("s2", stage="first"), bill("s3", stage="first")]
        self.bills[0]["updated"] = "2025-12-18"
        self.bills[1]["rejected"] = True
        self.bills[2]["twin"] = {"stage": "law"}
        nb.main()
        saved = self.saved()
        self.assertEqual(saved["hr1"]["enacted"], "2025-12-18")
        self.assertEqual([saved[b].get("dead") for b in ("hr1", "s2", "s3")], [None, True, True])

    def test_a_watcher_that_cannot_be_reached_stops_nothing(self):
        with mock.patch.object(nb, "ask", side_effect=OSError("down")):
            self.assertEqual(nb.main(), 0)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
