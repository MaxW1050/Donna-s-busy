#!/usr/bin/env python3
"""Refresh data/buzz.js: how much news coverage each tracked bill got in the past 7 days.

Reads the RSS/Atom feeds listed in data/feeds.json (news sites, including the AP and Reuters wires). Each run
downloads every feed once, matches the headlines against every bill in Congress (the list on the bill-index branch,
scripts/update_index.py), and adds the matches to data/headlines.json, a rolling 7-day library. A bill's buzz is how
many distinct headlines it has there.
  1. Keyword match: a headline only counts if it contains the bill's short title as whole words, a nickname
     (scripts/name_bills.py), or its bill number. Where one name lies inside a longer one in the headline, only the
     longer counts. A same-named bill with a floor vote in the past VOTE_DAYS days is counted along with the one named.
     A title that more than two bills share (more than a bill and its companion) counts for none of them. Numbers
     below 100 (like "H.R. 1") are too ambiguous and never count on their own.
  2. De-duplicate: the same headline for the same bill counts once, whichever outlet carried it
     (Google News style " - Reuters" endings are stripped first).
Feeds only show recent items, so a count builds up from the day a headline is first seen.

Writes data/buzz.js (window.BUZZ = {...}) with a count per bill id that has any, and up to HEADLINES linked headlines
for it, newest first, from different outlets. Both data files are rewritten only when they change.
One request per feed, 2 seconds apart. A feed that fails is skipped and named in the log; the run exits with an error
(so GitHub shows it as failed) only if no feed could be read.

Usage:
  python3 scripts/poll_buzz.py                 # live
  python3 scripts/poll_buzz.py --offline DIR   # read DIR/index.json and DIR/<feed name, underscores>.xml
"""
import email.utils
import http.client
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import update_index  # noqa: E402
from update_bills import TYPES, current_congress, entry_id, list_rows  # noqa: E402
from datafiles import mirror_json, read_js  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FEEDS = ROOT / "data" / "feeds.json"
NAMES = ROOT / "data" / "names.json"
LIBRARY = ROOT / "data" / "headlines.json"
OUT = ROOT / "data" / "buzz.js"
PREFIX = "window.BUZZ = "
UA = "bill-tracker-buzz-poller"
TIMEOUT = 20  # seconds per feed request
PAUSE = 2  # seconds between feed requests
WINDOW = "7d"
FEED_NAMESPACES = ("", "http://www.w3.org/2005/Atom", "http://purl.org/rss/1.0/")  # RSS 2.0, Atom, RSS 1.0
FEED_DAYS = 7  # headlines older than this are ignored and dropped from the library
MIN_NUMBER = 100  # "H.R. 1" matches too much unrelated text, so low numbers need a title match
SHARED_MAX = 2  # bills that may share a title and still count: a bill and its companion
HEADLINES = 3  # linked headlines published for each bill
VOTE_DAYS = 14  # how recent a floor vote must be for a same-named bill to get the headlines too
# a latest action that is a floor vote, or the paperwork that follows passage and replaces it; committee votes use
# some of the same words
FLOOR_VOTE = re.compile(r"Yea-Nay|Yeas and Nays|Record Vote|Roll (?:no\.|Call)|[Rr]ecorded [Vv]ote|[Vv]oice [Vv]ote"
                        r"|[Cc]loture\b.*\binvoked|^(?:Passed|Failed of passage|Received in the (?:House|Senate)|Held at the desk"
                        r"|Motion to reconsider laid on the table|Message on (?:House|Senate) action)")
COMMITTEE = re.compile(r"Ordered to be|Motion to Report|Committee|Subcommittee|Forwarded")


def today_eastern():
    """Today in Washington, so a Congress ends at the same moment for this poller as for the live one."""
    return datetime.now(ZoneInfo("America/New_York")).date()


class FeedError(Exception):
    """One feed could not be read. The others carry on."""


