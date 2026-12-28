"""The data files are copied to Cloudflare as one complete set."""
import base64
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import publish_data as pd  # noqa: E402

ENV = {"CLOUDFLARE_API_TOKEN": "tok", "CLOUDFLARE_ACCOUNT_ID": "acct"}


class Cloudflare:
    """Answers like the Pages upload API and remembers what it was sent."""

    def __init__(self, have=()):
        self.have, self.calls, self.uploaded, self.deployed = set(have), [], {}, None

    def __call__(self, url, token, body=None, content_type=None):
        self.calls.append((url.split("/client/v4")[1], token))
        if url.endswith("/upload-token"):
            return {"jwt": "jwt"}
        if url.endswith("/check-missing"):
            return [h for h in json.loads(body)["hashes"] if h not in self.have]
        if url.endswith("/assets/upload"):
            for f in json.loads(body):
                self.uploaded[f["key"]] = (base64.b64decode(f["value"]), f["metadata"]["contentType"])
            return None
        self.deployed = (body, content_type)
        return {}


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "data").mkdir()
        for name in pd.DATA_FILES:
            (self.root / "data" / name).parent.mkdir(exist_ok=True)
            (self.root / "data" / name).write_text("contents of " + name)
        for name, stamp in (("bills.json", "generatedAt"), ("live.json", "checkedAt"), ("buzz.json", "checkedAt")):
            (self.root / "data" / name).write_text(json.dumps({stamp: "2026-12-20T0%d:00:00Z" % len(name.split(".")[0]), "file": name}))
        self.branches = {"bill-index": b'{"list":1}', "bill-cards": b'{"cards":1}'}

    def files(self):
        return pd.collect(self.root, lambda branch, name: self.branches[branch], lambda branch: branch in self.branches)

    def test_the_set_is_the_page_files_plus_the_two_branch_files(self):
        self.assertEqual(sorted(self.files()), sorted("/data/" + n for n in pd.DATA_FILES + ("index.json", "cards.json", "stamps.json")))
        self.assertEqual(self.files()["/data/index.json"], b'{"list":1}')

    def test_app_file_is_published(self):
        self.assertIn("/data/app/bills.json", self.files())

    def test_search_gets_the_names_people_use_for_bills(self):
        self.assertLessEqual({"/data/names.json", "/data/common_names.json"}, set(self.files()))

    def test_the_dates_are_listed_so_the_page_downloads_only_what_is_newer(self):
        self.assertEqual(json.loads(self.files()["/data/stamps.json"]),
                         {"bills": "2026-12-20T05:00:00Z", "live": "2026-12-20T04:00:00Z", "buzz": "2026-12-20T04:00:00Z"})

    def test_a_missing_file_means_nothing_is_published(self):
        (self.root / "data" / "bills.json").unlink()
        with self.assertRaises(OSError):
            self.files()

    def test_only_changed_files_are_uploaded_but_all_are_listed(self):
        files = self.files()
        cloud = Cloudflare(have=[pd.digest("/data/bills.js", files["/data/bills.js"])])
        self.assertTrue(pd.publish(files, ENV, cloud))
        self.assertEqual(len(cloud.uploaded), len(files) - 1)
        self.assertIn((b"contents of live.js", "text/javascript"), cloud.uploaded.values())
        body, content_type = cloud.deployed
        self.assertIn("multipart/form-data; boundary=", content_type)
        manifest = json.loads(body.split(b'name="manifest"\r\n\r\n')[1].split(b"\r\n--")[0])
        self.assertEqual(sorted(manifest), sorted(files))
        self.assertIn(b"Access-Control-Allow-Origin: *", body)
        self.assertIn(("/accounts/acct/pages/projects/donna-data/deployments", "tok"), cloud.calls)
        self.assertIn(("/pages/assets/upload", "jwt"), cloud.calls)

    def test_the_same_words_as_two_kinds_of_file_get_two_hashes(self):
        self.assertNotEqual(pd.digest("/a.js", b"x"), pd.digest("/a.json", b"x"))
        self.assertEqual(len(pd.digest("/a.js", b"x")), 32)

    def test_without_the_key_nothing_is_sent(self):
        self.assertFalse(pd.publish(self.files(), {}, lambda *a, **k: self.fail("asked Cloudflare")))

    def test_without_the_key_the_run_shows_a_warning(self):
        out = io.StringIO()
        with mock.patch.object(pd, "collect", dict), mock.patch.dict(os.environ, {}, clear=True), redirect_stdout(out):
            pd.main()
        self.assertTrue(out.getvalue().startswith("::warning::No Cloudflare key"), out.getvalue())


if __name__ == "__main__":
    unittest.main()
