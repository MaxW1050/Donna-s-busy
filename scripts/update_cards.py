#!/usr/bin/env python3
"""Full cards for the bills search turns up: every one past introduction that is not already on the home page.

They are one file, cards.json, on the bill-cards branch, which holds a single commit that each change replaces. The
page fetches it when someone first searches. Only bills whose line in the list changed are asked for again.
A finished Congress's cards stay on bill-cards-119 (and so on), updated as long as its list is.
Standard library only.

    CONGRESS_API_KEY=... python3 scripts/update_cards.py
"""
import json
import os
import subprocess
import sys
from datetime import date, datetime, timezone

import update_bills as ub
import update_index as ui

BRANCH = "bill-cards"
NAME = "cards.json"
CARD_BUILDS = 60  # most built in one run, about 25 minutes of requests
CARD_BATCH = 20  # published after each, so a run that times out keeps what it did


def wanted(listed, on_home):
    """Entries for the bills that get a card, newest action first."""
    rows = [r for r in ub.list_rows(listed)
            if r["stage"] != ub.STAGES[0] and ub.entry_id(r) not in on_home]
    rows.sort(key=lambda r: r["actionDate"], reverse=True)
    return ub.entries_for(rows)


def save(data, branch):
    ui.publish(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n", "origin", branch, NAME)


def fill(listed, published, branch, on_home, batches):
    """Build and publish the cards of one list onto `branch`, at most `batches` batches of them. Returns the batches
    left, or None when it failed."""
    entries = wanted(listed, on_home)
    if not entries:  # no list yet, or the first days of a Congress
        print(f"No bills of the {listed['congress']}th Congress need a card.")
        return batches
    # another Congress's cards are other bills, so they are not carried over
    old = published if published and published.get("congress") == listed["congress"] else {"bills": []}
    done, saved = old["bills"], old.get("twins")
    cache = json.loads(json.dumps(saved or {"pairs": {}, "done": []}))  # a copy, so a change shows
    # text comparisons the home job already made are not downloaded again
    cache["pairs"] = {**ub.load_twins()["pairs"], **cache["pairs"]}
    while batches:
        bills = ub.refresh(entries, done, ub.list_lines(listed), cache, CARD_BATCH)
        if bills is None:
            print("Every bill failed to update, so nothing more was published.", file=sys.stderr)
            return None
        if bills == done and cache == saved:
            break
        data = {"congress": listed["congress"], "generatedAt": datetime.now(timezone.utc).strftime(ui.STAMP),
                "bills": bills, "twins": cache}
        try:
            save(data, branch)
        except subprocess.CalledProcessError as err:
            print(f"::error::The cards were not published ({err.stderr.strip()})", file=sys.stderr)
            return None
        print(f"Published {len(bills)} of {len(entries)} cards to {branch}.")
        done, saved = bills, json.loads(json.dumps(cache))
        batches -= 1
    return batches


def main(day=None):
    if not os.environ.get("CONGRESS_API_KEY", "").strip():
        print("CONGRESS_API_KEY is not set. Get a free key at https://api.congress.gov/sign-up/", file=sys.stderr)
        return 1
    day = day or date.today()
    ub.forget_fetches()
    try:
        listed = ui.read_published("origin")
        if not listed:
            print("No bills need a card.")
            return 0
        published = ui.read_published("origin", BRANCH, NAME)
        older = listed["congress"] - 1
        old_branch = ui.older_branch(BRANCH, older)
        # the first run of a new Congress saves the last one's cards, before they are replaced
        if published and published.get("congress") == older and ui.read_published("origin", old_branch, NAME) is None:
            save(published, old_branch)
        older_listed = older_cards = None
        if older >= ub.FIRST_CONGRESS and ui.late_actions_due(older, day):
            older_listed = ui.read_published("origin", ui.older_branch(ui.BRANCH, older))
            older_cards = ui.read_published("origin", old_branch, NAME)
    except (subprocess.CalledProcessError, ValueError) as err:  # keep the cards as they are
        print(f"::error::Could not read or save the published files ({type(err).__name__})", file=sys.stderr)
        return 1
    batches = CARD_BUILDS // CARD_BATCH
    if older_listed:  # few change, so they go first
        # Its bills on the home page too: they can drop off it after these cards have stopped updating
        batches = fill(older_listed, older_cards, old_branch, set(), batches)
    if batches is not None:
        home = (ub.read_js(ub.OUT, ub.PREFIX) or {}).get("bills", [])
        batches = fill(listed, published, BRANCH, {b["id"] for b in home}, batches)
    return 1 if batches is None else 0


if __name__ == "__main__":
    sys.exit(main())
