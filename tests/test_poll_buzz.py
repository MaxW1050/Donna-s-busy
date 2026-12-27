"""Checks buzz matching against a saved GDELT response (no network needed)."""
import contextlib
import email.utils
import io
import json
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import poll_buzz as pb  # noqa: E402
import update_index as ui  # noqa: E402
import update_bills as ub  # noqa: E402  (its OUT is the data/bills.js that pb.read_stages reads)

BILL = {"congress": 119, "type": "s", "number": 4103, "title": "Save Our Sequoias Act"}
ARTICLES = json.loads((HERE / "fixtures" / "buzz" / "gdelt_sequoias.json").read_text())["articles"]


def found(headline, *bills):
    return sorted(pb.Matcher(list(bills)).match(headline))


def bill(btype, number, title):
    return {"type": btype, "number": number, "title": title}


class BuzzTests(unittest.TestCase):
    def test_counts_title_and_number_dedupes_and_drops_noise(self):
        hr = dict(BILL, type="hr")
        # 2 syndicated copies count once, "H.R. 4103" counts, the unrelated hikers headline and H.R. 41030 do not
        day = pb.date(2026, 12, 20)
        items = [{"title": a["title"], "source": None, "date": day.isoformat()} for a in ARTICLES]
        library = pb.update_library([], pb.hits_from(items, "Wire", pb.Matcher([hr])), {"hr4103"}, day)
        self.assertEqual(pb.counts_from(library), {"hr4103": 2})

    def test_low_numbers_need_a_name(self):
        b = bill("hr", 1, "One Big Beautiful Bill Act")
        self.assertEqual(found("H.R. 1 vote today", b), [])
        self.assertEqual(found("One Big Beautiful Bill Act passes", b), ["hr1"])

    def test_the_official_title_without_its_year(self):
        b = bill("hr", 11270, "Farm, Food, and National Security Act of 2026")
        self.assertEqual(found("Trump signs the Farm, Food and National Security Act", b), ["hr11270"])

    def test_a_title_is_matched_as_whole_words(self):
        self.assertEqual(found("Unsafe actors in the news", bill("s", 5, "SAFE Act")), [])

    def test_a_title_many_bills_share_counts_for_none_of_them(self):
        same = [bill("hr", n, "Protecting Children Act") for n in (100, 200, 300)]
        self.assertEqual(found("Senate debates the Protecting Children Act", *same), [])
        self.assertEqual(found("Senate debates the Protecting Children Act", *same[:2]), ["hr100", "hr200"])  # companions

    def test_a_nickname_ending_bill_counts_as_act_law_or_veto_too(self):
        matcher = pb.Matcher([bill("hr", 11270, "Farm, Food, and National Security Act of 2026")], {"hr11270": ["farm bill"]})
        for headline in ("Congress passes farm bill", "New farm law takes effect", "Farm Act signed", "Trump threatens farm veto"):
            self.assertEqual(sorted(matcher.match(headline)), ["hr11270"], headline)
        self.assertEqual(matcher.match("Farm prices fall"), set())

    def test_a_nickname_ending_act_counts_only_as_written(self):
        matcher = pb.Matcher([bill("hr", 6207, "Chip EQUIP Act")], {"hr6207": ["chip act"]})
        self.assertEqual(sorted(matcher.match("Chip act clears Congress")), ["hr6207"])
        for headline in ("US chip bill angers allies", "New chip law bites", "Chip veto looms"):
            self.assertEqual(matcher.match(headline), set(), headline)

    def test_a_nickname_for_a_bill_not_listed_is_ignored(self):
        self.assertEqual(pb.Matcher([], {"hr9": ["farm bill"]}).match("farm bill"), set())

    def test_short_title(self):
        self.assertEqual(pb.short_title("Farm, Food, and National Security Act of 2026"), "Farm, Food, and National Security Act")


FIX = HERE / "fixtures" / "rss"


