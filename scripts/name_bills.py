#!/usr/bin/env python3
"""Nicknames for the bills that have a full card ("farm bill"), so headlines that use them are counted.

Each new or retitled bill is sent once to the watcher (worker/src/names.js), which asks an AI model on Cloudflare
what headlines would call it. A suggestion is kept only if clean() accepts it, and a name several bills claim goes to
the ones furthest along (a law only for LAW_DAYS after enactment, then a live bill). Writes data/names.json. Any failure leaves the file as it was: counting goes on without.

The job proves who it is with GitHub's own signed token (the workflow needs `id-token: write`).

Usage:
  WATCHER_URL=https://... python3 scripts/name_bills.py
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import update_bills as ub  # noqa: E402
import update_index  # noqa: E402
from poll_buzz import words  # noqa: E402
from poll_wires import github_token  # noqa: E402

OUT = ub.ROOT / "data" / "names.json"
BATCH = 20  # bills per request (the watcher takes no more)
PER_RUN = 40  # keeps the model well inside Cloudflare's free daily allowance
KINDS = ("bill", "act")
LAW_DAYS = 30  # how long after enactment a law still outranks live bills for a shared name
# words that say what kind of bill, not which one: a name made only of these would count unrelated news
BROAD = set("""a an and of for the to on in new national american federal public bipartisan bill act law jobs job
affordability affordable permitting protection security funding spending reform health food safety relief support
improvement modernization accountability transparency emergency energy child children family crime database wildfire
mitigation broadband internet veteran veterans employment readiness education school housing water land wildlife
animal border immigration trade tax worker labor business science technology rural research memorial""".split())


def stem(word):
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def clean(names, title, summary):
    """The suggestions safe to count by: 2 to 4 words ending in "bill" or "act", made of the bill's own words, at
    least one of which says which bill it is. One that opens the title is kept with the next title word too."""
    opening = words(title)
    own = {stem(w) for w in words(f"{title} {summary}")}
    out = []
    for name in names if isinstance(names, list) else []:
        said = words(name) if isinstance(name, str) else []
        if (2 <= len(said) <= 4 and said[-1] in KINDS and len(" ".join(said)) >= 8
                and all(stem(w) in own for w in said[:-1]) and any(w not in BROAD for w in said[:-1])):
            out.append(" ".join(said))
            # "Epstein bill" for the Epstein Files Act is also the "Epstein files bill": narrower, so as safe
            head = said[:-1]
            if opening[:len(head)] == head and len(opening) > len(head) and opening[len(head)] not in BROAD:
                out.append(" ".join(head + (opening[len(head)], said[-1])))
    return list(dict.fromkeys(out))


def resolve(entries, today):
    """Sets each entry's "names": a suggestion claimed by several bills goes to those furthest along, and to none of
    them if that is more than a bill and its companion. A law older than LAW_DAYS ranks below every live bill."""
    claims = {}
    for bid, e in entries.items():
        e["names"] = []
        for name in e["suggested"]:
            claims.setdefault(name.rsplit(" ", 1)[0], {}).setdefault(bid, name)  # "farm bill" and "farm act" are one claim
    enacted = {words(e["title"]) for e in entries.values() if e["stage"] == "law"}

    def rank(e):
        if e["stage"] == "law":
            old = "enacted" in e and (today - date.fromisoformat(e["enacted"])).days > LAW_DAYS
            return -1 if old else ub.STAGES.index("law")
        # not live: voted down or superseded, or already law under this title, alone or as "... and <title>"
        title = words(e["title"])
        if e.get("dead") or title in enacted or any(title[-len(law) - 1:] == ("and",) + law for law in enacted):
            return -2
        return ub.STAGES.index(e["stage"])

    ranks = {bid: rank(e) for bid, e in entries.items()}
    for claim in claims.values():
        best = max(ranks[bid] for bid in claim)
        winners = [bid for bid in claim if ranks[bid] == best]
        if len(winners) <= 2:
            for bid in winners:
                entries[bid]["names"].append(claim[bid])
    return entries


def standing(bill):
    """What resolve() needs to know about a bill's card: its stage, when it became law, whether it is dead."""
    out = {"stage": bill["stage"]}
    if bill["stage"] == "law":
        if bill.get("updated"):
            out["enacted"] = bill["updated"]
    else:
        twin = bill.get("twin") or {}  # a bill is superseded once its companion is presented or law
        if bill.get("rejected") or bill.get("vetoFinal") or twin.get("presented") or twin.get("stage") == "law":
            out["dead"] = True
    return out


def carded():
    """The bills with a full card, the page's first: [{id, congress, title, summary, stage}]."""
    page = (ub.read_js(ub.OUT, ub.PREFIX) or {}).get("bills", [])
    try:
        search = (update_index.read_published("origin", "bill-cards", "cards.json") or {}).get("bills", [])
    except (subprocess.CalledProcessError, ValueError):
        search = []
    bills = {b["id"]: b for b in page}
    for b in search:
        bills.setdefault(b["id"], b)
    return list(bills.values())


def ask(bills):
    """{id: [suggested names]} from the watcher."""
    sent = {"bills": [{k: b.get(k, "") for k in ("id", "title", "summary")} for b in bills]}
    req = urllib.request.Request(os.environ["WATCHER_URL"].rstrip("/") + "/names", data=json.dumps(sent).encode(),
                                 headers={"Authorization": "Bearer " + github_token(), "Content-Type": "application/json",
                                          "User-Agent": "bill-tracker-watcher-job"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["names"]


def main():
    bills = carded()
    if not bills:
        return 0
    congress = max(b["congress"] for b in bills)
    try:
        saved = json.loads(OUT.read_text())
    except (OSError, ValueError):
        saved = {}
    entries = saved.get("bills", {}) if saved.get("congress") == congress else {}  # numbers start over each Congress
    before = json.dumps(entries, sort_keys=True)
    new = []
    for b in bills:
        entry = entries.get(b["id"])
        if entry and entry["title"] == b["title"]:
            entry.pop("dead", None)
            entry.update(standing(b))
            entry["suggested"] = clean(entry["suggested"], b["title"], b.get("summary", ""))
        elif b["congress"] == congress:
            new.append(b)
    new = new[:PER_RUN]
    try:
        for start in range(0, len(new), BATCH):
            batch = new[start:start + BATCH]
            answers = ask(batch)
            for b in batch:
                if b["id"] in answers:
                    entries[b["id"]] = {"title": b["title"], **standing(b),
                                        "suggested": clean(answers[b["id"]], b["title"], b.get("summary", ""))}
    except (OSError, KeyError, ValueError) as e:
        print("Could not ask for nicknames (%s); keeping what there is." % type(e).__name__)
    resolve(entries, date.today())
    if json.dumps(entries, sort_keys=True) != before:
        OUT.write_text(json.dumps({"congress": congress, "bills": entries}, indent=1, sort_keys=True) + "\n")
    print("Nicknames: %d bill(s) asked about, %d have one." % (len(new), sum(bool(e["names"]) for e in entries.values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
