#!/usr/bin/env python3
"""Refresh data/bills.js from the Congress.gov API.

Picks bills from the list of every bill (the bill-index branch), asks the Congress.gov API for
each one's details and full action history, works out which of the five tracker
steps the bill has reached, and writes data/bills.js (which the website loads) and data/app/bills.json (which the
iPhone app downloads: the same, worked out as if nothing were in the news).

Needs only the Python standard library. The API key comes from the
CONGRESS_API_KEY environment variable (free: https://api.congress.gov/sign-up/).

Safe by design:
  * A bill that fails to load keeps its previous data instead of being dropped.
  * The file is only rewritten when something actually changed.

Usage:
  python3 scripts/update_bills.py                 # live, needs CONGRESS_API_KEY
  python3 scripts/update_bills.py --offline DIR   # read saved responses from DIR
"""
import html
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import twins
from datafiles import as_json, mirror_json, read_js

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "bills.js"
TWINS = ROOT / "data" / "twins.json"
HOME_COUNT = 25  # recently moved bills on the home screen, and the newest of each status
HOME_BUZZ = 20  # most bills added to them for being in the news
HOME_BUILDS = 20  # most of them built in one run: a fresh request can take 10 seconds
RECORD_GRACE_DAYS = 7  # days past the deadline for a signature to show up before the window is judged
DESCRIBE_PER_RUN = 10  # missing descriptions asked for again in one run
LENGTHEN_PER_RUN = 10  # descriptions cut shorter than SUMMARY_LIMIT fetched again in one run
TITLES_PER_RUN = 10  # official titles asked for in one run, for bills with no description
SUMMARY_LIMIT = 600  # most characters kept of a description
MAX_COMPARISONS_PER_RUN = 5  # new text comparisons per run; any more wait for the next run
API = "https://api.congress.gov/v3"
PREFIX = "window.TRACKER = "

# Five stations. "Cleared" (both chambers agree on identical text) is tracked on the side: when the second
# chamber passes a bill without changing it, it clears at the same moment, so it is not a station of its own.
STAGES = ["introduced", "committee", "first", "second", "law"]

# type -> (display prefix, congress.gov URL slug, default origin chamber)
TYPES = {
    "hr": ("H.R.", "house-bill", "House"),
    "s": ("S.", "senate-bill", "Senate"),
    "hjres": ("H.J.Res.", "house-joint-resolution", "House"),
    "sjres": ("S.J.Res.", "senate-joint-resolution", "Senate"),
    "hconres": ("H.Con.Res.", "house-concurrent-resolution", "House"),
    "sconres": ("S.Con.Res.", "senate-concurrent-resolution", "Senate"),
    "hres": ("H.Res.", "house-resolution", "House"),
    "sres": ("S.Res.", "senate-resolution", "Senate"),
}

OFFLINE_DIR = None
FIRST_CONGRESS = 119  # the first one tracked: its ids carry no number, so links shared during it keep working


def entry_id(entry):
    """The id a bill goes by: type and number ("hr2347"). Numbers start over each Congress, so a Congress after the
    first one tracked puts its number in front ("120-hr1"). An entry without "congress" reads as the first one."""
    congress = entry.get("congress") or FIRST_CONGRESS
    prefix = "" if congress == FIRST_CONGRESS else f"{congress}-"
    return f"{prefix}{entry['type'].lower()}{entry['number']}"


def parse_ref(text):
    """("hr", 5578) from "hr5578" or "120-hr5578", or None when it does not read that way."""
    m = re.fullmatch(r"(?:\d+-)?([a-z]+)(\d+)", str(text))
    return (m[1], int(m[2])) if m else None


