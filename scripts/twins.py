"""Helpers for deciding whether two bills have the same text (identical twins).

Pure functions, standard library only. The Congress.gov calls live in update_bills.py.
"""
import html
import re
from difflib import SequenceMatcher

THRESHOLD = 0.95  # share of matching words at or above which two bills count as identical (BillMap's line)

_BODY = re.compile(r"<(legis-body|resolution-body)\b.*?</\1>", re.S)


def normalize_title(title):
    """Lowercase, with every run of punctuation or spaces collapsed to one space."""
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def body_words(xml):
    """Lowercase words of the bill body (the whole document when it has no body tag)."""
    m = _BODY.search(xml)
    text = re.sub(r"<[^>]+>", " ", m.group(0) if m else xml)
    return re.findall(r"[a-z0-9]+", html.unescape(text).lower())


def similarity(a, b, floor=0.0):
    """Share of words two lists have in common, in order. Gives 0.0 without the slow comparison when the
    cheap upper bounds already fall below `floor`."""
    if not a or not b:
        return 0.0
    sm = SequenceMatcher(None, a, b, autojunk=False)
    if sm.real_quick_ratio() < floor or sm.quick_ratio() < floor:
        return 0.0
    return sm.ratio()


def best_similarity(versions_a, versions_b):
    """Best score between each bill's earliest version and every version of the other (versions oldest first).
    A bill is often introduced with the text its twin was amended to, so introduced-vs-introduced alone misses twins."""
    if not versions_a or not versions_b:
        return 0.0
    return max(
        [similarity(versions_a[0], b, THRESHOLD) for b in versions_b]
        + [similarity(versions_b[0], a, THRESHOLD) for a in versions_a])