class LongestNameTests(unittest.TestCase):
    FIRST = bill("hr", 4405, "Epstein Files Transparency Act")
    SECOND = bill("hr", 185, "Epstein Files Transparency Act II")
    HEADLINE = "Reporter who broke the Epstein story discusses the Epstein Files Transparency Act II"

    def test_a_shorter_title_inside_a_longer_one_does_not_count(self):
        self.assertEqual(found(self.HEADLINE, self.FIRST, self.SECOND), ["hr185"])

    def test_the_shorter_title_counts_when_it_also_appears_on_its_own(self):
        headline = "Epstein Files Transparency Act II would tighten the Epstein Files Transparency Act"
        self.assertEqual(found(headline, self.FIRST, self.SECOND), ["hr185", "hr4405"])

    def test_a_longer_title_too_shared_to_count_still_hides_the_shorter(self):
        shared = [bill("hr", n, "Epstein Files Transparency Act II") for n in (185, 186, 187)]
        self.assertEqual(found(self.HEADLINE, self.FIRST, *shared), [])

    def test_a_nickname_inside_a_longer_title_does_not_count(self):
        matcher = pb.Matcher([bill("hr", 1111, "Farm Bill Extension Act"), bill("hr", 9, "Farm Act")], {"hr9": ["farm bill"]})
        self.assertEqual(matcher.match("Farm Bill Extension Act passes"), {"hr1111"})


class RecentVoteTests(unittest.TestCase):
    """A same-named bill with a floor vote in the past two weeks gets the headlines too."""
    TITLE = "National Defense Authorization Act for Fiscal Year 2027"
    CLOTURE = "Cloture on the motion to proceed to the measure not invoked in Senate by Yea-Nay Vote. 52 - 45."

    def match(self, headline, action=CLOTURE, day="2026-12-20"):
        house = bill("hr", 8800, self.TITLE)
        senate = dict(bill("s", 4784, self.TITLE), action=action, actionDate=day)
        other = bill("s", 2222, self.TITLE)  # three share the title, so it alone counts for none
        matcher = pb.Matcher([house, senate, other], {"hr8800": ["defense bill"]}, date(2026, 12, 25))
        return sorted(matcher.match(headline))

    def test_the_record_of_s_4784_on_dec_24_is_a_floor_vote(self):
        action = ("Motion by Senator Thune to reconsider the vote (Record Vote No. 195) by which cloture was not invoked "
                  "on the motion to proceed to the measure agreed to in Senate by Voice Vote.")
        self.assertEqual(self.match("Senate wraps up votes for the year, leaving defense bill behind", action),
                         ["hr8800", "s4784"])

    def test_it_gets_the_nickname_headlines(self):
        self.assertEqual(self.match("Senate leaves defense bill behind"), ["hr8800", "s4784"])

    def test_a_vote_two_weeks_old_counts_and_an_older_one_does_not(self):
        self.assertEqual(self.match("defense bill stalls", day="2026-12-11"), ["hr8800", "s4784"])
        self.assertEqual(self.match("defense bill stalls", day="2026-12-10"), ["hr8800"])

    def test_a_committee_vote_is_not_a_floor_vote(self):
        action = "Ordered to be Reported (Amended) by the Yeas and Nays: 44 - 12."
        self.assertEqual(self.match("defense bill stalls", action), ["hr8800"])

    def test_a_committee_that_refuses_to_report_is_not_a_floor_vote(self):
        action = "Motion to Report Measure Defeated by the Yeas and Nays: 21 - 28."
        self.assertEqual(self.match("defense bill stalls", action), ["hr8800"])

    def test_a_stored_headline_stays_after_the_vote_has_aged_out(self):
        house = bill("hr", 8800, self.TITLE)
        senate = bill("s", 4784, self.TITLE)  # no recent action
        matcher = pb.Matcher([house, senate], {"hr8800": ["defense bill"]}, date(2027, 1, 20))
        self.assertEqual(matcher.match("defense bill stalls", stored=True), {"hr8800", "s4784"})

    def test_paperwork_that_follows_passage_counts_as_a_floor_vote(self):
        for action in ("Received in the House.", "Message on Senate action sent to the House.", "Held at the desk.",
                       "Motion to reconsider laid on the table Agreed to without objection."):
            self.assertEqual(self.match("defense bill stalls", action), ["hr8800", "s4784"])

    def test_a_referral_is_not_a_floor_vote(self):
        action = "Read twice and referred to the Committee on Armed Services."
        self.assertEqual(self.match("defense bill stalls", action), ["hr8800"])

    def test_a_bill_number_names_only_that_bill(self):
        self.assertEqual(self.match("H.R. 8800 stalls"), ["hr8800"])


