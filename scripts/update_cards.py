#!/usr/bin/env python3
"""Full cards for the bills search turns up: those past introduction with action in the last CARD_DAYS days that are
not already on the home page.

They are one file, cards.json, on the bill-cards branch, which holds a single commit that each change replaces. The
page fetches it when someone first searches. Only bills whose line in the list changed are asked for again.
Standard library only.

    CONGRESS_API_KEY=... python3 scripts/update_cards.py
"""
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone

import update_bills as ub
import update_index as ui

BRANCH = "bill-cards"
NAME = "cards.json"
CARD_DAYS = 30
CARD_BUILDS = 60  # most built in one run, about 25 minutes of requests
CARD_BATCH = 20  # published after each, so a run that times out keeps what it did


def wanted(listed, on_home, watch, today):
    """Entries for the bills that get a card, newest action first."""
    since = (today - timedelta(days=CARD_DAYS)).isoformat()
    rows = [r for r in ub.list_rows(listed)
            if r["stage"] != ub.STAGES[0] and r["actionDate"] >= since and ub.entry_id(r) not in on_home]
    rows.sort(key=lambda r: r["actionDate"], reverse=True)
    return ub.entries_for(rows, listed["congress"], watch)


def main():
    if not os.environ.get("CONGRESS_API_KEY", "").strip():
        print("CONGRESS_API_KEY is not set. Get a free key at https://api.congress.gov/sign-up/", file=sys.stderr)
        return 1
    ub.forget_fetches()
    try:
        listed = ui.read_published("origin")
        published = ui.read_published("origin", BRANCH, NAME)
    except (subprocess.CalledProcessError, ValueError) as err:  # keep the cards as they are
        print(f"::error::Could not read the published files ({type(err).__name__})", file=sys.stderr)
        return 1
    congress = listed["congress"] if listed else None
    on_home = {b["id"] for b in (ub.read_js(ub.OUT, ub.PREFIX) or {}).get("bills", []) if b.get("congress", congress) == congress}
    watch = json.loads(ub.WATCHLIST.read_text())["bills"]
    entries = wanted(listed, on_home, watch, date.today()) if listed else []
    if not entries:  # no list yet, or the first days of a Congress
        print("No bills need a card.")
        return 0
    # last Congress's cards share numbers with this one's bills, so they are not carried over
    old = published if published and published.get("congress") == listed["congress"] else {"bills": []}
    done, saved = old["bills"], old.get("twins")
    cache = json.loads(json.dumps(saved or {"pairs": {}, "done": []}))  # a copy, so a change shows
    # text comparisons the home job already made are not downloaded again
    cache["pairs"] = {**ub.load_twins()["pairs"], **cache["pairs"]}
    for _ in range(CARD_BUILDS // CARD_BATCH):
        bills = ub.refresh(entries, done, ub.list_lines(listed), cache, CARD_BATCH)
        if bills is None:
            print("Every bill failed to update, so nothing more was published.", file=sys.stderr)
            return 1
        if bills == done and cache == saved:
            break
        data = {"congress": listed["congress"], "generatedAt": datetime.now(timezone.utc).strftime(ui.STAMP),
                "bills": bills, "twins": cache}
        try:
            ui.publish(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n", "origin", BRANCH, NAME)
        except subprocess.CalledProcessError as err:
            print(f"::error::The cards were not published ({err.stderr.strip()})", file=sys.stderr)
            return 1
        print(f"Published {len(bills)} of {len(entries)} cards.")
        done, saved = bills, json.loads(json.dumps(cache))
    return 0


if __name__ == "__main__":
    sys.exit(main())
