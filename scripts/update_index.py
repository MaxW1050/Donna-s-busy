#!/usr/bin/env python3
"""Publish a list of every bill in the sitting Congress, for search.

The list is one file, index.json, on the bill-index branch, which holds a single commit that each change replaces.
A run asks Congress.gov only for bills updated since the last published list, and downloads everything once a week.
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
FIELDS = ["type", "number", "title", "actionDate", "action", "stage"]
PAGE = 250  # the most the API gives at once
PAUSE = 0.5  # seconds between pages
FULL_EVERY = timedelta(days=7)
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
    if re.match(r"(Presented to President|Vetoed by President|Resolving differences)", text):
        return "second"
    # One chamber having the bill means the other passed it.
    m = re.match(r"Received in the (House|Senate)", text)
    if m:
        return passed_by("Senate" if m[1] == "House" else "House")
    if text.startswith("Held at the desk"):
        return "first"
    m = re.match(r"(?:Passed|Passed/agreed to in|Message on) (House|Senate)", text) \
        or re.search(r"(?:agreed to in|considered passed) (?:the )?(House|Senate)", text) \
        or re.match(r"(?:Submitted|Introduced) in the (House|Senate), .*(?:agreed to|passed)", text)
    if m:
        return passed_by(m[1])
    if re.match(r"(Motion to reconsider laid on the table Agreed|On agreeing to the resolution Agreed)", text):
        return passed_by("House")
    m = re.match(r"Placed on (?:the )?(Senate Legislative|Union|House) Calendar", text)
    if m:
        chamber = "Senate" if m[1] == "Senate Legislative" else "House"
        return "committee" if chamber == origin else "first"  # there, so the origin chamber passed it
    if re.match(r"(Reported\b|Rules Committee Resolution .* Reported)", text) \
            or re.search(r"ordered to be reported|discharged (by|from)", text, re.I):
        return "committee"
    return "introduced"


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
    return [btype, int(bill["number"]), bill.get("title") or "", latest.get("actionDate") or "", text, stage]


def build(previous, congress, now, fetch, page=PAGE, pause=PAUSE):
    """The new list, or None when no bill changed. `previous` is the published list, or None."""
    if previous and previous.get("congress") != congress:
        previous = None
    old = {(r[0], r[1]): r for r in previous["bills"]} if previous else {}
    full_at = previous and datetime.strptime(previous["fullAt"], STAMP).replace(tzinfo=timezone.utc)
    full = not previous or now - full_at >= FULL_EVERY
    since = None
    if not full:
        made = datetime.strptime(previous["generatedAt"], STAMP).replace(tzinfo=timezone.utc)
        since = (made - timedelta(days=1)).strftime(STAMP)

    rows = {} if full else dict(old)
    for bill in download(congress, since, fetch, page, pause):
        if bill["type"].lower() in ub.TYPES:
            key = (bill["type"].lower(), int(bill["number"]))
            rows[key] = to_row(bill, old.get(key))
    if len(rows) < 0.95 * len(old):
        raise ValueError(f"only {len(rows)} bills, the published list has {len(old)}")
    # An unchanged list is still published after a full download, so the next one is a week away.
    if previous and not full and rows == old:
        return None
    if not rows and not previous:
        return None
    stamp = now.strftime(STAMP)
    return {"congress": congress, "generatedAt": stamp, "fullAt": stamp if full else previous["fullAt"],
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


def read_published(remote):
    """The list on the branch, or None when there is no branch yet. Raises when the remote cannot be read."""
    if not _git("ls-remote", "--heads", remote, BRANCH).strip():
        return None
    _git("fetch", "-q", remote, BRANCH)  # one commit, so no --depth: that makes later pushes fail
    return json.loads(_git("show", f"FETCH_HEAD:{NAME}"))


def publish(text, remote):
    """Make `text` the branch's only file, in its only commit. The working tree is not touched."""
    blob = _git("hash-object", "-w", "--stdin", text=text).strip()
    tree = _git("mktree", text=f"100644 blob {blob}\t{NAME}\n").strip()
    commit = _git("commit-tree", tree, "-m", "Replace the bill list").strip()
    _git("push", "-q", "--force", remote, f"{commit}:refs/heads/{BRANCH}")


def main(argv):
    if not os.environ.get("CONGRESS_API_KEY", "").strip():
        print("CONGRESS_API_KEY is not set. Get a free key at https://api.congress.gov/sign-up/", file=sys.stderr)
        return 1
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
    try:
        if out:
            previous = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
        else:
            previous = read_published("origin")
        index = build(previous, ub.current_congress(date.today()), datetime.now(timezone.utc), ub.fetch)
        if index is None:
            print("No changes.")
            return 0
        if out:
            out.write_text(render(index), encoding="utf-8")
        else:
            publish(render(index), "origin")
    except Exception as err:  # the published list stays as it was
        detail = err.stderr.strip() if isinstance(err, subprocess.CalledProcessError) else err
        print(f"::error::The bill list was not updated ({type(err).__name__}: {detail})", file=sys.stderr)
        return 1
    print(f"{'Wrote' if out else 'Published'} {len(index['bills'])} bills.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
