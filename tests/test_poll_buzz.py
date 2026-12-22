"""Checks buzz matching against a saved GDELT response (no network needed)."""
import contextlib
import email.utils
import io
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import poll_buzz as pb  # noqa: E402
import update_bills as ub  # noqa: E402  (its OUT is the data/bills.js that pb.read_stages reads)

BILL = {"congress": 119, "type": "s", "number": 4103, "title": "Save Our Sequoias Act"}
ARTICLES = json.loads((HERE / "fixtures" / "buzz" / "gdelt_sequoias.json").read_text())["articles"]


class BuzzTests(unittest.TestCase):
    def test_counts_title_and_number_dedupes_and_drops_noise(self):
        bill = dict(BILL, type="hr")
        # 2 syndicated copies count once, "H.R. 4103" counts, the unrelated hikers headline and H.R. 41030 do not
        day = pb.date(2026, 12, 20)
        items = [{"title": a["title"], "source": None, "date": day.isoformat()} for a in ARTICLES]
        library = pb.update_library([], pb.hits_from(items, "Wire", [bill]), [bill], day)
        self.assertEqual(pb.counts_from(library, [bill])[pb.bill_id(bill)], 2)

    def test_low_numbers_need_a_name(self):
        b = {"type": "hr", "number": 1, "title": "One Big Beautiful Bill Act"}
        self.assertFalse(pb.matches("H.R. 1 vote today", b))
        self.assertTrue(pb.matches("One Big Beautiful Bill Act passes", b))

    def test_alias_matches(self):
        b = {"type": "hr", "number": 4405, "title": "Epstein Files Transparency Act", "aliases": ["Epstein bill"]}
        self.assertTrue(pb.matches("House votes on the Epstein bill", b))

    def test_short_title(self):
        self.assertEqual(pb.short_title("Farm, Food, and National Security Act of 2026"), "Farm, Food, and National Security Act")


FIX = HERE / "fixtures" / "rss"


class ParseFeedTests(unittest.TestCase):
    TODAY = __import__("datetime").date(2026, 12, 19)

    def parse(self, name):
        return pb.parse_feed((FIX / name).read_bytes(), self.TODAY)

    def test_rss_items_titles_and_dates(self):
        items = self.parse("sample_rss.xml")
        self.assertEqual(items[0], {"title": "Senate passes Save Our Sequoias Act", "source": None, "date": "2026-12-18"})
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
        self.assertEqual(items[0], {"title": "Senate passes farm bill", "source": "Reuters", "date": "2026-12-18"})
        self.assertEqual(items[1]["source"], None)

    def test_bad_xml_raises_value_error(self):
        with self.assertRaises(ValueError):
            pb.parse_feed(b"<rss><channel>", self.TODAY)

    def test_norm_ignores_case_and_punctuation(self):
        self.assertEqual(pb.norm("Senate Passes Farm Bill!"), "senatepassesfarmbill")


SEQ = {"congress": 119, "type": "hr", "number": 4103, "title": "Save Our Sequoias Act of 2026", "aliases": ["Sequoia Bill"]}
FARM = {"congress": 119, "type": "s", "number": 777, "title": "Bipartisan Farm Act of 2026"}
ONE = {"congress": 119, "type": "hr", "number": 1, "title": "One Big Beautiful Bill Act"}
TODAY = date(2026, 12, 19)


def item(title, source=None, day="2026-12-18"):
    return {"title": title, "source": source, "date": day}


class HitsTests(unittest.TestCase):
    def test_title_alias_and_number_match(self):
        items = [item("Senate passes Save Our Sequoias Act"), item("Fans love the Sequoia Bill"), item("H.R. 4103 explained"), item("Unrelated story")]
        hits = pb.hits_from(items, "Roll Call", [SEQ])
        self.assertEqual([h["title"] for h in hits], ["Senate passes Save Our Sequoias Act", "Fans love the Sequoia Bill", "H.R. 4103 explained"])
        self.assertEqual(hits[0], {"bill": "hr4103", "title": "Senate passes Save Our Sequoias Act", "source": "Roll Call", "date": "2026-12-18"})

    def test_low_number_alone_does_not_match(self):
        self.assertEqual(pb.hits_from([item("H.R. 1 vote today")], "Roll Call", [ONE]), [])

    def test_item_source_overrides_feed_name(self):
        hits = pb.hits_from([item("Senate passes Save Our Sequoias Act", source="Reuters")], "Google News", [SEQ])
        self.assertEqual(hits[0]["source"], "Reuters")

    def test_one_item_can_hit_two_bills(self):
        hits = pb.hits_from([item("Save Our Sequoias Act and Bipartisan Farm Act head to the floor")], "The Hill", [SEQ, FARM])
        self.assertEqual(sorted(h["bill"] for h in hits), ["hr4103", "s777"])


def hit(bill, title, source="Roll Call", day="2026-12-18"):
    return {"bill": bill, "title": title, "source": source, "date": day}


