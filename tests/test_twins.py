"""Checks the word-by-word bill text comparison (no network needed).

Run: python3 -m unittest discover -s tests
"""
import sys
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
