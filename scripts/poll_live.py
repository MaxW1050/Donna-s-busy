#!/usr/bin/env python3
"""Refresh data/live.js from the official House and Senate floor feeds.

Takes the bills on the page (data/bills.js) and the watchlist, then checks three free public feeds for each:
  * House Clerk floor XML        https://clerk.house.gov/floor/YYYYMMDD.xml
  * Senate roll call vote list   https://www.senate.gov/legislative/LIS/roll_call_lists/vote_menu_119_2.xml
  * Senate floor schedule JSON   https://www.senate.gov/legislative/schedule/floor_schedule.json

Writes data/live.js (window.LIVE = {...}). The page shows the latest floor note on the
station a bill is waiting on. The feeds say what happened, not what is scheduled, so this
never invents a vote time.

Cautious by design (no published rate limits exist for these feeds):
  * 5 small requests per run (3 House days, 2 Senate feeds), one at a time, with a pause between them.
  * Plain User-Agent. No retries. Any 403, 429 or 5xx stops the run without changes.
  * The file is only rewritten when the content changed.

Needs only the Python standard library.

Usage:
  python3 scripts/poll_live.py                 # live
  python3 scripts/poll_live.py --offline DIR   # read house_YYYYMMDD.xml, senate_votes.xml, senate_schedule.json from DIR
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from update_bills import TYPES, current_congress, followed, session_of, session_year, sitting  # noqa: E402  (shared with the main updater)
from datafiles import mirror_json, read_js  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WATCHLIST = ROOT / "data" / "watchlist.json"
OUT = ROOT / "data" / "live.js"
PREFIX = "window.LIVE = "

EASTERN_TZ = ZoneInfo("America/New_York")
UA = "bill-tracker-live-poller"
PAUSE = 2  # seconds between requests
OFFLINE_DIR = None
NOISE = re.compile(r"received a message|referred to|laid on the table", re.I)  # routine lines that say little
STALE_DAYS = 3  # a floor note older than this is not shown


class Blocked(Exception):
    """A feed refused us or is down. Stop politely and change nothing."""


def get(url, offline_name=None):
    if OFFLINE_DIR:
        p = Path(OFFLINE_DIR) / offline_name
        return p.read_bytes() if p.exists() else None
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None  # e.g. the House did not sit that day
        raise Blocked("%s returned HTTP %s" % (url, e.code))
    except (urllib.error.URLError, TimeoutError) as e:
        raise Blocked("%s failed: %s" % (url, e))
    time.sleep(PAUSE)
    return data


def tracked(bills):
    """[(bill id, label like 'H.R. 11270')] from the watchlist entries."""
    return [(b["type"] + str(b["number"]), TYPES[b["type"]][0] + " " + str(b["number"])) for b in bills]


def merge(notes, new):
    """Keep the newest note per bill."""
    for bid, n in new.items():
        if bid not in notes or n["at"] > notes[bid]["at"]:
            notes[bid] = n


def label_re(label):
    # "H.R. 11270" must not match "H.R. 112700"
    return re.compile(r"(?<![\w.])" + re.escape(label) + r"(?!\d)")


def short(text, limit=70):
    text = re.sub(r"\s+", " ", text).strip()
    first = re.split(r"(?<=[.;])\s", text)[0]
    first = first if len(first) <= limit else text
    return first if len(first) <= limit else first[: limit - 1].rstrip() + "\u2026"


# ---------------------------------------------------------------- House
def house_days(now):
    d = now.date()
    return [(d - timedelta(days=i)).strftime("%Y%m%d") for i in range(STALE_DAYS)]


def parse_house(xml_bytes, ids):
    """Latest floor action mentioning each bill: {id: {chamber, note, at}}."""
    out = {}
    root = ET.fromstring(xml_bytes)
    for act in root.iter("floor_action"):
        desc = (act.findtext("action_description") or "").strip()
        stamp = (act.find("action_time").get("for-search") if act.find("action_time") is not None else "") or ""
        for bid, label in ids:
            if label_re(label).search(desc) and not NOISE.search(desc):
                at = stamp[:4] + "-" + stamp[4:6] + "-" + stamp[6:8] + "T" + stamp[9:11] + ":" + stamp[12:14] if len(stamp) >= 15 else ""
                if bid not in out or at > out[bid]["at"]:
                    out[bid] = {"chamber": "House", "note": short(desc, 56).rstrip(".") + ", " + day_label(at), "at": at}
    return out


# ---------------------------------------------------------------- Senate
def day_label(iso):
    """'2026-12-17...' -> 'Dec 17'"""
    return datetime.fromisoformat(iso[:10]).strftime("%b ") + str(int(iso[8:10])) if iso else ""


def senate_note(question, result, yeas, nays, iso_day):
    """One short line, like 'Senate passed 62-33, Dec 17' or 'Senate cloture agreed 92-7, Dec 17'."""
    q = re.sub(r"^on (the )?|^motion to |\s*motion$", "", (question or "").strip().lower()).strip()
    res = (result or "").strip().lower().replace("agreed to", "agreed")
    if "passage" in q or res.startswith("veto"):
        q = ""  # the result already says it ("passed", "veto overridden")
    parts = ["Senate", q, res, ("%s-%s" % (yeas, nays)) if yeas and nays else ""]
    return " ".join(x for x in parts if x) + ", " + day_label(iso_day) if iso_day else " ".join(x for x in parts if x)


def parse_senate_votes(xml_bytes, ids, year):
    """Latest Senate roll call per bill: {id: {chamber, note, at}}. Newest vote is listed first."""
    out = {}
    root = ET.fromstring(xml_bytes)
    for v in root.iter("vote"):
        issue = (v.findtext("issue") or "").strip()
        for bid, label in ids:
            if issue == label and bid not in out:
                try:
                    d = datetime.strptime((v.findtext("vote_date") or "") + " " + str(year), "%d-%b %Y").date().isoformat()
                except ValueError:
                    d = ""
                note = senate_note(v.findtext("question"), v.findtext("result"), v.findtext("vote_tally/yeas"), v.findtext("vote_tally/nays"), d)
                out[bid] = {"chamber": "Senate", "note": note, "at": d + "T00:00"}
    return out


def parse_house_next(xml_bytes):
    """When the House next convenes, as local ISO time, or ''."""
    m = re.search(r'next-legislative-day-convenes="(\d{4})(\d{2})(\d{2})T(\d{2}):(\d{2})"', xml_bytes.decode("utf-8", "replace"))
    return "%s-%s-%sT%s:%s" % m.groups() if m else ""


def eastern(local_iso):
    """'2026-12-21T09:00' -> '2026-12-21T09:00:00-05:00' (Eastern, with the right daylight-saving offset)."""
    return datetime.fromisoformat(local_iso).replace(tzinfo=EASTERN_TZ).isoformat() if local_iso else ""


def parse_senate_schedule(json_bytes):
    """Next Senate convene time as ISO local time, or ''."""
    try:
        p = json.loads(json_bytes)["floorProceedings"][0]
        return "%04d-%02d-%02dT%02d:%02d" % tuple(int(p[k]) for k in ("conveneYear", "conveneMonth", "conveneDay", "conveneHour", "conveneMinutes"))
    except (ValueError, KeyError, IndexError, TypeError):
        return ""


# ---------------------------------------------------------------- main
def collect(now):
    day = now.date()
    ids = tracked(sitting(followed(json.loads(WATCHLIST.read_text())["bills"]), day))  # a bill whose Congress ended gets no notes
    notes = {}
    congress, session = current_congress(day), session_of(day)

    house_next = ""
    for stamp in house_days(now):  # newest first
        data = get("https://clerk.house.gov/floor/%s.xml" % stamp, "house_%s.xml" % stamp)
        if data:
            merge(notes, parse_house(data, ids))
            house_next = house_next or parse_house_next(data)

    data = get("https://www.senate.gov/legislative/LIS/roll_call_lists/vote_menu_%d_%d.xml" % (congress, session), "senate_votes.xml")
    if data:
        merge(notes, parse_senate_votes(data, ids, session_year(day)))  # on Jan 1-2 the list still holds last year's votes

    data = get("https://www.senate.gov/legislative/schedule/floor_schedule.json", "senate_schedule.json")
    convene = parse_senate_schedule(data) if data else ""

    cutoff = (now - timedelta(days=STALE_DAYS)).strftime("%Y-%m-%dT%H:%M")
    return {"bills": {k: v for k, v in sorted(notes.items()) if v["at"] >= cutoff},
            "houseNext": eastern(house_next), "senateNext": eastern(convene)}


def main(argv):
    code = run(argv)
    mirror_json(OUT, PREFIX)  # the app's JSON copy, caught up even when nothing changed
    return code


def run(argv):
    global OFFLINE_DIR
    now = datetime.now(EASTERN_TZ)  # House and Senate days follow Eastern time
    if "--offline" in argv:
        OFFLINE_DIR = argv[argv.index("--offline") + 1]
        now = datetime(2026, 12, 18, 9, 0)
    try:
        live = collect(now)
    except Blocked as e:
        print("Feed unavailable, no changes made:", e)
        return 0
    old = read_js(OUT, PREFIX) or {}
    old.pop("checkedAt", None)
    if old == live:
        print("No live changes.")
        return 0
    live["checkedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    OUT.write_text(PREFIX + json.dumps(live, indent=2, sort_keys=True) + ";\n")
    print("Wrote", OUT, "with", len(live["bills"]), "bill note(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
