"""Facebook Reels: published at the slot, and the real state read back from Facebook."""
import datetime as dt
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("WORK_DIR", "/tmp/rm-test-work")

from pipeline import fb_check, meta_api, publish  # noqa: E402

UTC = dt.timezone.utc


class Classify(unittest.TestCase):
    def test_published(self):
        self.assertEqual(fb_check.classify({"published": True, "status": {"video_status": "ready"}}), "PUBLISHED")
        self.assertEqual(fb_check.classify({"status": {"video_status": "ready",
                                                       "publishing_phase": {"publish_status": "published"}}}),
                         "PUBLISHED")

    def test_scheduled_processing_error_not_live(self):
        self.assertEqual(fb_check.classify({"status": {"publishing_phase": {"publish_status": "scheduled"}}}),
                         "SCHEDULED")
        self.assertEqual(fb_check.classify({"status": {"video_status": "processing"}}), "PROCESSING")
        self.assertEqual(fb_check.classify({"status": {"video_status": "error"}}), "ERROR")
        self.assertEqual(fb_check.classify({"status": {"processing_phase": {"status": "error"}}}), "ERROR")
        self.assertEqual(fb_check.classify({"published": False, "status": {"video_status": "ready"}}), "NOT_LIVE")

    def test_read_never_raises(self):
        with mock.patch.object(meta_api, "get", side_effect=meta_api.GraphError(400, 190)):
            self.assertEqual(fb_check.read("1")[0], "UNKNOWN")

    def test_read_falls_back_to_status_field(self):
        calls = []

        def fake(path, fields):
            calls.append(fields)
            if fields != "status":
                raise meta_api.GraphError(400, 100)
            return {"status": {"video_status": "ready", "publishing_phase": {"publish_status": "published"}}}
        with mock.patch.object(meta_api, "get", side_effect=fake):
            self.assertEqual(fb_check.read("1")[0], "PUBLISHED")
        self.assertEqual(calls, [fb_check.FIELDS, "status"])

    def test_confirm_stops_when_live(self):
        seq = iter([("PROCESSING", "a"), ("PUBLISHED", "b"), ("PUBLISHED", "c")])
        with mock.patch.object(fb_check, "read", side_effect=lambda v: next(seq)):
            self.assertEqual(fb_check.confirm("1", sleep=lambda s: None), ("PUBLISHED", "b"))


class Window(unittest.TestCase):
    def test_far_slot_is_skipped(self):
        now = dt.datetime(2026, 12, 28, 10, 30, tzinfo=UTC)
        with self.assertRaises(publish.Skip):
            publish.facebook_window(now + dt.timedelta(hours=6), now)

    def test_late_slot_fails(self):
        now = dt.datetime(2026, 12, 28, 18, 0, tzinfo=UTC)
        with self.assertRaises(publish.PipelineError):
            publish.facebook_window(now - dt.timedelta(minutes=45), now)

    def test_near_slot_is_fine(self):
        now = dt.datetime(2026, 12, 28, 16, 15, tzinfo=UTC)
        publish.facebook_window(now + dt.timedelta(minutes=45), now)

    def test_facebook_is_published_not_scheduled(self):
        slot = dt.datetime(2026, 12, 28, 17, 0, tzinfo=UTC)
        posts = []

        def fake_post(path, **data):
            posts.append(data)
            return {"video_id": "v1"} if data.get("upload_phase") == "start" else {"success": True}
        meta = {"meta": {"caption": "c", "title": "t", "is_ai_generated": True}}
        with mock.patch.object(meta_api, "post", side_effect=fake_post), \
                mock.patch.object(meta_api, "upload_binary"), \
                mock.patch.object(publish, "now_utc", return_value=slot - dt.timedelta(minutes=1)), \
                mock.patch.object(publish.time, "sleep") as sl:
            vid = publish.post_facebook(meta, {"meta": "x.mp4"}, slot, "page")
        self.assertEqual(vid, "v1")
        finish = posts[-1]
        self.assertEqual(finish["video_state"], "PUBLISHED")
        self.assertNotIn("scheduled_publish_time", finish)
        sl.assert_called_once()

    def test_instagram_goes_before_facebook(self):
        order = sorted(["youtube", "facebook", "instagram"], key=lambda q: publish.PLATFORM_ORDER.get(q, 9))
        self.assertEqual(order, ["youtube", "instagram", "facebook"])


if __name__ == "__main__":
    unittest.main()