class ParseFeedTests(unittest.TestCase):
    TODAY = __import__("datetime").date(2026, 12, 19)

    def parse(self, name):
        return pb.parse_feed((FIX / name).read_bytes(), self.TODAY)

    def test_rss_items_titles_and_dates(self):
        items = self.parse("sample_rss.xml")
        self.assertEqual({k: items[0][k] for k in ("title", "source", "date")},
                         {"title": "Senate passes Save Our Sequoias Act", "source": None, "date": "2026-12-18"})
        self.assertEqual(items[1]["title"], "House votes on H.R. 4103 again")  # whitespace collapsed
        self.assertEqual(items[1]["date"], "2026-12-17")

    def test_old_items_are_skipped(self):
        titles = [i["title"] for i in self.parse("sample_rss.xml")]
        self.assertNotIn("Old story about nothing", titles)
        self.assertEqual(len(titles), 3)  # old and blank-title items are gone

    def test_missing_or_garbage_date_is_today(self):
        items = self.parse("sample_rss.xml")
        self.assertEqual([i for i in items if i["title"] == "Undated story"][0]["date"], "2026-12-19")
        garbage = b"<rss><channel><item><title>X story</title><pubDate>not a date</pubDate></item></channel></rss>"
        self.assertEqual(pb.parse_feed(garbage, self.TODAY)[0]["date"], "2026-12-19")

    def test_atom_entries(self):
        items = self.parse("sample_atom.xml")
        self.assertEqual([(i["title"], i["date"]) for i in items],
                         [("Committee advances Save Our Sequoias Act", "2026-12-18"), ("Atom entry with a published date", "2026-12-15")])

    def test_google_news_source_is_stripped_from_title(self):
        items = self.parse("sample_google_news.xml")
        self.assertEqual({k: items[0][k] for k in ("title", "source", "date")},
                         {"title": "Senate passes farm bill", "source": "Reuters", "date": "2026-12-18"})
        self.assertEqual(items[1]["source"], None)

    def test_bad_xml_raises_value_error(self):
        with self.assertRaises(ValueError):
            pb.parse_feed(b"<rss><channel>", self.TODAY)

    def test_norm_ignores_case_and_punctuation(self):
        self.assertEqual(pb.norm("Senate Passes Farm Bill!"), "senatepassesfarmbill")


SEQ = {"congress": 119, "type": "hr", "number": 4103, "title": "Save Our Sequoias Act of 2026"}
FARM = {"congress": 119, "type": "s", "number": 777, "title": "Bipartisan Farm Act of 2026"}
ONE = {"congress": 119, "type": "hr", "number": 1, "title": "One Big Beautiful Bill Act"}
TODAY = date(2026, 12, 19)


def item(title, source=None, day="2026-12-18"):
    return {"title": title, "source": source, "date": day}