class LibraryTests(unittest.TestCase):
    def test_adds_new_hits(self):
        lib = pb.update_library([], [hit("hr4103", "Story A")], [SEQ], TODAY)
        self.assertEqual(lib, [hit("hr4103", "Story A")])

    def test_same_title_from_two_sources_counts_once(self):
        lib = pb.update_library([hit("hr4103", "Senate passes it!")], [hit("hr4103", "senate passes it", source="Reuters")], [SEQ], TODAY)
        self.assertEqual(len(lib), 1)
        self.assertEqual(lib[0]["source"], "Roll Call")  # the first one stays

    def test_same_title_for_two_bills_is_two_hits(self):
        lib = pb.update_library([], [hit("hr4103", "Both bills"), hit("s777", "Both bills")], [SEQ, FARM], TODAY)
        self.assertEqual(len(lib), 2)

    def test_drops_hits_older_than_seven_days(self):
        old = hit("hr4103", "Eight days", day="2026-12-11")
        edge = hit("hr4103", "Seven days", day="2026-12-12")
        self.assertEqual(pb.update_library([old, edge], [], [SEQ], TODAY), [edge])

    def test_drops_hits_for_bills_not_on_watchlist(self):
        lib = pb.update_library([hit("hr999", "Gone bill"), hit("hr4103", "Kept")], [], [SEQ], TODAY)
        self.assertEqual([h["bill"] for h in lib], ["hr4103"])

    def test_counts_from_zero_for_quiet_bills(self):
        lib = [hit("hr4103", "A"), hit("hr4103", "B")]
        self.assertEqual(pb.counts_from(lib, [SEQ, FARM]), {"hr4103": 2, "s777": 0})


def rss(*titles, source=None, when=None):
    when = when or datetime.now(timezone.utc)
    stamp = email.utils.format_datetime(when)
    src = '<source url="https://x.example">%s</source>' % source if source else ""
    body = "".join("<item><title>%s</title><pubDate>%s</pubDate>%s</item>" % (t, stamp, src) for t in titles)
    return ("<rss><channel>%s</channel></rss>" % body).encode()


class MainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = (pb.WATCHLIST, pb.OUT, pb.LIBRARY, pb.FEEDS, pb.time.sleep)
        self.addCleanup(setattr, ub, "OUT", ub.OUT)
        ub.OUT = self.tmp / "bills.js"  # no page bills: only the watchlist
        pb.WATCHLIST, pb.OUT, pb.LIBRARY, pb.FEEDS = (self.tmp / n for n in ("watchlist.json", "buzz.js", "headlines.json", "feeds.json"))
        pb.WATCHLIST.write_text(json.dumps({"bills": [SEQ, FARM]}))
        pb.FEEDS.write_text(json.dumps({"feeds": [{"name": "Roll Call", "url": "https://a.example/rss"},
                                                  {"name": "Reuters", "url": "https://b.example/rss"},
                                                  {"name": "The Hill", "url": "https://c.example/rss"}]}))
        self.feeds = self.tmp / "xml"
        self.feeds.mkdir()
        pb.time.sleep = lambda s: None

    def tearDown(self):
        pb.WATCHLIST, pb.OUT, pb.LIBRARY, pb.FEEDS, pb.time.sleep = self.saved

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
        self.put("roll_call", rss("Senate passes Save Our Sequoias Act", "Fans love the Sequoia Bill"))
        self.put("the_hill", rss("Bipartisan Farm Act stalls"))
        self.put("reuters", rss("Nothing relevant here"))
        code, log = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(self.counts(), {"hr4103": 2, "s777": 1})
        self.assertEqual(len(json.loads(pb.LIBRARY.read_text())["hits"]), 3)
        self.assertIn("Roll Call: ok, 2 item(s), 2 match(es)", log)

    def test_one_feed_missing_others_stand_exit_0(self):
        self.put("roll_call", rss("Senate passes Save Our Sequoias Act"))
        code, log = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("Reuters: FAILED", log)
        self.assertEqual(self.counts(), {"hr4103": 1, "s777": 0})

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
        self.assertEqual(self.counts(), {"hr4103": 2, "s777": 0})
        before = (pb.OUT.read_text(), pb.LIBRARY.read_text())
        code, log = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual((pb.OUT.read_text(), pb.LIBRARY.read_text()), before)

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
    def test_bill_number_pattern_is_built_once_per_bill_not_per_headline(self):
        calls = []
        real = pb.label_re
        pb.label_re = lambda label: calls.append(label) or real(label)
        self.addCleanup(setattr, pb, "label_re", real)
        items = [item("Unrelated story number %d" % n) for n in range(50)]
        pb.hits_from(items, "Roll Call", [SEQ, FARM])
        self.assertLessEqual(len(calls), 2)

    def test_matchers_are_built_once_per_run_not_once_per_feed(self):
        tmp = Path(tempfile.mkdtemp())
        saved = (pb.WATCHLIST, pb.OUT, pb.LIBRARY, pb.FEEDS, pb.time.sleep, pb.build_matchers)
        self.addCleanup(setattr, ub, "OUT", ub.OUT)
        ub.OUT = tmp / "bills.js"
        self.addCleanup(lambda: (setattr(pb, "WATCHLIST", saved[0]), setattr(pb, "OUT", saved[1]), setattr(pb, "LIBRARY", saved[2]),
                                 setattr(pb, "FEEDS", saved[3]), setattr(pb.time, "sleep", saved[4]), setattr(pb, "build_matchers", saved[5])))
        pb.WATCHLIST, pb.OUT, pb.LIBRARY, pb.FEEDS = (tmp / n for n in ("w.json", "buzz.js", "h.json", "f.json"))
        pb.WATCHLIST.write_text(json.dumps({"bills": [SEQ, FARM]}))
        pb.FEEDS.write_text(json.dumps({"feeds": [{"name": n, "url": "https://x.example"} for n in ("A", "B", "C")]}))
        for n in ("a", "b", "c"):
            (tmp / (n + ".xml")).write_bytes(rss("Senate passes Save Our Sequoias Act %s" % n))
        pb.time.sleep = lambda s: None
        built = []
        pb.build_matchers = lambda bills: built.append(1) or saved[5](bills)
        with contextlib.redirect_stdout(io.StringIO()):
            pb.main(["--offline", str(tmp)])
        self.assertEqual(len(built), 1)
