"""Nicknames: what the model suggests is checked before any headline is counted by it.

Run: python3 -m unittest discover -s tests
"""
import json
import sys
import tempfile
import unittest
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
        return {bid: {"suggested": ["farm bill"], "stage": stage} for bid, stage in pairs}

    def names(self, *pairs):
        return {bid: e["names"] for bid, e in nb.resolve(self.entries(*pairs)).items()}

    def test_the_bill_furthest_along_gets_a_contested_name(self):
        self.assertEqual(self.names(("hr1", "second"), ("s2", "committee")), {"hr1": ["farm bill"], "s2": []})

    def test_a_bill_and_its_companion_share_it(self):
        self.assertEqual(self.names(("hr1", "first"), ("s2", "first")), {"hr1": ["farm bill"], "s2": ["farm bill"]})

    def test_a_name_three_bills_claim_equally_counts_for_none(self):
        self.assertEqual(set(map(tuple, self.names(("hr1", "first"), ("s2", "first"), ("s3", "first")).values())), {()})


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

    def test_a_watcher_that_cannot_be_reached_stops_nothing(self):
        with mock.patch.object(nb, "ask", side_effect=OSError("down")):
            self.assertEqual(nb.main(), 0)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