def short_title(title):
    """'Save Our Sequoias Act of 2026' -> 'Save Our Sequoias Act'."""
    return re.sub(r"\s+of\s+(?:fiscal year\s+)?\d{4}$", "", title or "", flags=re.I).strip()


def words(text):
    return tuple(re.findall(r"\w+", text.lower()))


def norm(title):
    """A headline reduced to lower-case letters and digits, so copies that differ in punctuation or case compare equal."""
    return re.sub(r"\W+", "", title.lower())


def _feed_time(text):
    """An RSS (RFC 822) or Atom (ISO 8601) timestamp, in UTC when it names a zone; None if missing or unreadable."""
    text = (text or "").strip()
    try:
        when = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        try:
            when = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    return when.astimezone(timezone.utc) if when.tzinfo else when


def parse_feed(xml, today):
    """[{"title", "source", "date"}, plus "url" and "at" (the time) where the feed gives them] for the items of an RSS 2.0 or Atom feed from the last FEED_DAYS days.

    A Google News style <source> element names the outlet, and a trailing " - <outlet>" is stripped from the title.
    Raises ValueError if the XML does not parse."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        raise ValueError("not valid XML: %s" % e)
    items = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        field = {}
        for c in node:  # only the feed's own tags (not media:title, dc:title ...), and the first of each wins
            ns, _, local = c.tag.rpartition("}")
            if ns.lstrip("{") not in FEED_NAMESPACES:
                continue
            if local == "link":  # Atom puts it in href, and also links to the feed itself
                url = (c.get("href") or c.text or "").strip()
                if c.get("rel", "alternate") == "alternate" and re.match(r"https?://", url):
                    field.setdefault(local, url)
            else:
                field.setdefault(local, c.text or "")
        title = re.sub(r"\s+", " ", field.get("title", "")).strip()
        source = field.get("source", "").strip() or None
        if source and title.endswith(" - " + source):
            title = title[: -len(" - " + source)].rstrip()
        if not title:
            continue
        when = _feed_time(field.get("pubDate") or field.get("updated") or field.get("published"))
        day = when.date() if when else today
        if (today - day).days > FEED_DAYS:
            continue
        item = {"title": title, "source": source, "date": day.isoformat()}
        if "link" in field:
            item["url"] = field["link"]
        if when:
            item["at"] = when.strftime("%Y-%m-%dT%H:%M:%SZ")
        items.append(item)
    return items


# "H.R. 11270", never the "S. 100" inside "U.S. 100"
LABELS = {label: btype for btype, (label, _slug, _chamber) in TYPES.items()}
NUMBERED = re.compile(r"(?<![\w.])(%s) (\d+)(?!\d)" % "|".join(map(re.escape, sorted(LABELS, key=len, reverse=True))))


class Matcher:
    """Finds the bills a headline names among all of them, built once: a headline is looked up, not compared with each bill."""

    def __init__(self, bills, nicknames=None, today=None):
        titles, nicknames, called = {}, nicknames or {}, {}
        self.numbers = {}
        self.title_of, self.voted, self.titled = {}, {}, {}  # id -> title words, title words -> ids (with a recent vote; all)
        since = ((today or today_eastern()) - timedelta(days=VOTE_DAYS)).isoformat()
        for b in bills:
            bid = entry_id(b)
            if b["number"] >= MIN_NUMBER:
                self.numbers[(b["type"], b["number"])] = bid
            name = self.title_of[bid] = words(short_title(b.get("title")))
            self.titled.setdefault(name, set()).add(bid)
            action = b.get("action", "")
            if b.get("actionDate", "") >= since and FLOOR_VOTE.search(action) and not COMMITTEE.match(action):
                self.voted.setdefault(name, set()).add(bid)
            if len(name) > 1 and len(" ".join(name)) >= 8:
                titles.setdefault(name, set()).add(bid)
            for name in nicknames.get(bid, ()):
                # "farm bill" is also the farm act, law and veto. A name ending "act" is a cut-down title and counts
                # only as written: "chip act" is not every "chip bill".
                said = words(name)
                kinds = ("bill", "act", "law", "veto") if said[-1] == "bill" else said[-1:]
                for kind in kinds:
                    called.setdefault(said[:-1] + (kind,), set()).add(bid)
        self.starting = {}  # first word -> [(the name's words, ids)]
        # a title too many bills share counts for none, but still hides a shorter name inside it
        shared = [(n, ids if len(ids) <= SHARED_MAX else set()) for n, ids in titles.items()]
        for name, ids in shared + list(called.items()):  # nicknames were shared out by name_bills.py
            self.starting.setdefault(name[0], []).append((name, ids))

    def match(self, headline, stored=False):
        """The ids the headline counts for. A stored one may have been credited for a vote that has since aged out, so
        it stays with any same-titled bill."""
        said = words(headline)
        spans = []  # (start, end, ids) of every name in the headline
        for i, word in enumerate(said):
            for name, ids in self.starting.get(word, ()):
                if said[i:i + len(name)] == name:
                    spans.append((i, i + len(name), ids))
        named = set()
        for start, end, ids in spans:
            if not any(a <= start and end <= b and b - a > end - start for a, b, _ in spans):
                named |= ids
        siblings = self.titled if stored else self.voted
        for bid in list(named):
            named |= siblings.get(self.title_of.get(bid), set())
        numbered = {self.numbers.get((LABELS[label], int(number))) for label, number in NUMBERED.findall(headline)}
        return named | (numbered - {None})


def nicknames(today):
    """{id: [names]} from scripts/name_bills.py, for this Congress only."""
    try:
        saved = json.loads(NAMES.read_text())
    except (OSError, ValueError):
        return {}
    return {bid: e["names"] for bid, e in saved["bills"].items()} if saved.get("congress") == current_congress(today) else {}


def read_buzz():
    """The payload currently in data/buzz.js, or {} if it is missing or unreadable."""
    return read_js(OUT, PREFIX) or {}


def hits_from(items, feed_name, matcher):
    """Library entries for the items that name a bill: {"bill", "title", "source", "date"}, with "url" and "at" when
    the item has them. One item can name several."""
    return [{"bill": bid, "title": it["title"], "source": it["source"] or feed_name, "date": it["date"],
             **{k: it[k] for k in ("url", "at") if k in it}}
            for it in items for bid in sorted(matcher.match(it["title"]))]


def update_library(library, hits, ids, today):
    """The library plus the new hits, minus duplicates (same bill and headline), old hits and hits for bills not listed."""
    cutoff = (today - timedelta(days=FEED_DAYS)).isoformat()
    seen, out = {}, []
    for h in list(library) + list(hits):
        key = (h["bill"], norm(h["title"]))
        if h["bill"] not in ids or h["date"] < cutoff:
            continue
        kept = seen.get(key)
        # only while every copy seen came through Google News is a story left out of the app's counts
        only = _google_only(h) and (kept is None or _google_only(out[kept]))
        if kept is None:
            seen[key] = len(out)
            out.append(h)
        # saved without a link (from before there were any, say): a linked copy takes its place
        elif "url" not in out[kept] and "url" in h:
            out[kept] = {**h, "date": out[kept]["date"]}
        where = seen[key]
        if only != _google_only(out[where]):
            out[where] = {**out[where], "google_only": only}
    return sorted(out, key=lambda h: (h["date"], h["bill"], h["title"]), reverse=True)


def counts_from(library):
    return dict(Counter(h["bill"] for h in library))


def _google_only(hit):
    return hit.get("google_only", hit.get("url", "").startswith("https://news.google.com/"))


def app_counts_from(library):
    """The counts the iPhone app ranks by: without the headlines only Google News carried."""
    return counts_from([h for h in library if not _google_only(h)])


def write_app_counts(library):
    """data/app_buzz.json, beside buzz.js: counts and no headlines, rewritten only when the counts change."""
    out, counts = OUT.with_name("app_buzz.json"), app_counts_from(library)
    try:
        if json.loads(out.read_text())["counts"] == counts:
            return
    except (OSError, ValueError, KeyError, TypeError):
        pass
    checked = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out.write_text(json.dumps({"checkedAt": checked, "counts": counts}, indent=1, sort_keys=True) + "\n")


def headlines_from(library):
    """{bill: [{"title", "url", "source", "date"}]}: its newest linked headlines, at most HEADLINES, one per outlet."""
    out, outlets = {}, set()
    for h in sorted(library, key=lambda h: h.get("at") or h["date"], reverse=True):
        bid = h["bill"]
        if "url" in h and (bid, h["source"]) not in outlets and len(out.get(bid, ())) < HEADLINES:
            outlets.add((bid, h["source"]))
            out.setdefault(bid, []).append({k: h[k] for k in ("title", "url", "source", "date")})
    return out


def every_bill(offline, today):
    """Every bill of the sitting Congress, or None before there is a list. A bill whose Congress ended collects nothing."""
    listed = json.loads((Path(offline) / "index.json").read_text()) if offline else update_index.read_published("origin")
    if listed is None:
        return None
    return list_rows(listed) if listed["congress"] == current_congress(today) else []


def fetch_feed(feed, offline):
    if offline:
        p = Path(offline) / (re.sub(r"\W+", "_", feed["name"].lower()).strip("_") + ".xml")
        if not p.exists():
            raise FeedError("no file %s" % p.name)
        return p.read_bytes()
    req = urllib.request.Request(feed["url"], headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise FeedError("HTTP %s" % e.code)
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as e:  # e.g. IncompleteRead
        raise FeedError(str(e) or type(e).__name__)


def read_library():
    try:
        return json.loads(LIBRARY.read_text())["hits"]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def main(argv):
    code = run(argv)
    mirror_json(OUT, PREFIX)  # the app's JSON copy, caught up even when nothing changed
    return code


def run(argv):
    offline = argv[argv.index("--offline") + 1] if "--offline" in argv else None
    try:
        feeds = json.loads(FEEDS.read_text())["feeds"]
    except (OSError, ValueError, KeyError) as e:
        print("Cannot read the feeds list %s: %s" % (FEEDS, e))
        return 1
    today = today_eastern()
    try:
        bills = every_bill(offline, today)
    except (subprocess.CalledProcessError, OSError, ValueError) as e:
        print("Cannot read the list of bills (%s), no changes made." % type(e).__name__)
        return 1
    if bills is None:
        print("No list of bills yet, no changes made.")
        return 0
    library = read_library()
    matcher = Matcher(bills, nicknames(today), today)
    new_hits, readable = [], 0
    for i, feed in enumerate(feeds):
        if i and not offline:
            time.sleep(PAUSE)
        try:
            items = parse_feed(fetch_feed(feed, offline), today)
        except (FeedError, ValueError) as e:
            print("%s: FAILED (%s)" % (feed["name"], e))
            continue
        hits = hits_from(items, feed["name"], matcher)
        new_hits += hits
        readable += 1
        print("%s: ok, %d item(s), %d match(es)" % (feed["name"], len(items), len(hits)))
    if not readable:
        print("No feed could be read, no changes made.")
        return 1  # a run that learned nothing shows red in GitHub instead of passing quietly
    kept = [h for h in library if h["bill"] in matcher.match(h["title"], stored=True)]  # a tightened rule applies to old hits too
    updated = update_library(kept, new_hits, {entry_id(b) for b in bills}, today)
    if updated != library:
        LIBRARY.write_text(json.dumps({"hits": updated}, indent=1, sort_keys=True) + "\n")
    write_app_counts(updated)
    data = {"window": WINDOW, "counts": counts_from(updated), "headlines": headlines_from(updated)}
    old = read_buzz()
    old.pop("checkedAt", None)
    if old == data:
        print("No buzz changes.")
        return 0
    data["checkedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    OUT.write_text(PREFIX + json.dumps(data, indent=2, sort_keys=True) + ";\n")
    print("Wrote", OUT, "for", len(data["counts"]), "bill(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
