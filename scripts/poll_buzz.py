#!/usr/bin/env python3
"""Refresh data/buzz.js: how much news coverage each tracked bill got in the past 7 days.

For each bill in data/watchlist.json, asks GDELT (free, no key, https://api.gdeltproject.org/api/v2/doc/doc)
for news headlines matching the bill's names. Then, in stages:
  1. Keyword match: a headline only counts if it contains the bill's short title, an alias from the
     watchlist ("aliases": ["Epstein files bill"]), or its bill number. Numbers below 100
     (like "H.R. 1") are too ambiguous and never count on their own.
  2. De-duplicate: syndicated copies of one headline count once.
Headlines that pass neither stage are dropped. (A later stage could send ambiguous headlines to a small
model; this version does not.)

Writes data/buzz.js (window.BUZZ = {...}) with a count per bill id. Rewritten only when counts change.
Cautious: GDELT throttles shared IPs, so we ask as little as we can.
  * Bills that became law more than 7 days ago are skipped (they count 0). The rest are polled newest activity first.
  * One request per polled bill, 20 seconds apart (GDELT asks for one every 5).
  * A 429 or 5xx is retried after 15, 30 and 45 seconds. If a bill still fails, we stop asking GDELT for this run:
    bills already fetched get fresh counts and the others keep their previous counts.
  * A run stops starting new requests after 15 minutes (the job is killed at 25), keeping what it has.
  * The run exits with an error (so GitHub shows it as failed) only if no bill got fresh data.

Usage:
  python3 scripts/poll_buzz.py                 # live
  python3 scripts/poll_buzz.py --offline DIR   # read DIR/gdelt_<billid>.json instead of calling GDELT
"""
import email.utils
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from update_bills import TYPES, load_previous  # noqa: E402  (load_previous reads data/bills.js)
from poll_live import label_re  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WATCHLIST = ROOT / "data" / "watchlist.json"
OUT = ROOT / "data" / "buzz.js"
PREFIX = "window.BUZZ = "
API = "https://api.gdeltproject.org/api/v2/doc/doc"
UA = "bill-tracker-buzz-poller"
PAUSE = 20  # seconds between requests; GDELT asks for 5 but throttles shared runner IPs, so be generous
MAX_RETRY_WAIT = 120  # never sit longer than this on one Retry-After
RETRY_WAITS = (15, 30, 45)  # seconds to wait before each retry after a 429 or a 5xx; GDELT throttles unpredictably per IP
WINDOW = "7d"
FEED_DAYS = 7  # headlines older than this are ignored
BUDGET_SECONDS = 15 * 60  # stop starting new requests after this; one bill's retries can add ~8 min, and the job is killed at 25
ACTIVE_DAYS = 7  # a bill that became law longer ago than this is no longer polled
MIN_NUMBER = 100  # "H.R. 1" matches too much unrelated text, so low numbers need a title or alias match


class Blocked(Exception):
    """GDELT refused us or is down. Stop politely and change nothing."""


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


def read_stages():
    """{bill id: {"stage", "updated"}} from data/bills.js, or {} if it is missing or unreadable (then every bill is polled)."""
    return {b["id"]: {"stage": b.get("stage"), "updated": b.get("updated")} for b in load_previous().get("bills", [])}


def active_bills(bills, stages, today):
    """Watchlist bills worth asking GDELT about, newest activity first.

    Skips bills that became law more than ACTIVE_DAYS ago. A bill with no known or readable date stays in, after the dated ones."""
    dated, undated = [], []
    for b in bills:
        info = stages.get(bill_id(b)) or {}
        try:
            updated = date.fromisoformat(info.get("updated") or "")
        except ValueError:
            undated.append(b)
            continue
        if info.get("stage") == "law" and today - updated > timedelta(days=ACTIVE_DAYS):
            continue
        dated.append((updated, b))
    dated.sort(key=lambda x: x[0], reverse=True)  # stable: ties keep watchlist order
    return [b for _, b in dated] + undated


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
        field = {c.tag.rsplit("}", 1)[-1]: (c.text or "") for c in node}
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


def matches(headline, b, lowered=None):
    """lowered: the bill's names already lower-cased (count() passes it so they are built once per bill)."""
    h = headline.lower()
    if any(n in h for n in (lowered if lowered is not None else [n.lower() for n in names(b)])):
        return True
    return b["number"] >= MIN_NUMBER and bool(label_re(label(b)).search(headline))