class HitsTests(unittest.TestCase):
    def test_title_and_number_match(self):
        items = [item("Senate passes Save Our Sequoias Act"), item("H.R. 4103 explained"), item("U.S. 4103 road closed"), item("Unrelated story")]
        hits = pb.hits_from(items, "Roll Call", pb.Matcher([SEQ]))
        self.assertEqual([h["title"] for h in hits], ["Senate passes Save Our Sequoias Act", "H.R. 4103 explained"])
        self.assertEqual(hits[0], {"bill": "hr4103", "title": "Senate passes Save Our Sequoias Act", "source": "Roll Call", "date": "2026-12-18"})

    def test_low_number_alone_does_not_match(self):
        self.assertEqual(pb.hits_from([item("H.R. 1 vote today")], "Roll Call", pb.Matcher([ONE])), [])

    def test_item_source_overrides_feed_name(self):
        hits = pb.hits_from([item("Senate passes Save Our Sequoias Act", source="Reuters")], "Google News", pb.Matcher([SEQ]))
        self.assertEqual(hits[0]["source"], "Reuters")

    def test_one_item_can_hit_two_bills(self):
        hits = pb.hits_from([item("Save Our Sequoias Act and Bipartisan Farm Act head to the floor")], "The Hill", pb.Matcher([SEQ, FARM]))
        self.assertEqual(sorted(h["bill"] for h in hits), ["hr4103", "s777"])


def hit(bill, title, source="Roll Call", day="2026-12-18"):
    return {"bill": bill, "title": title, "source": source, "date": day}


class LibraryTests(unittest.TestCase):
    def test_adds_new_hits(self):
        lib = pb.update_library([], [hit("hr4103", "Story A")], {"hr4103"}, TODAY)
        self.assertEqual(lib, [hit("hr4103", "Story A")])

    def test_same_title_from_two_sources_counts_once(self):
        lib = pb.update_library([hit("hr4103", "Senate passes it!")], [hit("hr4103", "senate passes it", source="Reuters")], {"hr4103"}, TODAY)
        self.assertEqual(len(lib), 1)
        self.assertEqual(lib[0]["source"], "Roll Call")  # the first one stays

    def test_same_title_for_two_bills_is_two_hits(self):
        lib = pb.update_library([], [hit("hr4103", "Both bills"), hit("s777", "Both bills")], {"hr4103", "s777"}, TODAY)
        self.assertEqual(len(lib), 2)

    def test_drops_hits_older_than_seven_days(self):
        old = hit("hr4103", "Eight days", day="2026-12-11")
        edge = hit("hr4103", "Seven days", day="2026-12-12")
        self.assertEqual(pb.update_library([old, edge], [], {"hr4103"}, TODAY), [edge])

    def test_drops_hits_for_bills_not_listed(self):
        lib = pb.update_library([hit("hr999", "Gone bill"), hit("hr4103", "Kept")], [], {"hr4103"}, TODAY)
        self.assertEqual([h["bill"] for h in lib], ["hr4103"])

    def test_only_bills_with_headlines_are_counted(self):
        self.assertEqual(pb.counts_from([hit("hr4103", "A"), hit("hr4103", "B")]), {"hr4103": 2})


def rss(*titles, source=None, when=None):
    when = when or datetime.now(timezone.utc)
    stamp = email.utils.format_datetime(when)
    src = '<source url="https://x.example">%s</source>' % source if source else ""
    body = "".join("<item><title>%s</title><pubDate>%s</pubDate>%s</item>" % (t, stamp, src) for t in titles)
    return ("<rss><channel>%s</channel></rss>" % body).encode()


def write_list(folder, *bills):
    """The list of every bill, as scripts/update_index.py publishes it."""
    (folder / "index.json").write_text(json.dumps({"congress": 119, "fields": ui.FIELDS, "bills": [
        [b["type"], b["number"], b["title"], "2026-12-18", "text", "committee"] for b in bills]}))


class MainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = (pb.OUT, pb.LIBRARY, pb.FEEDS, pb.time.sleep, pb.today_eastern)
        pb.today_eastern = lambda: datetime.now(timezone.utc).date()
        pb.OUT, pb.LIBRARY, pb.FEEDS = (self.tmp / n for n in ("buzz.js", "headlines.json", "feeds.json"))
        pb.FEEDS.write_text(json.dumps({"feeds": [{"name": "Roll Call", "url": "https://a.example/rss"},
                                                  {"name": "Reuters", "url": "https://b.example/rss"},
                                                  {"name": "The Hill", "url": "https://c.example/rss"}]}))
        self.feeds = self.tmp / "xml"
        names = mock.patch.object(pb, "NAMES", self.tmp / "names.json")
        names.start()
        self.addCleanup(names.stop)
        self.feeds.mkdir()
        write_list(self.feeds, SEQ, FARM)
        patch = mock.patch.object(pb, "current_congress", lambda day: 119)
        patch.start()
        self.addCleanup(patch.stop)
        pb.time.sleep = lambda s: None

    def tearDown(self):
        pb.OUT, pb.LIBRARY, pb.FEEDS, pb.time.sleep, pb.today_eastern = self.saved

    def put(self, name, data):
        (self.feeds / (name + ".xml")).write_bytes(data)

    def run_main(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = pb.main(["--offline", str(self.feeds)])
        return code, out.getvalue()

    def counts(self):
        return json.loads(pb.OUT.read_text()[len(pb.PREFIX):].rsplit(";", 1)[0])["counts"]

    def test_counts_written_from_feeds(self):
        self.put("roll_call", rss("Senate passes Save Our Sequoias Act", "H.R. 4103 explained"))
        self.put("the_hill", rss("Bipartisan Farm Act stalls"))
        self.put("reuters", rss("Nothing relevant here"))
        code, log = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(self.counts(), {"hr4103": 2, "s777": 1})
        self.assertEqual(len(json.loads(pb.LIBRARY.read_text())["hits"]), 3)
        self.assertIn("Roll Call: ok, 2 item(s), 2 match(es)", log)
        app = json.loads((self.tmp / "app_buzz.json").read_text())
        self.assertEqual(sorted(app), ["checkedAt", "counts"])
        self.assertEqual(app["counts"], {"hr4103": 2, "s777": 1})
        first = (self.tmp / "app_buzz.json").read_text()
        self.run_main()
        self.assertEqual((self.tmp / "app_buzz.json").read_text(), first)

    def test_headlines_are_published_with_their_links(self):
        self.put("the_hill", b"<rss><channel><item><title>Bipartisan Farm Act stalls</title>"
                             b"<link>https://news.example/farm</link></item></channel></rss>")
        self.assertEqual(self.run_main()[0], 0)
        published = json.loads(pb.OUT.with_suffix(".json").read_text())["headlines"]
        self.assertEqual([(h["url"], h["source"]) for h in published["s777"]], [("https://news.example/farm", "The Hill")])

    def test_one_feed_missing_others_stand_exit_0(self):
        self.put("roll_call", rss("Senate passes Save Our Sequoias Act"))
        code, log = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("Reuters: FAILED", log)
        self.assertEqual(self.counts(), {"hr4103": 1})

    def test_all_feeds_missing_exit_1_and_nothing_written(self):
        code, log = self.run_main()
        self.assertEqual(code, 1)
        self.assertFalse(pb.OUT.exists())
        self.assertFalse(pb.LIBRARY.exists())

    def test_later_run_keeps_earlier_hits_and_unchanged_run_rewrites_nothing(self):
        self.put("roll_call", rss("Senate passes Save Our Sequoias Act"))
        self.run_main()
        self.put("roll_call", rss("Save Our Sequoias Act hearing set"))
        self.run_main()
        self.assertEqual(self.counts(), {"hr4103": 2})
        before = (pb.OUT.read_text(), pb.LIBRARY.read_text())
        code, log = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual((pb.OUT.read_text(), pb.LIBRARY.read_text()), before)

    def test_stored_headlines_are_held_to_todays_rules(self):
        kept = hit("hr4103", "Senate passes Save Our Sequoias Act", day=pb.today_eastern().isoformat())
        gone = dict(kept, title="Sequoia visitors up this year")
        pb.LIBRARY.write_text(json.dumps({"hits": [kept, gone]}))
        self.put("roll_call", rss("Nothing relevant here"))
        self.run_main()
        self.assertEqual(self.counts(), {"hr4103": 1})

    def test_corrupt_library_starts_empty(self):
        pb.LIBRARY.write_text("{nope")
        self.put("roll_call", rss("Senate passes Save Our Sequoias Act"))
        code, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(pb.LIBRARY.read_text())["hits"]), 1)

    def test_missing_feeds_file_exit_1_with_message(self):
        pb.FEEDS.unlink()
        code, log = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("feeds", log.lower())

    def test_syndicated_copy_counts_once(self):
        self.put("reuters", rss("Senate passes Save Our Sequoias Act - Reuters", source="Reuters"))
        self.put("roll_call", rss("Senate passes Save Our Sequoias Act"))
        self.run_main()
        self.assertEqual(self.counts()["hr4103"], 1)