# ---------------------------------------------------------------- API access
def fetch(path, **params):
    """GET one Congress.gov API path and return parsed JSON."""
    if OFFLINE_DIR:
        # bill/119/hr/2347 -> hr_2347.json, bill/119/hr/2347/actions -> hr_2347_actions.json, congress/119 -> congress_119.json
        parts = path.split("/")
        name = "_".join(parts[2:] if parts[0] == "bill" else parts) + ".json"
        return json.loads((Path(OFFLINE_DIR) / name).read_text())
    key = os.environ.get("CONGRESS_API_KEY", "").strip()
    # Congress.gov caches each exact URL, and a repeated URL can keep serving an old copy for hours (seen:
    # 50 actions while a differently spelled request returned 55). An unused "cb" value that changes every
    # 15 minutes makes each run ask for a fresh copy.
    seen = (path, tuple(sorted(params.items())))
    if seen not in _FETCHED:  # a run asks for some addresses twice (a bill's details, for its companion search too)
        url = f"{API}/{path}?" + urllib.parse.urlencode({"format": "json", **params, "cb": int(time.time() // 900)})
        req = urllib.request.Request(url, headers={"X-Api-Key": key, "User-Agent": "bill-tracker-updater"})
        _FETCHED[seen] = _open(req)
    return json.loads(_FETCHED[seen])  # parsed afresh, so no caller sees another's changes


_FETCHED = {}  # API responses already downloaded in this run, by address
_ADJOURNED = {}  # {congress: adjourned_for_good()} as this run first read it, a failure included


def forget_fetches():
    """Start a run with nothing downloaded yet."""
    _FETCHED.clear()
    _ADJOURNED.clear()


def _open(req):
    """GET with retries on rate limits, server errors and dropped connections. Returns the body bytes."""
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read()
        except urllib.error.HTTPError as err:
            if err.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(3 * 2 ** attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException):
            # also a download that stalls or breaks after it started (urlopen only wraps errors while connecting)
            if attempt < 3:
                time.sleep(3 * 2 ** attempt)
                continue
            raise


def fetch_text(url):
    """Download one version of a bill's text (a public Congress.gov page, no key needed)."""
    if OFFLINE_DIR:
        return (Path(OFFLINE_DIR) / "text" / url.rsplit("/", 1)[-1]).read_text()
    req = urllib.request.Request(url, headers={"User-Agent": "bill-tracker-updater"})
    return _open(req).decode("utf-8", "replace")


def worded(actions):
    """The actions that say something. Congress.gov can list one with no text at all, such as H.Res. 212's "Intro-H"."""
    return [a for a in actions if a.get("text")]


def fetch_actions(congress, btype, number):
    actions, offset = [], 0
    while True:
        data = fetch(f"bill/{congress}/{btype}/{number}/actions", limit=250, offset=offset)
        actions += data.get("actions", [])
        if not data.get("pagination", {}).get("next"):
            break
        offset += 250
    # The API lists newest first. Work oldest to newest, keeping the API order within a day.
    return sorted(reversed(worded(actions)), key=lambda a: a["actionDate"])


# ------------------------------------------------------------ companion bills
def fetch_words(urls):
    """The body words of each text version, downloaded side by side (order kept)."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda url: twins.body_words(fetch_text(url)), urls))


def related_bills(congress, btype, number):
    """Every bill Congress.gov links to this one: {congress, type, number, title, kinds}, where kinds are the
    relationship names ("Identical bill", "Related bill", ...)."""
    out, offset = [], 0
    while True:
        data = fetch(f"bill/{congress}/{btype}/{number}/relatedbills", limit=250, offset=offset)
        out += [{"congress": r["congress"], "type": r["type"].lower(), "number": int(r["number"]), "title": r["title"],
                 "kinds": [d["type"] for d in r.get("relationshipDetails", [])]} for r in data.get("relatedBills", [])]
        if not data.get("pagination", {}).get("next"):
            return out
        offset += 250


def text_urls(congress, btype, number):
    """XML addresses of every text version of a bill, oldest first (the API lists newest first)."""
    versions = fetch(f"bill/{congress}/{btype}/{number}/text").get("textVersions", [])
    urls = [f["url"] for v in versions for f in v.get("formats", []) if f.get("type") == "Formatted XML"]
    return urls[::-1]


class Deferred(Exception):
    """A twin search was cut short because the run's comparison budget ran out. Search again next run."""


def find_twin(entry, cache, today, budget, title=None):
    """The bill's companion (its twin with the same text) in the other chamber, as {type, number, how}, or None.

    In order: Congress.gov's "Identical bill" link; a text match of at least
    twins.THRESHOLD against a same-title bill in the other chamber that Congress.gov lists as related.
    cache["pairs"] remembers text scores (a match is final; a miss is trusted for the rest of the day).
    budget[0] is how many new text comparisons this run may still make; raises Deferred when it ran out before
    every candidate was checked. `title` is the bill's official title when the caller already has it."""
    congress, btype, number = entry["congress"], entry["type"].lower(), entry["number"]
    # Only bills of this Congress in the other chamber can be a twin. Parallel lines need two chambers.
    others = [r for r in related_bills(congress, btype, number)
              if r["congress"] == congress and r["type"] in TYPES and TYPES[r["type"]][2] != TYPES[btype][2]]
    for r in others:
        if "Identical bill" in r["kinds"]:
            return {"type": r["type"], "number": r["number"], "how": "congress.gov"}
    if not others:
        return None
    title = twins.normalize_title(title or fetch(f"bill/{congress}/{btype}/{number}")["bill"]["title"])
    mine = None  # this bill's text versions as word lists, loaded once and only if a comparison is needed
    cut_short = False
    for r in others:
        if twins.normalize_title(r["title"]) != title:
            continue
        key = "|".join(sorted([entry_id(entry), entry_id(r)]))
        seen = cache["pairs"].get(key)
        if seen is None or (seen["sim"] < twins.THRESHOLD and seen.get("day") != today):
            if budget[0] <= 0:
                cut_short = True
                continue
            theirs = text_urls(r["congress"], r["type"], r["number"])
            if not theirs:
                continue  # no text published yet: nothing to compare
            budget[0] -= 1
            if mine is None:
                mine = fetch_words(text_urls(congress, btype, number))
            sim = round(twins.best_similarity(mine, fetch_words(theirs)), 3)
            seen = cache["pairs"][key] = {"sim": sim} if sim >= twins.THRESHOLD else {"sim": sim, "day": today}
        if seen["sim"] >= twins.THRESHOLD:
            return {"type": r["type"], "number": r["number"], "how": "text"}
    if cut_short:
        raise Deferred()
    return None


# ------------------------------------------------------------------ helpers
def clean(text):
    """Drop Congressional Record references like (CR S6539) and tidy spaces."""
    text = re.sub(r"\s*\((?:CR|consideration|text)[^)]*\)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def brief(text, limit=56):
    """Shorten a Congress.gov action to one short line: drop filler sentences and calendar numbers."""
    text = clean(text)
    text = re.sub(r",? Calendar No\. ?\d+\.?", "", text)
    parts = [p.strip() for p in re.split(r"(?<=\.)\s+", text) if p.strip()]
    keep = [p for p in parts if not re.match(r"(Received in the|Read (twice|the second time))", p)] or parts
    out = re.sub(r" under General Orders| Agreed to without objection", "", " ".join(keep)).strip()
    if not out.endswith("."):
        out += "."
    if len(out) > limit:
        out = out[:limit].rsplit(" ", 1)[0].rstrip(",;:.") + "\u2026"
    return out


def nice_date(iso):
    d = date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def vote_phrase(text):
    m = re.search(r"\b(\d+)\s*-\s*(\d+)\b", text)
    if m:
        return f", {m.group(1)}-{m.group(2)}"
    if re.search(r"voice vote", text, re.I):
        return " by voice vote"
    if re.search(r"unanimous consent", text, re.I):
        return " by unanimous consent"
    return ""


def sponsor_name(bill):
    try:
        s = bill["sponsors"][0]
        return f"{s['fullName'].split()[0]} {s['firstName']} {s['lastName']} ({s['party']}-{s['state']})"
    except (KeyError, IndexError, AttributeError):
        return None


def untitled(text):
    """Congress.gov opens a description with the bill's title, which the page already shows: start at "This bill"
    ("This act" once it is law). A title has no full stop before that, unlike an earlier sentence."""
    m = re.search(r"\bThis (?:bill|[Aa]ct|resolution|joint resolution|concurrent resolution)\b", text)
    if m and 0 < m.start() < 200 and not text[:m.start()].rstrip().endswith((".", "!", "?")):
        return text[m.start():]
    return text


def summary_from_api(congress, btype, number):
    try:
        items = fetch(f"bill/{congress}/{btype}/{number}/summaries").get("summaries", [])
    except Exception:
        return ""
    if not items:
        return ""
    text = re.sub(r"<[^>]+>", " ", items[-1].get("text", ""))
    text = re.sub(r"\s+", " ", html.unescape(text).replace("\xa0", " ")).strip()
    return shortened(untitled(text))


# A period that ends a sentence: not the one in "U.S.", "H.R.", "No. 5" or "Rep. Lee"
SENTENCE_END = re.compile(r"(?<!\b[A-Za-z]\.)(?<!\b(?:No|St|Dr|Mr|Ms)\.)(?<!\b(?:Sec|Rep|Sen|Del|Res)\.)(?<=[.!?])[)\"\u201d]*(\s+)(?=[A-Z(\"\u201c])")


def shortened(text, limit=SUMMARY_LIMIT):
    """At most `limit` characters, ending on a full sentence; a first sentence longer than that is cut at a word."""
    if len(text) <= limit:
        return text
    ends = [m.start(1) for m in SENTENCE_END.finditer(text, 0, limit + 2) if m.start(1) <= limit]
    return text[:ends[-1]] if ends else text[:limit].rsplit(" ", 1)[0] + "..."


def official_title(congress, btype, number):
    """The bill's official long title ("To ... and for other purposes."): as enacted, else as introduced, else any.
    "" when there is none or it cannot be read."""
    try:
        titles = fetch(f"bill/{congress}/{btype}/{number}/titles", limit=250).get("titles", [])
    except Exception:
        return ""
    official = {t.get("titleType", ""): t.get("title", "") for t in titles if t.get("titleType", "").startswith("Official Title")}
    text = official.get("Official Title as Enacted") or official.get("Official Title as Introduced") or next(iter(official.values()), "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def undescribed(summary):
    """Nothing but the sponsor line: Congress.gov had not written a description yet."""
    return not summary or summary.startswith("Sponsored by ")


def about_a_draft(summary):
    """Written before the bill was introduced, about a draft that may differ from it."""
    return summary.startswith("The following analysis is based on draft bill text")


def with_sponsor(summary, who):
    """Brief description first, then who sponsored it. Skips bills that already say so."""
    summary = summary.strip()
    if not who or "Sponsored by" in summary:
        return summary
    if summary and not summary.endswith((".", "!", "?")):
        summary += "."
    return f"{summary} Sponsored by {who}.".strip()


# --------------------------------------------------------------- floor votes
NOT_ON_THE_BILL = re.compile(r"Motion (by .+? )?to (reconsider|table|recommit|discharge)|.*consideration of the motion to reconsider"
                             r"|.*[Cc]loture (motion )?on (the )?(amendment )?SA ?\d|.*objections of the President")
# Agreeing to the other chamber's changes
CONCURRED = re.compile(r"(?:Resolving differences -- (House|Senate) actions: (?!.*(?:disagree|[Ff]ailed|not agreed)).*\b(?:agreed|concurred)\b"
                       r"|(House|Senate) (?:agreed to|concurred in) the (?:House|Senate) amendment)")
HOUSE_VOTE = re.compile(r"(On passage|On motion (that the House )?(to )?suspend the rules and (pass|agree|concur)"
                        r"|On agreeing to the resolution"
                        r"|On motion that the House (agree|concur))\b.*\b(Passed|Agreed to|Failed)\b")
# A vote on the other chamber's changes: both chambers had passed the bill by then
BETWEEN_CHAMBERS = re.compile(r"Senate amendments?|House amendment|House message")
# Senate motions that look back at a lost vote without being one
ABOUT_A_LOST_VOTE = re.compile(r"(by which .*cloture|vote \(Record Vote No\. \d+\) by which cloture|by which .*failed of passage)", re.I)


def floor_vote(text):
    """(chamber, passed, what to say if it lost) for a floor vote on the bill itself; None for any other action."""
    text = clean(text)
    if NOT_ON_THE_BILL.match(text):
        return None
    verb, needed = "Failed", ""
    m = re.match(r"(?:Passed/agreed to in|Passed|Agreed to in) (House|Senate)(?! over veto)", text)
    if m:
        chamber, passed = m[1], True
    elif CONCURRED.match(text):
        chamber, passed = CONCURRED.match(text).group(1, 2)
        chamber, passed = chamber or passed, True
    elif re.match(r"(?:Upon reconsideration, )?(?:(?:the )?\w+ )?cloture\b", text, re.I) and "invoked" in text:
        chamber, passed, verb, needed = "Senate", "not invoked" not in text, "Blocked", "60"
    elif re.match(r"Motion to proceed to .*\b(rejected|agreed to)\b", text):
        chamber, passed, verb = "Senate", "rejected" not in text, "Blocked"
    else:
        m = re.match(r"Failed of passage(?:/not agreed to)? in (House|Senate)(?! over veto)", text)
        if m:
            chamber, passed = m[1], False
        elif HOUSE_VOTE.match(text):
            chamber, passed = "House", "Failed" not in text
        else:
            return None
        if re.search(r"suspend the rules|2/3 required", text):
            needed = "two-thirds"
        elif "60 votes" in text:
            needed = "60"
    tally = re.search(r"\b(\d+) - (\d+)\b", text)
    how = f", {tally[1]}-{tally[2]}" if tally else " by voice vote" if re.search("voice vote", text, re.I) else ""
    return chamber, passed, f"{verb} in {chamber}{how}" + (f" (needed {needed})" if needed else "")


def vote_step(text, origin):
    """The station a floor vote shows the bill had reached, or None. A vote in its own chamber means it is out of
    committee; one in the other chamber means the first passed it."""
    vote = floor_vote(text)
    chamber = vote[0] if vote else "Senate" if ABOUT_A_LOST_VOTE.search(text) else None
    if not chamber:
        return None
    if BETWEEN_CHAMBERS.search(text):
        return "second"
    return "committee" if chamber == origin else "first"


def stalled(actions):
    """"Blocked in Senate, 49-50 (needed 60)" when the latest floor vote on the bill lost, else ""."""
    label = ""
    for a in actions:
        vote = floor_vote(a["text"])
        if vote:
            label = "" if vote[1] else vote[2]
    return label


def floor_days(actions):
    """{"house": day, "senate": day}: each chamber's latest floor vote on the bill. The history leaves some of these
    out, such as a cloture vote."""
    days = {}
    for a in actions:
        vote = floor_vote(a["text"])
        if vote:
            days[vote[0].lower()] = max(a["actionDate"], days.get(vote[0].lower(), ""))
    return days


# ----------------------------------------------------- stage and event logic
def signature_recorded(actions):
    """Whether Congress.gov records that the President signed. A bill can become law without a signature."""
    return any(a["text"].startswith("Signed by President") for a in actions)


def analyze(bill, actions, default_origin):
    """Return (stage, events, tips, presented) worked out from the action history.

    events are dicts {date, text}; tips map stage -> short text.
    """
    origin = (bill.get("originChamber") or default_origin).title()
    other = "Senate" if origin == "House" else "House"
    events, seen = [], set()
    stage_info = {}  # stage -> (date, text) for the first action reaching that stage ("cleared" is not a station)
    latest = {}  # chamber (or "President") -> (date, text) for the most recent thing it did: pass, agree to an amendment, override, sign, veto
    presented = None  # the day it reached the President
    overrides = {}  # chamber -> (date, text) for a vote to pass the bill over the President's veto
    referral = None  # (date, committee name) of the latest referral to a full committee, for a bill still waiting there

    def note(chamber, day, text):
        if chamber not in latest or day >= latest[chamber][0]:
            latest[chamber] = (day, text)

    def add(kind, day, text, stage=None, show=True):
        if (kind, day) in seen:
            return
        seen.add((kind, day))
        if show:
            events.append({"date": day, "text": text})
        if stage and stage not in stage_info:
            stage_info[stage] = (day, text)

    voted = []  # stations the floor votes show were reached
    signed = signature_recorded(actions)
    who = sponsor_name(bill)
    if bill.get("introducedDate"):
        add("intro", bill["introducedDate"], f"Introduced in the {origin}" + (f" by {who}." if who else "."), "introduced")

    for a in actions:
        t, day = a["text"], a["actionDate"]
        voted.append(vote_step(t, origin))

        # "Referred to the Committee on Ways and Means, and in addition to ..." names the first committee only. Some
        # names hold commas ("Commerce, Science, and Transportation"), so the name runs to the end of the sentence
        # unless a second committee or a time limit follows. A subcommittee does not match, so it never replaces
        # the committee the bill went to.
        m = re.search(r"[Rr]eferred to (?:the )?((?:House |Senate )?Committee on .+?)(?=, and in addition|, for a period|[.;(]|$)", t)
        if m and (referral is None or day >= referral[0]):
            referral = (day, m.group(1).strip())

        # "Passed/agreed to in House: ...", "Passed House: ..." or, for a resolution, "Agreed to in Senate: ..."
        m = re.match(r"(?:Passed/agreed to in|Passed|Agreed to in) (House|Senate):", t)
        if m:
            chamber = m.group(1)
            amend = " with an amendment" if re.search(r"with an amendment|as amended", t, re.I) else (
                " without amendment" if re.search(r"without amendment", t, re.I) else "")
            text = f"{chamber} passed the bill{amend}{vote_phrase(t)}."
            note(chamber, day, text)
            if chamber == origin:
                add("passed-" + chamber, day, text, "first")
            else:
                add("passed-" + chamber, day, text, "second")
                # The second chamber passing a bill without changing it ends the back and forth,
                # whether or not the action text says "without amendment".
                if "with an amendment" not in amend:
                    stage_info.setdefault("cleared", (day, f"{chamber} passed it without changes"))
            continue

        if re.search(r"ordered to be reported", t, re.I):
            add("ordered", day, f"Committee voted to report the bill{vote_phrase(t)}.", "committee")
            continue
        # A Senate committee words it "Committee on Armed Services. Original measure reported to Senate by ..."
        m = re.match(r"(?:Senate )?Committee on ([^.]+)\. (?:Original measure )?[Rr]eported (?:to Senate )?by", t)
        if m:
            add("reported", day, f"Reported by the Committee on {m[1]}.", "committee")
            continue
        if re.match(r"Reported\b", t) or re.search(r"discharged (by|from)", t, re.I):
            c = re.search(r"Committee on ([A-Z][^.,(]*?)(?= discharged|[.,(]|$)", t)
            name = c.group(1).strip() if c else ""
            if re.search(r"discharged", t, re.I):  # the floor took the bill without a committee vote
                text = f"Discharged from the Committee on {name}." if name else "Discharged from committee."
            else:
                text = f"Reported by the Committee on {name}." if name else "Reported by committee."
            add("reported", day, text, "committee")
            continue

        if re.match(r"Resolving differences", t) and re.search(r"agree|concur", t, re.I) \
                and not re.search(r"disagree|failed|not agreed", t, re.I):
            m = re.search(r"(House|Senate) actions", t) or re.search(r"(House|Senate) (?:agreed|concurred)", t)
            chamber = m.group(1) if m else other
            opposite = "Senate" if chamber == "House" else "House"
            text = f"{chamber} agreed to the {opposite} amendment{vote_phrase(t)}."
            note(chamber, day, text)
            add("resolved", day, text, "cleared")
            continue

        m = re.match(r"Failed of passage(?:/not agreed to)? in (House|Senate)", t)
        if m:
            # A floor vote that failed. It only goes in the history here: a failed vote can be retried, and
            # voted_down() says whether this one cannot.
            how = " under suspension of the rules (two-thirds needed)" if re.search(r"suspend the rules", t, re.I) else ""
            add("failed-" + m.group(1), day, f"{m.group(1)} voted the bill down{how}{vote_phrase(t)}.")
            continue

        if re.match(r"Cleared for White House", t):
            stage_info.setdefault("cleared", (day, "Cleared for the White House"))
            continue
        if re.match(r"Presented to President", t):
            presented = day
            add("presented", day, "Presented to the President.", "presented")  # the President's step, not the second chamber's
            continue
        m = re.match(r"Became (Public|Private) Law No: ?([\w-]+)", t)
        if m:
            law = f"It became {m.group(1)} Law {m.group(2).rstrip('.')}"
            if any(re.match(r"Passed (House|Senate) over veto", a["text"]) for a in actions):
                text = f"{law} over the veto."  # the President's own action stays the veto
            elif signed:
                text = f"President signed the bill. {law}."
                note("President", day, text)
            else:
                text = f"{law}."  # no signature recorded: claim none
            add("law", day, text, "law")
            continue
        if re.match(r"(?:Pocket )?Vetoed by President", t, re.I):
            note("President", day, "President vetoed the bill.")
            add("veto", day, "President vetoed the bill.")

        m = re.match(r"Passed (House|Senate) over veto", t)
        if m and m.group(1) not in overrides:
            overrides[m.group(1)] = (day, f"{m.group(1)} passed the bill over the veto{vote_phrase(t)}.")
            note(m.group(1), day, overrides[m.group(1)][1])
            add("override-" + m.group(1), day, overrides[m.group(1)][1])

    if len(overrides) == 2:
        # Two-thirds of both chambers: the veto is overridden and the bill becomes law without a signature.
        day = max(d for d, _ in overrides.values())
        tally = re.search(r", (\d+-\d+)", overrides["Senate"][1])
        stage_info.setdefault("law", (day, "Congress overrode the veto" + (f", Senate {tally.group(1)}" if tally else "")))

    if bill.get("laws") and "law" not in stage_info:
        day = (bill.get("latestAction") or {}).get("actionDate", date.today().isoformat())
        add("law", day, "Became law.", "law")

    cleared = "cleared" in stage_info or bool(presented)
    tipless = set()  # stations known to be reached, but with nothing true to say about them yet
    if cleared and "second" not in stage_info:
        # Both chambers have acted (or the bill is on the President's desk), so the second chamber's station is reached.
        # Congress.gov can list the clearing step or the presentment before the second chamber's own vote, and neither
        # is what that chamber did, so the station gets no text of its own until its vote is listed.
        stage_info["second"] = stage_info.get("cleared") or stage_info["presented"]
        tipless.add("second")
    reached = [STAGES.index(s) for s in [*stage_info, *voted] if s in STAGES]
    stage = STAGES[max(reached)] if reached else "introduced"
    idx = STAGES.index(stage)

    tips = {}
    for s, (day, text) in stage_info.items():
        if s not in STAGES or s in tipless:
            continue
        tips[s] = f"{text.rstrip('.')}, {nice_date(day)}."
    if presented and "law" not in tips:
        tips["law"] = f"Presented to the President, {nice_date(presented)}."  # until it is signed or vetoed
    if (idx > STAGES.index("committee") and "committee" not in tips) \
            or (idx == STAGES.index("committee") and "committee" not in stage_info):
        tips["committee"] = "Skipped. No committee vote."
    if idx == 0 and referral and "committee" not in tips:
        tips["committee"] = f"Referred to the {referral[1]}, {nice_date(referral[0])}."  # still waiting in committee
    # A chamber's station shows the latest thing that chamber did, e.g. the House agreeing to a Senate amendment
    # rather than its earlier vote to pass the bill.
    # The President station likewise shows the President's own action, so an overridden veto reads "vetoed".
    for s, chamber in (("first", origin), ("second", other), ("law", "President")):
        if s in tips and chamber in latest:
            day, text = latest[chamber]
            tips[s] = f"{text.rstrip('.')}, {nice_date(day)}."
    return stage, events, tips, presented, origin, other, cleared


def next_step(stage, presented, origin, other, cleared):
    if stage == "second":
        if presented:
            return "Presented to the President. Awaiting a signature."
        if cleared:
            return "Next step is presentment to the President for signature."
        return "The two chambers must now agree on identical text."
    return {
        "introduced": "Waiting on committee action.",
        "committee": f"Next is a vote in the full {origin}.",
        "first": f"Next is a vote in the {other}.",
        "law": "",
    }[stage]


# -------------------------------------------------------------- build a bill
def _congress_year(day):
    """The year whose Congress and session `day` belongs to: Jan 1 and 2 still belong to the year before."""
    return day.year - 1 if (day.month, day.day) < (1, 3) else day.year


def current_congress(day):
    """The Congress sitting on `day` (each starts on January 3 of an odd year)."""
    return (_congress_year(day) - 1789) // 2 + 1


def session_year(day):
    """The calendar year of the session sitting on `day`: its vote list's dates belong to this year."""
    return _congress_year(day)


def session_of(day):
    """The session of the sitting Congress: 1 in its first year, 2 in its second."""
    return 1 if _congress_year(day) % 2 else 2


def sitting(bills, day):
    """The bills of the Congress sitting on `day`. Floor feeds and headlines about later bills that share a
    number must not be credited to a bill whose Congress has ended. An entry without "congress" counts as sitting."""
    now = current_congress(day)
    return [b for b in bills if b.get("congress", now) == now]


def congress_end(congress):
    """The day a Congress ends (noon on January 3 of the year its successor begins): a veto can no longer be overridden after it."""
    return date(1789 + 2 * congress, 1, 3)


def signing_deadline(presented):
    """The President's last day to sign or veto: the tenth day after the bill was presented, not counting Sundays."""
    day, left = presented, 10
    while left:
        day += timedelta(days=1)
        left -= day.weekday() != 6
    return day


def adjourned_for_good(congress):
    """The day both chambers had adjourned the Congress's last session, from Congress.gov's list of sessions (which
    gives a session an end date once it has adjourned). None while either still has it open, or if it cannot be read."""
    if congress not in _ADJOURNED:
        try:
            sessions = fetch(f"congress/{congress}")["congress"]["sessions"]
            ends = {s["chamber"]: s.get("endDate") for s in sessions if s["number"] >= 2}  # the first never is the last
            _ADJOURNED[congress] = date.fromisoformat(max(ends.values())) if len(ends) == 2 and all(ends.values()) else None
        except Exception as err:
            print(f"::warning::adjournment not read ({type(err).__name__}: {err})", file=sys.stderr)
            _ADJOURNED[congress] = None
    return _ADJOURNED[congress]


def window_closed(deadline, today, congress):
    """The day Congress adjourned for good, when that was before the signing window ended on `deadline` and the window
    closed long enough ago for a signature to show. Otherwise None."""
    if today <= deadline + timedelta(days=RECORD_GRACE_DAYS):
        return None
    end = adjourned_for_good(congress)
    return end if end and end < deadline else None


def pocket_vetoed(actions, sent, veto, today, congress):
    """Whether a bill presented on `sent` has been pocket vetoed: the record says so, or its window closed unsigned
    after Congress had adjourned for good. A passed date alone never counts: with Congress still meeting, the bill
    becomes law. Congress.gov can record one as an ordinary veto (H.R. 1585 in 2007), dated `veto`."""
    if any(re.match(r"Pocket Vetoed by President", a["text"], re.I) for a in actions):
        return True
    if not sent or signature_recorded(actions) or any(re.match(r"Passed (House|Senate) over veto", a["text"]) for a in actions):
        return False
    end = window_closed(signing_deadline(sent), today, congress)
    return bool(end and not (veto and veto <= end.isoformat()))


# A motion that ends any second vote: the Senate tables the motion to reconsider, the House lays it on the table
TABLED = re.compile(r"table the motion to reconsider\b.*\bfailed of passage.*\bagreed to|motion to reconsider laid on the table", re.I)


def voted_down(actions, stage, origin):
    """A chamber voted the bill down and then tabled the motion to reconsider, so it cannot vote on it again. A failed
    vote alone can be retried, as can one under suspension of the rules (two-thirds needed)."""
    for chamber in ("House", "Senate"):
        if STAGES.index(stage) >= STAGES.index("first" if chamber == origin else "second"):
            continue  # it passed this chamber in the end
        failed = [a["actionDate"] for a in actions
                  if re.match(rf"Failed of passage(?:/not agreed to)? in {chamber}", a["text"])
                  and not re.search("suspend the rules", a["text"], re.I)]
        if failed and any(a["actionDate"] >= max(failed) and TABLED.search(a["text"]) for a in actions):
            return True
    return False


def build_bill(entry, old=None, with_summary=True, today=None):
    congress, btype, number = entry["congress"], entry["type"].lower(), entry["number"]
    label, slug, default_origin = TYPES[btype]
    bill = fetch(f"bill/{congress}/{btype}/{number}")["bill"]
    actions = fetch_actions(congress, btype, number)
    stage, events, tips, presented, origin, other, cleared = analyze(bill, actions, default_origin)

    actions_url = f"https://www.congress.gov/bill/{congress}th-congress/{slug}/{number}/all-actions"
    for e in events:
        e["source"] = {"label": "Congress.gov", "url": actions_url}
    events.sort(key=lambda e: e["date"])

    today = today or date.today()
    sent = presented and date.fromisoformat(presented)
    veto = next((e for e in events if e["text"].startswith("President vetoed")), None)
    pocket = stage != "law" and pocket_vetoed(actions, sent, veto and veto["date"], today, congress)
    if pocket:
        if not veto:  # nothing is recorded: the veto happened when the window closed
            veto = {"date": signing_deadline(sent).isoformat(),
                    "source": {"label": "Congress.gov", "url": "https://www.congress.gov/days-in-session"}}
            events.append(veto)
        veto["text"] = "Pocket vetoed by the President."
        events.sort(key=lambda e: e["date"])

    latest = bill.get("latestAction") or {}
    # The "latest update" is the last step in plain language, not Congress.gov's raw last entry, which is often
    # paperwork such as "Message on Senate action sent to the House" or "Motion to reconsider laid on the table".
    last = events[-1] if events else None
    kept_summary = untitled((old or {}).get("summary", ""))
    by_hand = "summary" in ((old or {}).get("listed") or [{}])[0]  # one typed in, from before there were none
    if by_hand or undescribed(kept_summary):
        kept_summary = ""
    fetched = "" if kept_summary or not with_summary else summary_from_api(congress, btype, number)
    out = {
        "id": entry_id(entry),
        "congress": congress,
        "number": f"{label} {number}",
        "origin": origin.lower(),
        "title": bill.get("title", f"{label} {number}"),
        "summary": with_sponsor(kept_summary or fetched, sponsor_name(bill)),
        "stage": stage,
        "updated": last["date"] if last else latest.get("actionDate", ""),
        "next": next_step(stage, presented, origin, other, cleared),
        "tips": tips,
        "congressUrl": f"https://www.congress.gov/bill/{congress}th-congress/{slug}/{number}",
        "events": events,
    }
    carried = ["summaryTried"]  # still once a day for a bill that moves every run
    if kept_summary:
        carried.append("summaryLimit")
    elif not fetched:
        carried += ["longTitle", "titleTried"]  # still undescribed
    out.update({k: old[k] for k in carried if (old or {}).get(k)})
    if fetched:
        out["summaryLimit"] = SUMMARY_LIMIT
    if cleared and stage == "second":
        out["cleared"] = True  # both chambers agree on identical text
    if presented:
        out["presented"] = True  # the enrolled bill has reached the President's desk
    if signature_recorded(actions):
        out["signed"] = True
    if last:
        out["status"] = last["text"]
    elif latest.get("text"):
        out["status"] = brief(latest["text"])
    if veto and stage == "law":
        out["overridden"] = True  # the only way a vetoed bill is law
    if veto and stage != "law":
        # Vetoed and not (yet) overridden: it is not waiting on a signature any more
        out["vetoed"] = True
        out["next"] = "Congress can override a veto with a two-thirds vote in both chambers."
        # The veto is final when this Congress has ended
        if today >= congress_end(entry["congress"]):
            out["vetoFinal"] = True
            out["next"] = "The veto stands: Congress can no longer override it."
        out["tips"]["law"] = f"President vetoed the bill, {nice_date(veto['date'])}."
        if pocket:
            out["vetoFinal"] = out["pocketVetoed"] = True
            out["next"] = "The pocket veto stands: Congress would have to pass the bill again."
            out["tips"]["law"] = f"Pocket vetoed by the President, {nice_date(veto['date'])}."
    if sent and stage != "law" and not veto:  # empty once signed: no window left, only the law number to wait for
        out["signBy"] = "" if signature_recorded(actions) else signing_deadline(sent).isoformat()
    if voted_down(actions, stage, origin):
        # The station it failed to reach (drawn as the solid red station) shows the vote that stopped it.
        out["rejected"] = True
        out["next"] = "It was voted down and can't move forward."
        failed = next((e for e in reversed(events) if " voted the bill down" in e["text"]), None)
        if failed and stage != "law":
            out["tips"][STAGES[STAGES.index(stage) + 1]] = f"{failed['text'].rstrip('.')}, {nice_date(failed['date'])}."
    if stage in PAST_FIRST:
        out["voted"] = floor_days(actions)
    if not over(out):
        out["stalled"] = stalled(actions)  # "" says it was looked at, so unmarked() asks only once
    return out


def over(card):
    """Whether no chamber vote is left for this bill to be stuck on."""
    return card.get("stage") == "law" or any(card.get(k) for k in ("rejected", "vetoed", "cleared", "presented"))


# ------------------------------------------------------------------ twin records
def is_settled(b):
    """Nothing more can change for a bill that has become law. A vetoed bill is not settled: Congress can override."""
    return b["stage"] == "law"


def slim_twin(b, how):
    """The part of a built bill the page needs to draw its twin's progress line."""
    keys = ("id", "number", "origin", "title", "stage", "updated", "tips", "congressUrl", "status", "cleared", "presented", "signed",
            "signBy", "vetoed", "vetoFinal", "pocketVetoed", "overridden", "rejected", "stalled")
    return {**{k: b[k] for k in keys if k in b}, "how": how}


def known_ref(old):
    """The companion a bill already has, to refresh instead of searching again. None when it must be searched for."""
    found = old and parse_ref(old["id"])
    return {"type": found[0], "number": found[1], "how": old["how"]} if found else None


def attach_twins(watch, bills, cache, old_by_id, today, stale=()):
    """Give each bill its twin (bill["twin"]), searching for one only when none is known yet.

    A bill that has become law is frozen: it keeps the twin it had and its id goes in cache["done"]. A search or
    refresh that fails or is cut short keeps the previous twin, and its bill's id is returned. A twin whose id is in
    `stale` is built afresh rather than copied from `bills`."""
    budget = [MAX_COMPARISONS_PER_RUN]
    unfinished = set()  # ids whose search or refresh has to be tried again
    by_id = {b["id"]: b for b in bills}
    for entry in watch:
        bid = entry_id(entry)
        bill = by_id.get(bid)
        if not bill:
            continue
        old = (old_by_id.get(bid) or {}).get("twin")
        bill.pop("twin", None)
        if bid in cache["done"]:
            if old:
                bill["twin"] = old
            continue
        keep_old = False
        try:
            ref = known_ref(old) or find_twin(entry, cache, today, budget, bill["title"])
            if ref:
                other = {"congress": entry["congress"], "type": ref["type"], "number": ref["number"]}
                tid = entry_id(other)
                if old and old["id"] == tid and is_settled(old) and not miswritten(old):
                    bill["twin"] = old
                else:
                    twin = (None if tid in stale else by_id.get(tid)) or build_bill(other, None, False)
                    bill["twin"] = slim_twin(twin, ref["how"])
            if is_settled(bill):
                cache["done"].append(bid)
        except Deferred:  # not a failure: look again next run
            keep_old = True
        except Exception as err:
            print(f"::warning::{bid} twin lookup failed ({type(err).__name__}: {err}); keeping previous twin", file=sys.stderr)
            keep_old = True
        if keep_old:
            unfinished.add(bid)
            if old:
                bill["twin"] = old
    return unfinished


def prune_cache(cache, watch, bills):
    """Forget scores for pairs where no tracked bill is still in play, and frozen ids of bills no longer built."""
    ids = {entry_id(e) for e in watch}
    live = {b["id"] for b in bills if b["id"] in ids and not is_settled(b)}
    cache["pairs"] = {k: v for k, v in cache["pairs"].items() if live & set(k.split("|"))}
    cache["done"] = sorted(set(cache["done"]) & set(ids))


def load_twins():
    try:
        return json.loads(TWINS.read_text())
    except (OSError, ValueError):
        return {"pairs": {}, "done": []}


def save_twins(cache):
    text = json.dumps(cache, indent=2, sort_keys=True) + "\n"
    if not TWINS.exists() or TWINS.read_text() != text:
        TWINS.write_text(text)


# ----------------------------------------------------------- recently moved
ACTORS = ("senate", "house", "president")  # the groups under "Recently moved", in the order shown
PAST_FIRST = STAGES[STAGES.index("first"):]
# How a line of a bill's history begins when the President acted: the bill reached the desk, or was settled there
PRESIDENT_ACTED = re.compile(r"Presented to the President|President |Pocket vetoed|It became|Became law")


def acted(card):
    """{actor: the latest day it acted on the bill}, from the bill's history and its floor votes. A chamber acts when it
    votes on the bill: passing it, agreeing to the other's amendment, voting it down, a cloture vote or a vote to
    override. Referrals, committee work and paperwork between the chambers are not actions. The President acts when
    the bill is presented, signed, vetoed or becomes law, except over a veto, which is Congress's doing."""
    days = dict(card.get("voted") or {})
    for event in card.get("events", []):
        text = event["text"]
        if text.startswith(("House ", "Senate ")):
            actor = text.split()[0].lower()
        elif PRESIDENT_ACTED.match(text) and not text.endswith("over the veto."):
            actor = "president"
        else:
            continue
        days[actor] = max(event["date"], days.get(actor, ""))
    return days


def moved_order(card, counts):
    """Where a bill comes within its group: the most in the news first, then the furthest along, then by type and number."""
    furthest = (card["stage"] == "law", bool(card.get("vetoed")), bool(card.get("presented") or card.get("cleared")),
                card["stage"] == "second")
    btype, number = parse_ref(card["id"])
    return -counts.get(card["id"], 0), [not f for f in furthest], list(TYPES).index(btype), number


def moved_groups(cards, counts):
    """{actor: {chamber: {"date", "ids"}}}: for each actor, the last day it acted on a bill past its first chamber, and
    every such bill it acted on that day. `chamber` is the page's filter: "all", or the chamber the bills started in,
    each with its own last day. An actor or chamber with no such bill is left out.

    `cards` is every full card there is, one per bill."""
    past = sorted((c for c in cards if c["stage"] in PAST_FIRST), key=lambda c: moved_order(c, counts))
    days = [(c, acted(c)) for c in past]
    moved = {}
    for actor in ACTORS:
        for chamber in ("all", "house", "senate"):
            found = [(c["id"], d[actor]) for c, d in days if actor in d and chamber in ("all", c["origin"])]
            day = max((d for _, d in found), default="")
            ids = [i for i, d in found if d == day]
            if ids:
                moved.setdefault(actor, {})[chamber] = {"date": day, "ids": ids}
    return moved


def moved_cards(groups, bills, *sets):
    """The cards of the grouped bills that are not among the page's `bills`, to be published beside them, so the page
    and the app need no other file to draw the groups. `sets` hold the cards: a later set's copy wins."""
    on_page = {b["id"] for b in bills}
    wanted = {i for chambers in groups.values() for group in chambers.values() for i in group["ids"]} - on_page
    return [{k: v for k, v in c.items() if k != "listed"}
            for c in sorted(every_card(*sets), key=lambda c: c["id"]) if c["id"] in wanted]


def published_cards(listed, older):
    """The cards scripts/update_cards.py has published for the Congresses of these lists."""
    import update_cards  # here, since it imports this module
    import update_index
    cards = []
    for data, branch in ((listed, update_cards.BRANCH), (older, older and update_index.older_branch(update_cards.BRANCH, older["congress"]))):
        if data:
            published = update_index.read_published("origin", branch, update_cards.NAME) or {}
            if published.get("congress") == data["congress"]:
                cards += published["bills"]
    return cards


def every_card(*sets):
    """One card per bill: a later set's copy wins."""
    return list({c["id"]: c for cards in sets for c in cards}.values())


# ------------------------------------------------------------ the app's file
# What the job notes for itself on a card. The app reads none of it, and the news can change which cards get it first.
JOB_NOTES = ("listed", "twinPending", "summaryTried", "titleTried", "summaryLimit")


def app_path():
    """data/app/bills.json, the iPhone app's bills. It is beside the website's file."""
    return OUT.parent / "app" / "bills.json"


def load_app():
    """The app's last file, or {} when there is none to read."""
    try:
        data = json.loads(app_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def app_data(listed, older, sets, previous, cards_read):
    """What data/app/bills.json holds, bar its date: the website's data worked out as if nothing were in the news.

    `sets` hold this run's cards (a later set's copy wins) and `previous` is the app's last file. The bills are those
    home_entries picks with no news counts. One still waiting to be built takes any card there is, so that news bills
    using up a run's builds do not leave it out. When the published cards could not be read, the app's own groups
    stay, never the website's, which are in news order."""
    every = every_card(previous.get("movedCards", []), previous.get("bills", []), *sets)
    # by id, so that which set held a card never decides the order of two that tie
    pool = sorted(({k: v for k, v in c.items() if k not in JOB_NOTES} for c in every), key=lambda c: c["id"])
    by_id = {c["id"]: c for c in pool}
    bills = [by_id[i] for i in map(entry_id, home_entries(listed, {}, older)) if i in by_id]
    moved = moved_groups(pool, {}) if cards_read else previous.get("moved", {})
    lists = [x for x in (listed, older) if x]
    return {
        "source": "Congress.gov API",
        "congresses": [x["congress"] for x in lists],
        "counts": congress_counts(lists, bills),
        "moved": moved,
        "movedCards": moved_cards(moved, bills, pool),
        "bills": bills,
    }


def save_app(listed, older, sets, cards_read):
    """Write the app's file when what it holds changed or it is missing, so news alone never touches it."""
    previous = load_app()
    data = app_data(listed, older, sets, previous, cards_read)
    previous.pop("generatedAt", None)
    if previous == data:
        return
    path = app_path()
    path.parent.mkdir(exist_ok=True)
    path.write_text(as_json({"generatedAt": now_stamp(), **data}), encoding="utf-8")
    print(f"Wrote the app's file with {len(data['bills'])} bills.")


# ------------------------------------------------------------- which bills
def list_rows(listed):
    """The rows of the list of every bill, by field name, each with the list's Congress."""
    return [{"congress": listed["congress"], **dict(zip(listed["fields"], r))} for r in listed["bills"]]


def row_status(row):
    """Which of the page's counts a row of the list falls under. The list cannot tell a bill voted down."""
    if row["stage"] == "law":
        return "law"
    action = row["action"]
    if row.get("veto") or re.match(r"(Pocket )?Vetoed by President", action, re.I):
        return "vetoed"
    return "desk" if action.startswith(("Presented to President", "Signed by President", "Cleared for White House")) else row["stage"]


def card_status(bill):
    """The same for a bill on the page, which knows more."""
    for key, holds in (("law", bill["stage"] == "law"), ("rejected", bill.get("rejected")), ("vetoed", bill.get("vetoed")),
                       ("desk", bill.get("presented") or bill.get("cleared"))):
        if holds:
            return key
    return bill["stage"]


def home_entries(listed, counts, older=None):
    """The bills to build, from `listed` (the list of every bill) and `older` (the last Congress's, once there is one),
    taken together: the HOME_COUNT that moved past introduction most recently (topped up with the newest introductions
    early in a Congress), the newest HOME_COUNT of each status, and up to HOME_BUZZ others that are in the news.
    `counts` is {id: headlines this week}."""
    rows = list_rows(listed) + (list_rows(older) if older else [])
    rows.sort(key=lambda r: r["actionDate"], reverse=True)  # stable: a day's bills keep the list's order
    rows.sort(key=lambda r: r["stage"] == STAGES[0])  # bills that moved first
    home, taken = {entry_id(r): r for r in rows[:HOME_COUNT]}, {}
    for r in rows:  # newest first within each status
        status = row_status(r)
        taken[status] = taken.get(status, 0) + 1
        if taken[status] <= HOME_COUNT or r.get("veto") == "override":  # few, and counted among the vetoed
            home[entry_id(r)] = r
    news = sorted((r for r in rows if entry_id(r) not in home and counts.get(entry_id(r))),
                  key=lambda r: counts[entry_id(r)], reverse=True)
    return entries_for(news[:HOME_BUZZ] + list(home.values()))  # those in the news first, so they are built first


STATUSES = ("law", "desk", "vetoed", "second", "first", "committee", "introduced", "rejected")
SIMPLE = ("hres", "sres")  # one chamber's own resolutions: agreeing to one finishes it
CONCURRENT = ("hconres", "sconres")  # both chambers' own: they never go to the President


def congress_counts(lists, bills):
    """[{congress, law, desk, ...}] for each list of every bill, in the order given: the page's counts for the whole
    Congress, made here so that they need no download of the list. A bill on the page counts as the page has it."""
    on_page = {b["id"]: b for b in bills}
    out = []
    for listed in lists:
        count = {"congress": listed["congress"], **dict.fromkeys(STATUSES, 0), "agreed": 0, "rejectedAfterPassing": 0, "overridden": 0, "concurrent": 0}
        for row in list_rows(listed):
            bill = on_page.get(entry_id(row))
            status = card_status(bill) if bill else row_status(row)
            count[status] += 1
            count["agreed"] += status == "first" and row["type"] in SIMPLE  # also in "first"
            count["rejectedAfterPassing"] += status == "rejected" and bill["stage"] == "first"  # also in "rejected"
            overridden = (bill or {}).get("overridden") or row.get("veto") == "override"
            count["overridden"] += bool(status == "law" and overridden)  # also in "law"
            count["concurrent"] += status == "desk" and row["type"] in CONCURRENT  # also in "desk"
        out.append(count)
    return out


def buzz_counts():
    """{id: headlines this week}, as scripts/poll_buzz.py last wrote them."""
    return (read_js(ROOT / "data" / "buzz.js", "window.BUZZ = ") or {}).get("counts", {})


def entries_for(rows):
    """What to build for rows of the list."""
    return [{"congress": r["congress"], "type": r["type"], "number": r["number"]} for r in rows]


def list_lines(listed):
    """{id: [date, latest action]} as the list has each bill, for telling which changed."""
    return {entry_id(r): [r["actionDate"], r["action"]] for r in list_rows(listed)}


def followed():
    """The bills the floor pollers watch: those on the page (data/bills.js)."""
    out = []
    for b in (read_js(OUT, PREFIX) or {}).get("bills", []):
        ref = parse_ref(b.get("id"))
        if ref and ref[0] in TYPES:
            out.append({"type": ref[0], "number": ref[1], **{k: b[k] for k in ("congress", "title") if k in b}})
    return out


def list_mark(entry, bill, lines):
    """What a bill was built from: which bill, and what the list said about it and its companion. While
    this holds, the bill is not built again."""
    twin = bill.get("twin")
    return [entry, lines.get(entry_id(entry)), lines.get(twin["id"]) if twin else None]


def desk_stale(card, today, congress):
    """A card on the President's desk that the list will not bring up to date: it has no signing deadline yet, or it
    may now be a pocket veto. A passed date alone is neither, and many bills can be on the desk at once."""
    if not card.get("presented") or card.get("stage") == "law" or card.get("vetoed"):
        return False
    if "signBy" not in card:
        return True
    deadline = card["signBy"]
    return bool(deadline and window_closed(date.fromisoformat(deadline), today, congress))


def unmarked(card):
    """A card built before stalled bills were marked, with a lost vote in its history or its latest listed action."""
    if "stalled" in card or over(card):
        return False
    listed = card.get("listed")
    action = listed[1][1] if listed and listed[1] else ""
    vote = floor_vote(action)
    return bool(vote and not vote[1] or ABOUT_A_LOST_VOTE.search(action)
                or any(" voted the bill down" in e.get("text", "") for e in card.get("events", [])))


def miswritten(card, today=None):
    """A card or companion with a mistake since fixed (its title repeated in the description, a veto override or an
    unrecorded signature worded as a signature), or stale on the President's desk: built again although its bill has
    not moved."""
    today = today or date.today()
    congress = card.get("congress") or current_congress(today)
    if desk_stale(card, today, congress) or desk_stale(card.get("twin") or {}, today, congress):
        return True
    if unmarked(card):
        return True
    summary = card.get("summary", "")
    if untitled(summary) != summary:
        return True
    texts = [e.get("text", "") for e in card.get("events", [])]
    if card.get("stage") == "law" and "President vetoed the bill." in texts and not card.get("overridden"):
        return True
    claims = any(t.startswith("President signed the bill.") for t in texts + [card.get("status", "")])  # a companion has only its status
    return claims and (not card.get("signed") or "President vetoed the bill." in texts)


def to_build(entries, old_by_id, lines, limit=None):
    """(entries to build now, {id: earlier copy to keep}, ids kept although they changed). Unchanged bills are kept;
    past `limit` (HOME_BUILDS), a changed bill keeps its earlier copy and a new one waits for a later run."""
    build, keep, behind = [], {}, set()
    moved, corrections = [], []  # bills that changed go first: correcting a card must not hold them up
    for entry in entries:
        name = entry_id(entry)
        old = old_by_id.get(name)
        if not old or old.get("listed") != list_mark(entry, old, lines):
            moved.append(entry)
        elif miswritten(old):
            corrections.append(entry)
        else:
            keep[name] = dict(old)  # a copy, so a repeated companion search cannot hide its change
    for entry in moved + corrections:
        name = entry_id(entry)
        old = old_by_id.get(name)
        if len(build) < (limit or HOME_BUILDS):
            build.append(entry)
        elif old:
            keep[name] = dict(old)
            behind.add(name)
    return build, keep, behind


# The sponsor line with_sponsor() adds, not a description that happens to say "Sponsored by"
SPONSOR_LINE = re.compile(r"Sponsored by (?:Rep|Sen|Del|Resident)\b.*\([A-Z]+-[A-Z]{2}\)[^()]*$")


def describe(bills, today):
    """Ask again for the descriptions Congress.gov had not written yet, or wrote about an early draft, and for those
    saved shorter than SUMMARY_LIMIT: one request per such bill, once a day. An early draft's stays until there is one
    about the bill. A bill with no description at all also gets its official long title, to show in its place."""
    asked = lengthened = titled = 0
    for bill in bills:
        ref = parse_ref(bill["id"])
        if not ref:
            continue
        summary = bill.get("summary", "")
        wanted = undescribed(summary) or about_a_draft(summary)
        longer = not wanted and bill.get("summaryLimit") != SUMMARY_LIMIT
        if (wanted and asked < DESCRIBE_PER_RUN or longer and lengthened < LENGTHEN_PER_RUN) \
                and bill.get("summaryTried") != today:
            asked += wanted
            lengthened += longer
            text = summary_from_api(bill.get("congress"), *ref)
            if text and not about_a_draft(text):
                who = summary if summary.startswith("Sponsored by ") else (SPONSOR_LINE.search(summary) or [""])[0]
                bill["summary"] = f"{text} {who}".strip()
                bill["summaryLimit"] = SUMMARY_LIMIT
            bill["summaryTried"] = today
        if not undescribed(bill.get("summary", "")):
            bill.pop("longTitle", None)
            bill.pop("titleTried", None)
        elif "longTitle" not in bill and bill.get("titleTried") != today and titled < TITLES_PER_RUN:
            titled += 1
            title = official_title(bill.get("congress"), *ref)
            if title:
                bill["longTitle"] = title
            bill["titleTried"] = today


# ------------------------------------------------------------------ building
def refresh(entries, previous, lines, cache, limit=None):
    """The bills for `entries`, in their order, or None when building them failed across the board. `previous` is the
    last run's bills and `lines` what the list says now (None without a list: everything is built). `cache` is the
    companion cache, updated in place."""
    old_by_id = {b["id"]: b for b in previous}

    def load(entry):
        name = entry_id(entry)
        old = old_by_id.get(name)
        try:
            bill = build_bill(entry, old)
            print(f"ok     {name}: {bill['stage']}")
            return bill, False
        except Exception as err:  # keep the old data rather than drop the bill
            print(f"::warning::{name} failed ({type(err).__name__}: {err}); keeping previous data", file=sys.stderr)
            return (dict(old) if old else None), True  # a copy, so attaching twins cannot hide a change from the comparison

    build, kept, behind = entries, {}, set()
    if lines is not None:
        build, kept, behind = to_build(entries, old_by_id, lines, limit)
    # Bills are independent, so fetch them side by side. map() keeps their order.
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(load, build))
    built = {entry_id(e): b for e, (b, _) in zip(build, results) if b}
    found = {**kept, **built}
    bills = [found[entry_id(e)] for e in entries if entry_id(e) in found]
    failed_ids = {entry_id(e) for e, (_, failed) in zip(build, results) if failed}
    if len(failed_ids) == len(build) >= 3 or (build and lines is None and len(failed_ids) == len(build)):
        return None  # with a list, one or two bad bills are not an outage

    # kept bills whose companion search did not finish are searched again, without building them again
    search = build + [e for e in entries if kept.get(entry_id(e), {}).get("twinPending") and entry_id(e) not in behind]
    today = date.today().isoformat()
    unfinished = attach_twins(search, bills, cache, old_by_id, today, stale=behind | failed_ids)
    if lines is not None:
        describe(bills, today)
        for entry in search:
            bill = found.get(entry_id(entry))
            if not bill:
                continue
            bill.pop("twinPending", None)
            if bill["id"] in failed_ids:
                bill.pop("listed", None)  # try again next run
                continue
            bill["listed"] = list_mark(entry, bill, lines)
            if bill["id"] in unfinished:
                bill["twinPending"] = True
    prune_cache(cache, entries, bills)
    return bills


# --------------------------------------------------------------------- main
def now_stamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_previous():
    return read_js(OUT, PREFIX) or {"bills": []}


def main(argv):
    code = run(argv)
    mirror_json(OUT, PREFIX)  # the app's JSON copy, caught up even when nothing changed
    return code


def run(argv):
    global OFFLINE_DIR
    forget_fetches()
    if "--offline" in argv:
        OFFLINE_DIR = argv[argv.index("--offline") + 1]
    elif not os.environ.get("CONGRESS_API_KEY", "").strip():
        print("CONGRESS_API_KEY is not set. Get a free key at https://api.congress.gov/sign-up/", file=sys.stderr)
        return 1

    previous = load_previous()
    listed = older = None
    cards = []  # the published ones; None when they could not be read
    if OFFLINE_DIR:  # the saved responses cover the bills already on the page
        entries = followed()
    else:
        import update_index  # here, since it imports this module
        try:
            listed, older = (update_index.read_lists("origin") + [None, None])[:2]
        except (subprocess.CalledProcessError, ValueError) as err:  # keep the page as it is
            print(f"::error::Could not read the list of bills ({type(err).__name__})", file=sys.stderr)
            return 1
        entries = home_entries(listed, buzz_counts(), older) if listed else []
        if not entries:  # no list yet, or the first days of a Congress
            print("No bills in the list yet; the page is left as it is.")
            return 0
    cache = load_twins()
    lines = {**(list_lines(older) if older else {}), **list_lines(listed)} if listed else None
    bills = refresh(entries, previous.get("bills", []), lines, cache)
    if bills is None:
        print("Every bill failed to update, so nothing was written.", file=sys.stderr)
        return 1
    save_twins(cache)

    # the Congresses search reads, so the page can name them before it shows one of their bills
    congresses = [x["congress"] for x in (listed, older) if x] if listed else previous.get("congresses", [])
    counts = congress_counts([x for x in (listed, older) if x], bills) if listed else previous.get("counts", [])
    if listed:
        try:
            cards = published_cards(listed, older)
        except (subprocess.CalledProcessError, ValueError) as err:  # the groups stay as they were
            print(f"::warning::cards not read ({type(err).__name__}); Recently moved is left as it was", file=sys.stderr)
            cards = None
    # the last run's cards first, so a bill that just left the page keeps one until it is published again
    sets = [previous.get("movedCards", []), cards or [], previous.get("bills", []), bills]
    moved = previous.get("moved", {}) if cards is None else moved_groups(every_card(*sets), buzz_counts())
    extra = moved_cards(moved, bills, *sets)
    if listed:  # before the check below: the app's file can need writing when the website's does not
        save_app(listed, older, sets, cards is not None)
    if (bills, congresses, counts, moved, extra) == (previous.get("bills"), previous.get("congresses", []),
            previous.get("counts", []), previous.get("moved", {}), previous.get("movedCards", [])):
        print("No changes.")
        return 0

    data = {
        "generatedAt": now_stamp(),
        "source": "Congress.gov API",
        "congresses": congresses,
        "counts": counts,
        "moved": moved,
        "movedCards": extra,
        "bills": bills,
    }
    header = "/* AUTO-GENERATED by scripts/update_bills.py. Do not edit by hand. */\n"
    OUT.write_text(header + PREFIX + json.dumps(data, indent=2, ensure_ascii=True) + ";\n")
    print(f"Wrote {OUT.relative_to(ROOT)} with {len(bills)} bills.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
