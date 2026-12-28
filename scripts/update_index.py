#!/usr/bin/env python3
"""Publish a list of every bill in the sitting Congress, for search.

The list is one file, index.json, on the bill-index branch, which holds a single commit that each change replaces.
Everything is downloaded once, when there is no list yet or a new Congress starts. After that a run asks Congress.gov
only for bills updated since the last published list.
Two things a bill's latest action can hide are read separately: which bills became law (later paperwork, such as a
report filed afterwards, becomes the latest action) and which were vetoed. A vetoed or pocket vetoed row carries a
seventh value, "veto" or "pocket". A law carries "override" if it was vetoed, or "" once checked and not: each law's
history is read once for this, a few per run.
When a new Congress starts, the finished list stays published on bill-index-119 (and so on), and keeps being updated
until January 31, so a late signature or veto still reaches it.
Nothing is published when the download fails or looks short. Standard library only.

    CONGRESS_API_KEY=... python3 scripts/update_index.py             # publish to origin
    CONGRESS_API_KEY=... python3 scripts/update_index.py --out FILE  # read and write FILE, publish nothing
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import update_bills as ub

BRANCH = "bill-index"
NAME = "index.json"
FIELDS = ["type", "number", "title", "actionDate", "action", "stage", "veto"]
PAGE = 250  # the most the API gives at once
PAUSE = 0.5  # seconds between pages
LAW_CHECKS = 40  # the most laws a run reads the history of, looking for an overridden veto
STAMP = "%Y-%m-%dT%H:%M:%SZ"
REPO = ub.ROOT  # where git runs; its saved sign-in is what lets the job push


# ------------------------------------------------------------ stage
def stage_of(btype, text):
    """The station a bill has reached, judged from its latest action alone. Says "introduced" when the line does not
    show more; merging keeps the furthest station seen."""
    origin = ub.TYPES[btype][2]
    other = "Senate" if origin == "House" else "House"

    def passed_by(chamber):
        return "first" if chamber == origin else "second"

    if re.match(r"Became (Public|Private) Law", text):
        return "law"
    if re.match(r"(Presented to President|Signed by President|(?:Pocket )?[Vv]etoed by President|Resolving differences)", text):
        return "second"
    # One chamber having the bill means the other passed it.
    m = re.match(r"Received in the (House|Senate)", text)
    if m:
        return passed_by("Senate" if m[1] == "House" else "House")
    if text.startswith("Held at the desk"):
        return "first"
    m = re.match(r"(?:Passed|Passed/agreed to in|Message on) (House|Senate)", text) \
        or re.search(r"(?:[Rr]esolution agreed to in|considered passed) (?:the )?(House|Senate)", text) \
        or re.match(r"(?:Submitted|Introduced) in the (House|Senate), .*(?:agreed to|passed)", text)
    if m:
        return passed_by(m[1])
    if re.match(r"(Motion to reconsider laid on the table Agreed|On agreeing to the resolution Agreed)", text):
        return passed_by("House")
    m = re.match(r"(Read (?:the second time|twice)\. )?Placed on (?:the )?(Senate Legislative|Union|House) Calendar", text)
    if m:
        chamber = "Senate" if m[2] == "Senate Legislative" else "House"
        if chamber != origin:
            return "first"  # there, so the origin chamber passed it
        return "introduced" if m[1] else "committee"  # "Read twice" at home: put there without a committee
    if re.match(r"(Reported\b|Rules Committee Resolution .* Reported)", text) \
            or re.search(r"ordered to be reported|discharged (by|from)", text, re.I):
        return "committee"
    return ub.vote_step(text, origin) or "introduced"


# ------------------------------------------------------------ building
def download(congress, since, fetch, page, pause):
    """Every bill of `congress`, or only those updated since `since`. Raises ValueError when some are missing."""
    params = {"limit": page}  # no "sort": dates tie, so sorted pages repeat some bills and skip others
    if since:
        params["fromDateTime"] = since
    bills, offset = [], 0
    while True:
        data = fetch(f"bill/{congress}", offset=offset, **params)
        got, count = data["bills"], data["pagination"]["count"]
        bills += got
        offset += page
        if not got or offset >= count:
            break
        time.sleep(pause)
    unique = len({(b["type"], b["number"]) for b in bills})
    if unique < 0.999 * count:  # a few can move between pages while downloading
        raise ValueError(f"got {unique} of {count} bills")
    return bills


def to_row(bill, old):
    """One list entry. Its stage never moves back from the one `old` had."""
    btype = bill["type"].lower()
    latest = bill.get("latestAction") or {}
    text = latest.get("text") or ""
    stage = stage_of(btype, text)
    if old:
        stage = max(stage, old[5], key=ub.STAGES.index)
    row = [btype, int(bill["number"]), bill.get("title") or "", latest.get("actionDate") or "", text, stage]
    veto = re.match(r"(Pocket )?[Vv]etoed by President", text)
    if veto:
        return row + ["pocket" if veto[1] else "veto"]
    if text.startswith("Signed by President"):
        return row  # a signature ends any veto mark
    return row + (old[6:] if old else [])


# Latest actions that can follow a veto without saying there was one: an override vote that failed, or its paperwork
AFTER_VETO = re.compile(r"veto|objections of the President|notify the Senate of the action of the House", re.I)


def mark_laws(rows, congress, fetch, page, pause):
    """Set the stage of every bill on Congress.gov's list of this Congress's laws."""
    offset = 0
    while True:
        data = fetch(f"law/{congress}", offset=offset, limit=page)
        for bill in data["bills"]:
            key = (bill["type"].lower(), int(bill["number"]))
            if key in rows:
                mark = rows[key][6:]  # nothing else matters once it is law, but whether it was vetoed on the way
                mark = ["override"] if mark == ["veto"] else mark if mark in (["override"], [""]) else []
                rows[key] = rows[key][:5] + ["law"] + mark
        offset += page
        if not data["bills"] or offset >= data["pagination"]["count"]:
            return
        time.sleep(pause)


def mark_vetoes(rows, congress, today, fetch, pause):
    """Mark the vetoes that a row's latest action does not show."""
    for key, row in rows.items():
        if row[5] == "law" or row[6:]:
            continue
        veto = None
        if AFTER_VETO.search(row[4]):
            time.sleep(pause)
            actions = ub.worded(fetch(f"bill/{congress}/{key[0]}/{key[1]}/actions", limit=250)["actions"])
            if any(re.match(r"(Pocket )?Vetoed by President", a["text"], re.I) for a in actions):
                veto = "veto"
        # still "presented" after the window closed on an adjourned Congress: it was not signed, and cannot become law
        elif row[4].startswith("Presented to President") and row[3] \
                and ub.window_closed(ub.signing_deadline(date.fromisoformat(row[3])), today, congress):
            veto = "pocket"
        if veto:
            rows[key] = row[:5] + ["second", veto]