def linked_hit(title, source="The Hill", day="2026-12-18", bill="s777", url="https://news.example/a", **extra):
    return {"bill": bill, "title": title, "source": source, "date": day, **({"url": url} if url else {}), **extra}


class AppCountTests(unittest.TestCase):
    """data/app_buzz.json: what the iPhone app ranks by. No headlines, and nothing counted from Google News alone."""
    GOOGLE = "https://news.google.com/rss/articles/x"

    def hit(self, title, url=None, bill="hr1"):
        return {"bill": bill, "title": title, "source": "x", "date": "2026-12-20", **({"url": url} if url else {})}

    def test_google_news_hits_do_not_count(self):
        library = [self.hit("one", self.GOOGLE), self.hit("two", "https://a.example/2"), self.hit("three", self.GOOGLE, "s2")]
        self.assertEqual(pb.app_counts_from(library), {"hr1": 1})

    def test_a_story_first_saved_without_a_link_still_counts_after_google_links_it(self):
        day = pb.date(2026, 12, 20)
        library = pb.update_library([self.hit("Same story")], [self.hit("Same story", self.GOOGLE)], {"hr1"}, day)
        self.assertEqual(pb.app_counts_from(library), {"hr1": 1})

    def test_a_story_another_outlet_also_carried_counts(self):
        day = pb.date(2026, 12, 20)
        for first, second in ((self.GOOGLE, "https://a.example/1"), ("https://a.example/1", self.GOOGLE)):
            library = pb.update_library([self.hit("Same story", first)], [self.hit("Same story", second)], {"hr1"}, day)
            self.assertEqual(pb.app_counts_from(library), {"hr1": 1})
        self.assertEqual(pb.app_counts_from(pb.update_library([], [self.hit("Same story", self.GOOGLE)] * 2, {"hr1"}, day)), {})


class HeadlineTests(unittest.TestCase):
    TODAY = date(2026, 12, 19)

    def parse(self, item_xml):
        return pb.parse_feed(("<rss><channel><item>%s</item></channel></rss>" % item_xml).encode(), self.TODAY)[0]

    def test_an_rss_items_link_and_time_are_kept(self):
        got = self.parse("<title>X story</title><link> https://news.example/x </link>"
                         "<pubDate>Fri, 18 Dec 2026 15:30:00 -0500</pubDate>")
        self.assertEqual((got["url"], got["at"], got["date"]),
                         ("https://news.example/x", "2026-12-18T20:30:00Z", "2026-12-18"))

    def test_an_atom_entrys_link_is_its_href_and_not_the_feed_itself(self):
        atom = (b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>X story</title>'
                b'<link rel="self" href="https://news.example/feed"/>'
                b'<link rel="alternate" href="https://news.example/x"/></entry></feed>')
        self.assertEqual(pb.parse_feed(atom, self.TODAY)[0]["url"], "https://news.example/x")

    def test_only_web_addresses_are_links(self):
        self.assertNotIn("url", self.parse("<title>X story</title><link>javascript:alert(1)</link>"))

    def test_a_hit_carries_the_link(self):
        items = [dict(item("Bipartisan Farm Act stalls"), url="https://news.example/f", at="2026-12-18T01:00:00Z")]
        self.assertEqual(pb.hits_from(items, "The Hill", pb.Matcher([FARM]))[0]["url"], "https://news.example/f")

    def test_a_link_is_filled_in_on_a_headline_saved_without_one(self):
        out = pb.update_library([linked_hit("A headline", url=None)], [linked_hit("A headline")], {"s777"}, self.TODAY)
        self.assertEqual([h["url"] for h in out], ["https://news.example/a"])

    def test_another_outlets_linked_copy_takes_its_place(self):
        out = pb.update_library([linked_hit("A headline", url=None)], [linked_hit("A headline", source="CBS")], {"s777"}, self.TODAY)
        self.assertEqual([(h["source"], h["url"]) for h in out], [("CBS", "https://news.example/a")])

    def test_three_newest_from_different_outlets(self):
        library = [linked_hit("Old", source="A", day="2026-12-14"), linked_hit("Morning", source="B", at="2026-12-18T08:00:00Z"),
                   linked_hit("Evening", source="B", at="2026-12-18T20:00:00Z"), linked_hit("Noon", source="C", at="2026-12-18T12:00:00Z"),
                   linked_hit("Fourth", source="D", day="2026-12-15"), linked_hit("No link", source="E", day="2026-12-19", url=None),
                   linked_hit("Other bill", bill="hr4103", source="A")]
        got = pb.headlines_from(library)
        self.assertEqual([(h["title"], h["source"]) for h in got["s777"]], [("Evening", "B"), ("Noon", "C"), ("Fourth", "D")])
        self.assertEqual(got["s777"][0], {"title": "Evening", "url": "https://news.example/a", "source": "B", "date": "2026-12-18"})
        self.assertEqual([h["title"] for h in got["hr4103"]], ["Other bill"])

    def test_a_bill_with_no_linked_headline_is_left_out(self):
        self.assertEqual(pb.headlines_from([linked_hit("No link", url=None)]), {})


