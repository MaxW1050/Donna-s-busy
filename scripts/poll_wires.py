#!/usr/bin/env python3
"""The vote watcher's GitHub job. Reads what Cloudflare is refused (the Senate's vote list and floor schedule, and AP
and Reuters through Google News) and sends it to the watcher (worker/). Started by the watcher, never on a timer.

One request per source, 2 seconds apart, no retries. A source that fails is left out and the others still go.
The job proves who it is with GitHub's own signed token (the workflow needs `id-token: write`).

Usage:
  WATCHER_URL=https://... python3 scripts/poll_wires.py
  python3 scripts/poll_wires.py --print      # read and show, send nothing
"""
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poll_live  # noqa: E402
from update_bills import current_congress, followed, session_of, session_year, sitting  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
AUDIENCE = "donna-vote-watcher"
MAX_ITEMS = 100  # per wire: the newest are all that matter


def senate_results(xml_bytes, ids, year):
    """Final passage votes only, newest first in the list: {id: {chamber, passed, final, at, note}}."""
    out = {}
    for v in ET.fromstring(xml_bytes).iter("vote"):
        issue = (v.findtext("issue") or "").strip()
        question = (v.findtext("question") or "").strip().lower()
        result = (v.findtext("result") or "").strip().lower()
        if not (question.startswith("on passage") or question == "on the joint resolution"):
            continue
        passed = result.endswith("passed")
        if not passed and not result.endswith(("defeated", "rejected", "failed")):
            continue
        for bid, label in ids:
            if issue == label and bid not in out:
                day = datetime.strptime("%s %d" % (v.findtext("vote_date"), year), "%d-%b %Y").date().isoformat()
                yeas, nays = v.findtext("vote_tally/yeas"), v.findtext("vote_tally/nays")
                note = poll_live.senate_note("", "passed" if passed else "rejected", yeas, nays, day)
                out[bid] = {"chamber": "Senate", "passed": passed, "final": True, "at": poll_live.eastern(day + "T12:00"), "note": note}
    return out


def wire_items(xml_bytes, feed):
    """[{feed, title, url, published}] with the publication time exactly as the feed states it."""
    items = []
    for node in ET.fromstring(xml_bytes).iter("item"):
        title = (node.findtext("title") or "").strip()
        source = (node.findtext("source") or "").strip()
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3].rstrip()
        if title:
            items.append({"feed": feed, "title": title, "url": (node.findtext("link") or "").strip(),
                          "published": (node.findtext("pubDate") or "").strip()})
    return items[:MAX_ITEMS]


def collect(now, feeds, ids):
    day = now.date()
    sent = {"wires": []}
    for feed in feeds:
        if not feed["url"].startswith("https://news.google.com/"):
            continue  # the watcher reads the other feeds itself
        try:
            sent["wires"] += wire_items(poll_live.get(feed["url"]) or b"<rss/>", feed["name"])
        except (poll_live.Blocked, ET.ParseError) as e:
            print("%s: skipped (%s)" % (feed["name"], e))
    try:
        votes = poll_live.get("https://www.senate.gov/legislative/LIS/roll_call_lists/vote_menu_%d_%d.xml"
                              % (current_congress(day), session_of(day)), "senate_votes.xml")
        schedule = poll_live.get("https://www.senate.gov/legislative/schedule/floor_schedule.json", "senate_schedule.json")
        if votes and schedule:
            year = session_year(day)
            sent["senate"] = {"next": poll_live.eastern(poll_live.parse_senate_schedule(schedule)),
                              "notes": poll_live.parse_senate_votes(votes, ids, year),
                              "results": senate_results(votes, ids, year)}
    except (poll_live.Blocked, ET.ParseError, ValueError) as e:
        print("Senate: skipped (%s)" % e)
    return sent


def github_token():
    """A short-lived token GitHub signs for this run."""
    req = urllib.request.Request(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=" + AUDIENCE,
                                 headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["value"]


def main(argv):
    now = datetime.now(poll_live.EASTERN_TZ)
    watch = json.loads((ROOT / "data" / "watchlist.json").read_text())["bills"]
    feeds = json.loads((ROOT / "data" / "feeds.json").read_text())["feeds"]
    sent = collect(now, feeds, poll_live.tracked(sitting(followed(watch), now.date())))
    print("Read %d wire headlines; Senate %s." % (len(sent["wires"]), "read" if "senate" in sent else "not read"))
    if "--print" in argv:
        print(json.dumps(sent.get("senate"), indent=1))
        return 0
    req = urllib.request.Request(os.environ["WATCHER_URL"].rstrip("/") + "/ingest", data=json.dumps(sent).encode(),
                                 headers={"Authorization": "Bearer " + github_token(), "Content-Type": "application/json",
                                          "User-Agent": "bill-tracker-watcher-job"})
    with urllib.request.urlopen(req, timeout=20) as r:
        print("Watcher answered", r.status)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
