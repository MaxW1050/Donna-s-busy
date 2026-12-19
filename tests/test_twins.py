"""Checks the word-by-word bill text comparison (no network needed).

Run: python3 -m unittest discover -s tests
"""
import random
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import twins  # noqa: E402

BASE = [f"w{i}" for i in range(100)]


def changed(words, tag):
    """About a third of the words replaced, so a copy scores roughly 0.66 against the original."""
    return [w if i % 3 else f"{tag}{i}" for i, w in enumerate(words)]


class TitleTests(unittest.TestCase):
    def test_normalize_title(self):
        self.assertEqual(twins.normalize_title("Save Our Sequoias Act"), twins.normalize_title("  SAVE our sequoias act. "))
        self.assertEqual(twins.normalize_title("A Bill, of 2026"), "a bill of 2026")


class BodyWordsTests(unittest.TestCase):
    def test_body_words_reads_only_the_body(self):
        xml = "<bill><metadata>ignore me</metadata><legis-body><section>Sec. 1. Short&amp;title</section></legis-body></bill>"
        self.assertEqual(twins.body_words(xml), ["sec", "1", "short", "title"])

    def test_body_words_resolution_body_and_fallback(self):
        self.assertEqual(twins.body_words("<r><x>skip</x><resolution-body><p>Resolved, That</p></resolution-body></r>"), ["resolved", "that"])
        self.assertEqual(twins.body_words("<p>No body tag</p>"), ["no", "body", "tag"])
        self.assertEqual(twins.body_words(""), [])


class SimilarityTests(unittest.TestCase):
    def test_similarity(self):
        self.assertEqual(twins.similarity(BASE, list(BASE)), 1.0)
        one_off = BASE[:50] + ["different"] + BASE[51:]
        self.assertAlmostEqual(twins.similarity(BASE, one_off), 0.99)
        self.assertEqual(twins.similarity(["w"] * 100, ["w"] * 50, floor=0.95), 0.0)  # too different in length to reach the floor
        self.assertEqual(twins.similarity([], ["a"]), 0.0)

    def test_large_texts_compare_quickly(self):
        # A big bill (the farm bill is about 200,000 words) must not take minutes: scoring is linear in length
        rng = random.Random(1)
        words = rng.choices([f"w{i}" for i in range(4000)], [1 / (i + 1) for i in range(4000)], k=60000)
        edited = [w if rng.random() > 0.01 else "edit" + w for w in words]  # 1% of the words changed
        start = time.monotonic()
        score = twins.similarity(words, edited)
        self.assertLess(time.monotonic() - start, 3)
        self.assertGreaterEqual(score, twins.THRESHOLD)

    def test_a_rewritten_tenth_of_the_text_is_not_identical(self):
        rng = random.Random(2)
        words = [f"w{rng.randrange(5000)}" for _ in range(2000)]
        rewritten = words[:900] + [f"new{i}" for i in range(200)] + words[1100:]
        score = twins.similarity(words, rewritten)
        self.assertLess(score, twins.THRESHOLD)
        self.assertGreater(score, 0.85)  # the words outside the rewritten part still count as shared

    def test_best_similarity_uses_every_version_in_both_directions(self):
        x, y = changed(BASE, "x"), changed(BASE, "y")
        # the first version of A matches the second of B
        self.assertGreaterEqual(twins.best_similarity([BASE, x], [y, BASE]), twins.THRESHOLD)
        # the first version of B matches the second of A
        self.assertGreaterEqual(twins.best_similarity([x, BASE], [BASE, y]), twins.THRESHOLD)
        # only later versions match each other: not a twin
        self.assertLess(twins.best_similarity([x, BASE], [y, BASE]), twins.THRESHOLD)
        self.assertEqual(twins.best_similarity([], [["a"]]), 0.0)

    def test_threshold(self):
        self.assertEqual(twins.THRESHOLD, 0.95)


if __name__ == "__main__":
    unittest.main()
