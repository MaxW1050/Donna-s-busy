#!/usr/bin/env python3
"""Refresh data/buzz.js: how much news coverage each tracked bill got in the past 7 days.

Reads the RSS/Atom feeds listed in data/feeds.json (about ten news sites, including the AP and Reuters wires).
Each run downloads every feed once, matches the headlines against the bills in data/watchlist.json, and adds the
matches to data/headlines.json, a rolling 7-day library. A bill's buzz is how many distinct headlines it has there.
  1. Keyword match: a headline only counts if it contains the bill's short title, an alias from the watchlist
     ("aliases": ["Epstein files bill"]), or its bill number. Numbers below 100 (like "H.R. 1") are too ambiguous
     and never count on their own.
  2. De-duplicate: the same headline for the same bill counts once, whichever outlet carried it
     (Google News style " - Reuters" endings are stripped first).
Feeds only show recent items, so a bill added to the watchlist builds up its count from that day.

Writes data/buzz.js (window.BUZZ = {...}) with a count per bill id. Both data files are rewritten only when they change.
One request per feed, 2 seconds apart. A feed that fails is skipped and named in the log; the run exits with an error
(so GitHub shows it as failed) only if no feed could be read.

Usage:
  python3 scripts/poll_buzz.py                 # live
  python3 scripts/poll_buzz.py --offline DIR   # read DIR/<feed name, lower-case, underscores>.xml instead of the web
"""
import email.utils
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from update_bills import TYPES, sitting  # noqa: E402
from poll_live import label_re  # noqa: E402
from datafiles import mirror_json, read_js  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WATCHLIST = ROOT / "data" / "watchlist.json"
FEEDS = ROOT / "data" / "feeds.json"
LIBRARY = ROOT / "data" / "headlines.json"
OUT = ROOT / "data" / "buzz.js"
PREFIX = "window.BUZZ = "
UA = "bill-tracker-buzz-poller"
TIMEOUT = 20  # seconds per feed request
PAUSE = 2  # seconds between feed requests
WINDOW = "7d"
FEED_NAMESPACES = ("", "http://www.w3.org/2005/Atom", "http://purl.org/rss/1.0/")  # RSS 2.0, Atom, RSS 1.0
FEED_DAYS = 7  # headlines older than this are ignored and dropped from the library
MIN_NUMBER = 100  # "H.R. 1" matches too much unrelated text, so low numbers need a title or alias match


class FeedError(Exception):
    """One feed could not be read. The others carry on."""


def bill_id(b):
    return "%s%d" % (b["type"], b["number"])


def short_title(title):
    """'Save Our Sequoias Act of 2026' -> 'Save Our Sequoias Act'."""
    return re.sub(r"\s+of\s+(?:fiscal year\s+)?\d{4}$", "", title or "", flags=re.I).strip()


def names(b):
    """Phrases that identify the bill in a headline (not the number)."""
    out = []
    for n in [short_title(b.get("title"))] + list(b.get("aliases", [])):
        if n and len(n) >= 8 and n.lower() not in [o.lower() for o in out]:
            out.append(n)
    return out


def norm(title):
    """A headline reduced to lower-case letters and digits, so copies that differ in punctuation or case compare equal."""
    return re.sub(r"\W+", "", title.lower())


def _feed_date(text, today):
    """'YYYY-MM-DD' for an RSS (RFC 822) or Atom (ISO 8601) timestamp; today if it is missing or unreadable."""
    text = (text or "").strip()
    try:
        when = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        try:
            when = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return today.isoformat()
    if when.tzinfo:
        when = when.astimezone(timezone.utc)
    return when.date().isoformat()


