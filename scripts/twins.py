"""Helpers for deciding whether two bills have the same text (companion bills).

Pure functions, standard library only. The Congress.gov calls live in update_bills.py.
"""
import html
import re

THRESHOLD = 0.95  # share of matching words at or above which two bills count as companions (BillMap's line for identical)

RUN = 4  # words in a stretch that counts as shared text (calibrated on real bill pairs: twins score 0.977 or more, near-misses 0.88 or less)

_BODY = re.compile(r"<(legis-body|resolution-body)\b.*?</\1>", re.S)


def normalize_title(title):
    """Lowercase, with every run of punctuation or spaces collapsed to one space."""
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def body_words(xml):
    """Lowercase words of the bill body (the whole document when it has no body tag)."""
    m = _BODY.search(xml)
    text = re.sub(r"<[^>]+>", " ", m.group(0) if m else xml)
    return re.findall(r"[a-z0-9]+", html.unescape(text).lower())


def _prepare(words):
    """A text ready to compare: its words, and a fingerprint of every RUN-word window (hashed once, however many
    comparisons it takes part in)."""
    windows = [hash(tuple(words[i:i + RUN])) for i in range(len(words) - RUN + 1)]
    return words, windows, set(windows)


def _shared(windows, word_count, other_windows):
    """Share of a text's words that sit inside a RUN-word stretch the other text also contains."""
    covered = end = 0  # end: where the shared words found so far stop
    for i, window in enumerate(windows):
        if window in other_windows:
            covered += i + RUN - max(end, i)  # only the words this stretch adds
            end = i + RUN
    return covered / word_count


def _score(a, b, floor):
    (a_words, a_windows, a_set), (b_words, b_windows, b_set) = a, b
    if not a_words or not b_words:
        return 0.0
    if len(a_words) < RUN or len(b_words) < RUN:
        return 1.0 if a_words == b_words else 0.0
    if min(len(a_words), len(b_words)) / max(len(a_words), len(b_words)) < floor:
        return 0.0  # texts whose lengths differ by more than the floor allows are not companions
    return min(_shared(a_windows, len(a_words), b_set), _shared(b_windows, len(b_words), a_set))


def similarity(a, b, floor=0.0):
    """How much of two texts they share: the lower of the two directions' share of words inside a RUN-word stretch
    the other text contains. A scattered edit costs a few words, a rewritten paragraph costs its own words, and the
    work is linear in length (a farm bill is about 200,000 words). 0.0 when lengths already rule out `floor`."""
    return _score(_prepare(a), _prepare(b), floor)


def best_similarity(versions_a, versions_b):
    """Best score between each bill's earliest version and every version of the other (versions oldest first).
    A bill is often introduced with the text its twin was amended to, so introduced-vs-introduced alone misses twins."""
    if not versions_a or not versions_b:
        return 0.0
    a, b = [_prepare(v) for v in versions_a], [_prepare(v) for v in versions_b]
    return max([_score(a[0], other, THRESHOLD) for other in b] + [_score(b[0], other, THRESHOLD) for other in a])