def count(articles, b):
    seen = set()
    lowered = [n.lower() for n in names(b)]
    for a in articles:
        t = re.sub(r"\s+", " ", a.get("title", "")).strip()
        if t and matches(t, b, lowered):
            seen.add(re.sub(r"\W+", "", t.lower()))
    return len(seen)


def query(b):
    terms = ['"%s"' % n for n in names(b)]
    if b["number"] >= MIN_NUMBER:
        terms.append('"%s"' % label(b))
    return "(" + " OR ".join(terms) + ")" if len(terms) > 1 else terms[0]


def request(req):
    """Open req, retrying after the RETRY_WAITS (or GDELT's own Retry-After, if it sends one) on a 429, a 5xx or a dropped
    connection. Any other failure, or running out of retries, raises Blocked."""
    for wait in RETRY_WAITS + (None,):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            retry = e.code == 429 or e.code >= 500
            err = "GDELT returned HTTP %s" % e.code
            asked = (e.headers.get("Retry-After") or "") if e.headers else ""
            if asked.isdigit() and wait is not None:
                wait = min(int(asked), MAX_RETRY_WAIT)  # wait as long as GDELT asks, no longer and no shorter
        except (urllib.error.URLError, TimeoutError) as e:
            retry, err = True, "GDELT failed: %s" % e
        if wait is None or not retry:
            raise Blocked(err)
        print("%s, retrying in %ss" % (err, wait))
        time.sleep(wait)


def fetch(b, offline_dir):
    if offline_dir:
        p = Path(offline_dir) / ("gdelt_%s.json" % bill_id(b))
        return json.loads(p.read_text()).get("articles", []) if p.exists() else []
    qs = urllib.parse.urlencode({"query": query(b), "mode": "artlist", "maxrecords": 250,
                                 "format": "json", "timespan": WINDOW, "sourcelang": "english"})
    req = urllib.request.Request(API + "?" + qs, headers={"User-Agent": UA})
    body = request(req)
    try:
        return json.loads(body).get("articles", [])
    except ValueError:
        return []  # GDELT answers plain text when nothing matches


def read_buzz():
    """The payload currently in data/buzz.js, or {} if it is missing or unreadable."""
    try:
        return json.loads(OUT.read_text()[len(PREFIX):].rsplit(";", 1)[0])
    except (OSError, ValueError):
        return {}


def collect(bills, active, previous, offline):
    """(counts, stale ids). counts covers every watchlist bill: fresh for the active bills fetched, the previous count
    for active bills we could not fetch (GDELT said no, so we stop asking), and 0 for skipped bills."""
    counts = {bill_id(b): 0 for b in bills}
    stale = []
    deadline = time.monotonic() + BUDGET_SECONDS
    try:
        for i, b in enumerate(active):
            if time.monotonic() > deadline:
                raise Blocked("time budget of %d seconds spent" % BUDGET_SECONDS)  # keep what we have before the job is killed
            if i and not offline:
                time.sleep(PAUSE)  # space the requests, but not before the first or after the last
            counts[bill_id(b)] = count(fetch(b, offline), b)
    except Blocked as e:
        print("GDELT unavailable:", e)
        stale = [bill_id(b) for b in active[i:]]  # the bill that failed and every one after it
        for bid in stale:
            counts[bid] = previous.get(bid, 0)
    return counts, stale


def main(argv):
    offline = argv[argv.index("--offline") + 1] if "--offline" in argv else None
    bills = json.loads(WATCHLIST.read_text())["bills"]
    active = active_bills(bills, read_stages(), date.today())
    old = read_buzz()
    counts, stale = collect(bills, active, old.get("counts", {}), offline)
    if active and len(stale) == len(active):
        print("No fresh buzz data, no changes made.")
        return 1  # a run that learned nothing shows red in GitHub instead of passing quietly
    if stale:
        print("Stale (kept previous count):", ", ".join(stale))
    data = {"window": WINDOW, "counts": counts}
    old.pop("checkedAt", None)
    if old == data:
        print("No buzz changes.")
        return 0
    data["checkedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    OUT.write_text(PREFIX + json.dumps(data, indent=2, sort_keys=True) + ";\n")
    print("Wrote", OUT, "for", len(counts), "bill(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