def parse_feed(xml, today):
    """[{"title", "source", "date"}] for the items of an RSS 2.0 or Atom feed from the last FEED_DAYS days.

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
            if ns.lstrip("{") in FEED_NAMESPACES:
                field.setdefault(local, c.text or "")
        title = re.sub(r"\s+", " ", field.get("title", "")).strip()
        source = field.get("source", "").strip() or None
        if source and title.endswith(" - " + source):
            title = title[: -len(" - " + source)].rstrip()
        if not title:
            continue
        day = _feed_date(field.get("pubDate") or field.get("updated") or field.get("published"), today)
        if (today - date.fromisoformat(day)).days > FEED_DAYS:
            continue
        items.append({"title": title, "source": source, "date": day})
    return items


def label(b):
    return "%s %d" % (TYPES[b["type"]][0], b["number"])


def matches(headline, b, lowered=None, number_re=None):
    """lowered and number_re: the bill's lower-cased names and bill-number pattern, already built (see build_matchers)."""
    h = headline.lower()
    if any(n in h for n in (lowered if lowered is not None else [n.lower() for n in names(b)])):
        return True
    return b["number"] >= MIN_NUMBER and bool((number_re or label_re(label(b))).search(headline))


def build_matchers(bills):
    """(bill, lower-cased names, bill-number pattern) for each bill, built once so matching a headline does no setup work."""
    return [(b, [n.lower() for n in names(b)], label_re(label(b)) if b["number"] >= MIN_NUMBER else None) for b in bills]


def count(articles, b):
    seen = set()
    lowered = [n.lower() for n in names(b)]
    for a in articles:
        t = re.sub(r"\s+", " ", a.get("title", "")).strip()
        if t and matches(t, b, lowered):
            seen.add(re.sub(r"\W+", "", t.lower()))
    return len(seen)


def read_buzz():
    """The payload currently in data/buzz.js, or {} if it is missing or unreadable."""
    return read_js(OUT, PREFIX) or {}


def hits_from(items, feed_name, bills, matchers=None):
    """Library entries for the items that match a bill: {"bill", "title", "source", "date"}. One item can match several bills.

    matchers: build_matchers(bills), when the caller has it already (main builds it once for all feeds)."""
    matchers = matchers or build_matchers(bills)
    hits = []
    for it in items:
        for b, lowered, number_re in matchers:
            if matches(it["title"], b, lowered, number_re):
                hits.append({"bill": bill_id(b), "title": it["title"], "source": it["source"] or feed_name, "date": it["date"]})
    return hits


def update_library(library, hits, bills, today):
    """The library plus the new hits, minus duplicates (same bill and headline), old hits and hits for bills no longer tracked."""
    ids = {bill_id(b) for b in bills}
    cutoff = (today - timedelta(days=FEED_DAYS)).isoformat()
    seen, out = set(), []
    for h in list(library) + list(hits):
        key = (h["bill"], norm(h["title"]))
        if h["bill"] in ids and h["date"] >= cutoff and key not in seen:
            seen.add(key)
            out.append(h)
    return sorted(out, key=lambda h: (h["date"], h["bill"], h["title"]), reverse=True)


def counts_from(library, bills):
    counts = {bill_id(b): 0 for b in bills}
    for h in library:
        if h["bill"] in counts:
            counts[h["bill"]] += 1
    return counts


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
    bills = json.loads(WATCHLIST.read_text())["bills"]
    today = date.today()
    library = read_library()
    matchers = build_matchers(sitting(bills, today))  # a bill whose Congress ended collects no new headlines
    new_hits, readable = [], 0
    for i, feed in enumerate(feeds):
        if i and not offline:
            time.sleep(PAUSE)
        try:
            items = parse_feed(fetch_feed(feed, offline), today)
        except (FeedError, ValueError) as e:
            print("%s: FAILED (%s)" % (feed["name"], e))
            continue
        hits = hits_from(items, feed["name"], bills, matchers)
        new_hits += hits
        readable += 1
        print("%s: ok, %d item(s), %d match(es)" % (feed["name"], len(items), len(hits)))
    if not readable:
        print("No feed could be read, no changes made.")
        return 1  # a run that learned nothing shows red in GitHub instead of passing quietly
    updated = update_library(library, new_hits, bills, today)
    if updated != library:
        LIBRARY.write_text(json.dumps({"hits": updated}, indent=1, sort_keys=True) + "\n")
    data = {"window": WINDOW, "counts": counts_from(updated, bills)}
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