def mark_overrides(rows, congress, fetch, pause):
    """Mark each law not yet checked: was it vetoed, and so passed over the veto? The newest are read first."""
    unchecked = sorted((key for key, row in rows.items() if row[5] == "law" and not row[6:]),
                       key=lambda key: rows[key][3], reverse=True)
    for key in unchecked[:LAW_CHECKS]:
        time.sleep(pause)
        actions = ub.worded(fetch(f"bill/{congress}/{key[0]}/{key[1]}/actions", limit=250)["actions"])
        vetoed = any(re.search(r"^Vetoed by President|over veto", a["text"], re.I) for a in actions)
        rows[key] = rows[key][:6] + ["override" if vetoed else ""]


def build(previous, congress, now, fetch, page=PAGE, pause=PAUSE):
    """The new list, or None when there is nothing to publish. `previous` is the published list, or None."""
    if previous and previous.get("congress") != congress:
        previous = None
    old = {(r[0], r[1]): r for r in previous["bills"]} if previous else {}
    since = None
    made = None
    if previous:
        made = datetime.strptime(previous["generatedAt"], STAMP).replace(tzinfo=timezone.utc)
        since = (made - timedelta(days=1)).strftime(STAMP)

    rows = dict(old)
    for bill in download(congress, since, fetch, page, pause):
        if bill["type"].lower() in ub.TYPES:
            key = (bill["type"].lower(), int(bill["number"]))
            rows[key] = to_row(bill, old.get(key))
    for key, row in rows.items():  # rows already published are judged again, in case the rules have changed
        stage = max(row[5], stage_of(key[0], row[4]), key=ub.STAGES.index)
        if stage != row[5]:
            rows[key] = row[:5] + [stage] + row[6:]
    for mark, args in ((mark_laws, (rows, congress, fetch, page, pause)),
                       (mark_vetoes, (rows, congress, now.date(), fetch, pause)),
                       (mark_overrides, (rows, congress, fetch, pause))):
        try:
            mark(*args)
        except Exception as err:  # the list is still published; the next run tries again
            print(f"::warning::{mark.__name__} failed ({type(err).__name__}: {err})", file=sys.stderr)
    # republished after a quiet day anyway, so the next download starts from today rather than from the last change
    if rows == old and (made is None or now - made < timedelta(days=1)):
        return None
    return {"congress": congress, "generatedAt": now.strftime(STAMP),
            "fields": FIELDS, "bills": [rows[k] for k in sorted(rows)]}


