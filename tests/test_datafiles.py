"""Each data file the page loads (data/*.js) also has a plain JSON copy for the iPhone app, always in step.

Run: python3 -m unittest discover -s tests
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import datafiles as df  # noqa: E402
import update_bills as ub  # noqa: E402

PREFIX = "window.X = "


class DataFiles(unittest.TestCase):
    def setUp(self):
        self.js = Path(tempfile.mkdtemp()) / "x.js"

    def test_read_js_plain_and_with_header(self):
        self.js.write_text(PREFIX + '{"a": 1};\n')
        self.assertEqual(df.read_js(self.js, PREFIX), {"a": 1})
        self.js.write_text("/* generated */\n" + PREFIX + '{"a": "caf\\u00e9"};\n')
        self.assertEqual(df.read_js(self.js, PREFIX), {"a": "café"})

    def test_read_js_missing_or_broken_is_none(self):
        self.assertIsNone(df.read_js(self.js, PREFIX))
        self.js.write_text("garbage")
        self.assertIsNone(df.read_js(self.js, PREFIX))

    def test_mirror_writes_once_then_only_on_change(self):
        self.js.write_text(PREFIX + '{"a": 1};\n')
        self.assertTrue(df.mirror_json(self.js, PREFIX))
        self.assertEqual(json.loads(self.js.with_suffix(".json").read_text()), {"a": 1})
        self.assertFalse(df.mirror_json(self.js, PREFIX))
        self.js.write_text(PREFIX + '{"a": 2};\n')
        self.assertTrue(df.mirror_json(self.js, PREFIX))
        self.assertEqual(json.loads(self.js.with_suffix(".json").read_text()), {"a": 2})

    def test_mirror_without_js_writes_nothing(self):
        self.assertFalse(df.mirror_json(self.js, PREFIX))
        self.assertFalse(self.js.with_suffix(".json").exists())


class BillsCarryTheirCongress(unittest.TestCase):
    def test_built_bill_has_congress(self):
        saved, ub.OFFLINE_DIR = ub.OFFLINE_DIR, str(HERE / "fixtures")
        try:
            b = ub.build_bill({"congress": 119, "type": "hr", "number": 2347})
        finally:
            ub.OFFLINE_DIR = saved
        self.assertEqual(b["congress"], 119)
        self.assertEqual(list(b)[:2], ["id", "congress"])


if __name__ == "__main__":
    unittest.main()