class FeedsFileTests(unittest.TestCase):
    def test_real_feeds_file_is_valid(self):
        feeds = json.loads((HERE.parent / "data" / "feeds.json").read_text())["feeds"]
        names = [f["name"] for f in feeds]
        self.assertGreaterEqual(len(feeds), 8)
        self.assertEqual(len(names), len(set(names)))
        self.assertTrue(all(f["name"] and f["url"].startswith("https://") for f in feeds))
        self.assertIn("Associated Press", names)
        self.assertIn("Reuters", names)


class FixPassTests(unittest.TestCase):
    def test_dropped_connection_mid_download_is_a_feed_error_not_a_crash(self):
        import http.client
        import urllib.request

        class Resp:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def read(s): raise http.client.IncompleteRead(b"partial")
        real = urllib.request.urlopen
        urllib.request.urlopen = lambda req, timeout=0: Resp()
        self.addCleanup(setattr, urllib.request, "urlopen", real)
        with self.assertRaises(pb.FeedError):
            pb.fetch_feed({"name": "X", "url": "https://x.example/rss"}, None)

    def test_media_title_does_not_replace_the_headline(self):
        xml = (b'<rss xmlns:media="http://search.yahoo.com/mrss/"><channel><item><title>Real headline</title>'
               b'<media:title>Photo caption</media:title><pubDate>Fri, 18 Dec 2026 14:00:00 GMT</pubDate></item></channel></rss>')
        self.assertEqual(pb.parse_feed(xml, date(2026, 12, 19))[0]["title"], "Real headline")

    def test_first_title_wins_and_rdf_items_still_parse(self):
        xml = (b'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/">'
               b'<item><title>First</title><title>Second</title></item></rdf:RDF>')
        self.assertEqual([i["title"] for i in pb.parse_feed(xml, date(2026, 12, 19))], ["First"])


class EfficiencyTests(unittest.TestCase):
    def test_a_headline_is_looked_up_not_compared_with_every_bill(self):
        matcher = pb.Matcher([{"type": "hr", "number": 1000 + n, "title": "Act number %d of many" % n} for n in range(20000)])
        began = time.perf_counter()
        for n in range(2000):
            matcher.match("Senate passes an unrelated story about number %d and H.R. 1005" % n)
        self.assertLess(time.perf_counter() - began, 1.0)


if __name__ == "__main__":
    unittest.main()
