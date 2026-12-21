"""The updater's downloads: one request per API address per run, and retries when a download breaks partway.

Run: python3 -m unittest discover -s tests
"""
import http.client
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import update_bills as ub  # noqa: E402


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FetchOncePerRun(unittest.TestCase):
    def setUp(self):
        self.saved, ub.OFFLINE_DIR = ub.OFFLINE_DIR, None  # other tests may leave the updater in offline mode
        ub.forget_fetches()

    def tearDown(self):
        ub.OFFLINE_DIR = self.saved
        ub.forget_fetches()

    def test_same_address_is_downloaded_once(self):
        calls = []

        def urlopen(req, timeout):
            calls.append(req.full_url)
            return Response(b'{"bill": {"title": "A"}}')
        with mock.patch.object(ub.urllib.request, "urlopen", urlopen):
            first = ub.fetch("bill/119/hr/1")
            first["bill"]["title"] = "changed by a caller"
            second = ub.fetch("bill/119/hr/1")
            ub.fetch("bill/119/hr/1/actions", limit=250, offset=0)
        self.assertEqual(len(calls), 2)
        self.assertEqual(second, {"bill": {"title": "A"}})  # each caller gets its own copy


class RetryBrokenDownloads(unittest.TestCase):
    def check_retried(self, error):
        attempts = []

        def urlopen(req, timeout):
            attempts.append(1)
            if len(attempts) == 1:
                raise error
            return Response(b"ok")
        with mock.patch.object(ub.urllib.request, "urlopen", urlopen), mock.patch.object(ub.time, "sleep"):
            self.assertEqual(ub._open(ub.urllib.request.Request("https://example.invalid/")), b"ok")
        self.assertEqual(len(attempts), 2)

    def test_timeout_while_reading_is_retried(self):
        self.check_retried(TimeoutError("read timed out"))

    def test_dropped_connection_is_retried(self):
        self.check_retried(ConnectionResetError("reset"))

    def test_cut_off_body_is_retried(self):
        self.check_retried(http.client.IncompleteRead(b"par"))

    def test_gives_up_after_four_tries(self):
        def urlopen(req, timeout):
            raise TimeoutError("read timed out")
        with mock.patch.object(ub.urllib.request, "urlopen", urlopen), mock.patch.object(ub.time, "sleep"):
            with self.assertRaises(TimeoutError):
                ub._open(ub.urllib.request.Request("https://example.invalid/"))


if __name__ == "__main__":
    unittest.main()
