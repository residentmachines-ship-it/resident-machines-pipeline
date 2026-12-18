"""Instagram upload: Meta's real reason reaches the log, and a refused resumable upload falls back."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("WORK_DIR", "/tmp/rm-test-work")

from pipeline import meta_api, publish  # noqa: E402


class Resp:
    def __init__(self, status, body, text=""):
        self.status_code, self._b, self.text = status, body, text

    def json(self):
        if self._b is None:
            raise ValueError
        return self._b


class ErrorDetail(unittest.TestCase):
    def setUp(self):
        os.environ["META_PAGE_TOKEN"] = "SECRETTOKEN123"

    def call(self, resp):
        with mock.patch.object(meta_api.requests, "request", return_value=resp):
            with self.assertRaises(meta_api.GraphError) as c:
                meta_api.post("x")
        return c.exception

    def test_rupload_debug_info_is_kept(self):
        e = self.call(Resp(400, {"debug_info": {"retriable": False, "type": "ProcessingFailedError",
                                                "message": "Request processing failed"}}))
        self.assertEqual(e.kind, "ProcessingFailedError")
        self.assertIn("Request processing failed", str(e))

    def test_graph_message_is_kept(self):
        e = self.call(Resp(400, {"error": {"code": 100, "type": "OAuthException", "message": "Invalid parameter"}}))
        self.assertEqual(e.code, 100)
        self.assertIn("Invalid parameter", str(e))

    def test_token_never_logged(self):
        e = self.call(Resp(400, {"error": {"code": 1, "message": "bad SECRETTOKEN123 here"}}))
        self.assertNotIn("SECRETTOKEN123", str(e))

    def test_non_json_body(self):
        e = self.call(Resp(400, None, text="Bad request\nline two"))
        self.assertIn("Bad request line two", str(e))


class Fallback(unittest.TestCase):
    def run_ig(self, err):
        import datetime as dt
        slot = publish.now_utc() + dt.timedelta(seconds=1)
        meta = {"meta": {"caption": "c", "is_ai_generated": False}}
        with mock.patch.object(publish, "ig_container_resumable", side_effect=err), \
                mock.patch.object(publish, "ig_container_from_release", return_value="C2") as rel, \
                mock.patch.object(meta_api, "wait", return_value="FINISHED"), \
                mock.patch.object(publish.time, "sleep"), \
                mock.patch.object(meta_api, "post", return_value={"id": "M1"}) as post:
            out = publish.post_instagram(meta, {"meta": "f"}, slot, "IG", "RM-S001", dry=False)
        return out, rel, post

    def test_upload_server_400_falls_back(self):
        out, rel, post = self.run_ig(meta_api.GraphError(400, kind="ProcessingFailedError"))
        rel.assert_called_once()
        post.assert_called_once_with("IG/media_publish", creation_id="C2")
        self.assertEqual(out, "M1")

    def test_bad_token_does_not_fall_back(self):
        with self.assertRaises(meta_api.GraphError):
            self.run_ig(meta_api.GraphError(400, code=190))

    def test_server_error_does_not_fall_back(self):
        with self.assertRaises(meta_api.GraphError):
            self.run_ig(meta_api.GraphError(500))


class CheckNeverPublishes(unittest.TestCase):
    def test_no_media_publish(self):
        src = (Path(__file__).resolve().parents[1] / "pipeline" / "ig_check.py").read_text()
        self.assertNotIn("media_publish", src.split('"""', 2)[2])
        self.assertNotIn("post_instagram", src)
        self.assertNotIn("cal.update", src)


if __name__ == "__main__":
    unittest.main()