def render(index):
    """The list as JSON text with one bill to a line."""
    def dump(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    head = "".join(f"{dump(k)}:{dump(v)},\n" for k, v in index.items() if k != "bills")
    return "{" + head + '"bills":[\n' + ",\n".join(dump(r) for r in index["bills"]) + "\n]}\n"


# ------------------------------------------------------------ publishing
def _git(*args, text=None):
    env = dict(os.environ)
    for role in ("AUTHOR", "COMMITTER"):
        env.setdefault(f"GIT_{role}_NAME", "github-actions[bot]")
        env.setdefault(f"GIT_{role}_EMAIL", "41898282+github-actions[bot]@users.noreply.github.com")
    return subprocess.run(["git", *args], cwd=REPO, input=text, env=env, check=True,
                          capture_output=True, encoding="utf-8").stdout


def read_published(remote, branch=BRANCH, name=NAME):
    """The file on the branch, or None when there is no branch yet. Raises when the remote cannot be read."""
    if not _git("ls-remote", "--heads", remote, branch).strip():
        return None
    _git("fetch", "-q", remote, branch)  # one commit, so no --depth: that makes later pushes fail
    return json.loads(_git("show", f"FETCH_HEAD:{name}"))


def publish(text, remote, branch=BRANCH, name=NAME):
    """Make `text` the branch's only file, in its only commit. The working tree is not touched."""
    blob = _git("hash-object", "-w", "--stdin", text=text).strip()
    tree = _git("mktree", text=f"100644 blob {blob}\t{name}\n").strip()
    commit = _git("commit-tree", tree, "-m", f"Replace {name}").strip()
    _git("push", "-q", "--force", remote, f"{commit}:refs/heads/{branch}")


def older_branch(branch, congress):
    """Where a finished Congress's file stays published."""
    return f"{branch}-{congress}"


def late_actions_due(older, day):
    """Whether Congress `older` is still updated on `day`: through January 31 after it ends, while bills it sent to
    the President can still be signed or vetoed."""
    return day <= date(ub.congress_end(older).year, 1, 31)


def read_lists(remote):
    """The published lists, the sitting Congress's first and then the last one's when there is one; [] before any."""
    current = read_published(remote)
    if current is None:
        return []
    congress = current["congress"] - 1
    older = read_published(remote, older_branch(BRANCH, congress)) if congress >= ub.FIRST_CONGRESS else None
    return [current, older] if older else [current]


def update(day, now, remote, fetch, pause=PAUSE):
    """Bring the published lists up to date. Returns how many bills each published list holds."""
    congress = ub.current_congress(day)
    listed = read_published(remote)
    done = []

    def put(index, branch):
        publish(render(index), remote, branch)
        done.append(len(index["bills"]))

    index = build(listed, congress, now, fetch, pause=pause)
    if index is not None:
        if listed and listed["congress"] < congress:
            put(listed, older_branch(BRANCH, listed["congress"]))  # saved before it is replaced
        put(index, BRANCH)
    older = congress - 1
    if late_actions_due(older, day):
        # until the new Congress has a bill, the old list is still the one in place
        branch = BRANCH if index is None and listed and listed["congress"] == older else older_branch(BRANCH, older)
        previous = listed if branch == BRANCH else read_published(remote, branch)
        late = previous and build(previous, older, now, fetch, pause=pause)
        if late:
            put(late, branch)
    return done


def main(argv):
    if not os.environ.get("CONGRESS_API_KEY", "").strip():
        print("CONGRESS_API_KEY is not set. Get a free key at https://api.congress.gov/sign-up/", file=sys.stderr)
        return 1
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
    try:
        if out:
            previous = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
            index = build(previous, ub.current_congress(date.today()), datetime.now(timezone.utc), ub.fetch)
            done = [] if index is None else [len(index["bills"])]
            if index is not None:
                out.write_text(render(index), encoding="utf-8")
        else:
            done = update(date.today(), datetime.now(timezone.utc), "origin", ub.fetch)
    except Exception as err:  # the published list stays as it was
        detail = err.stderr.strip() if isinstance(err, subprocess.CalledProcessError) else err
        print(f"::error::The bill list was not updated ({type(err).__name__}: {detail})", file=sys.stderr)
        return 1
    if not done:
        print("No changes.")
    for count in done:
        print(f"{'Wrote' if out else 'Published'} {count} bills.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
