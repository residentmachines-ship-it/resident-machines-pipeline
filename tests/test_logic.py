"""Offline tests for the approval, kill-switch and never-post-twice logic.
Run: python -m unittest discover -s tests   (no network, no secrets)."""
import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("WORK_DIR", tempfile.mkdtemp())
from pipeline import guard, publish  # noqa: E402
from pipeline.common import SAFETY_LINE, iso, sha256_file  # noqa: E402

NOW = dt.datetime(2027, 1, 6, 10, 30, tzinfo=dt.timezone.utc)


def row(**kw):
    r = {"id": "RM-S-001", "status": "APPROVED", "platforms": "youtube_shorts,facebook_reels,instagram_reels",
         "slot": "2027-01-06T12:00:00-05:00", "gate3_approved_at": "2027-01-05T10:00:00Z",
         "last_changed_at": "2027-01-05T09:00:00Z", "metadata_file_id": "m", "preview_youtube_file_id": "v",
         "preview_meta_file_id": "", "thumbnail_file_id": "", "yt_post_id": "", "fb_post_id": "", "ig_post_id": "",
         "yt_status": "", "fb_status": "", "ig_status": "", "_row": 2}
    r.update(kw)
    return r


class GuardTests(unittest.TestCase):
    def test_approved_and_due(self):
        self.assertTrue(guard.due_for_publish(row(), NOW))

    def test_change_after_gate3_blocks(self):
        self.assertFalse(guard.due_for_publish(row(last_changed_at="2027-01-05T11:00:00Z"), NOW))

    def test_not_approved(self):
        for st in ("RENDERED", "PUBLISHED", "FAILED", "COMPLIANCE_PASS"):
            self.assertFalse(guard.due_for_publish(row(status=st), NOW))

    def test_slot_outside_window(self):
        self.assertFalse(guard.due_for_publish(row(slot="2027-01-08T12:00:00-05:00"), NOW))
        self.assertFalse(guard.due_for_publish(row(slot="2027-01-06T09:00:00Z"), NOW))

    def test_slot_without_timezone_is_refused(self):
        self.assertFalse(guard.due_for_publish(row(slot="2027-01-06T12:00:00"), NOW))

    def test_uploading_or_failed_blocks_retry(self):
        r = row(platforms="youtube", yt_status="UPLOADING")
        self.assertFalse(guard.due_for_publish(r, NOW))
        self.assertFalse(guard.due_for_publish(row(platforms="youtube", yt_status="FAILED"), NOW))
        self.assertFalse(guard.due_for_publish(row(platforms="youtube", yt_post_id="abc"), NOW))


class FakeCal:
    def __init__(self, rows):
        self.rows, self.writes, self.logs = rows, [], []

    def reload(self):
        return self

    def get(self, i):
        return next((r for r in self.rows if r["id"] == i), None)

    def update(self, i, vals):
        self.writes.append((i, dict(vals)))
        self.get(i).update(vals)

    def log(self, *a):
        self.logs.append(a)


class FakeDrive:
    def __init__(self, files, modified="2027-01-05T08:00:00Z"):
        self.files, self.modified = files, modified

    def read_bytes(self, fid):
        return self.files[fid]

    def download(self, fid, dest):
        Path(dest).write_bytes(self.files[fid])
        return Path(dest)

    def meta(self, fid):
        return {"modifiedTime": self.modified}


def make_meta(video=b"video-bytes"):
    p = Path(tempfile.mkdtemp()) / "v.mp4"
    p.write_bytes(video)
    return {"id": "RM-S-001", "format": "short", "files": {"youtube": {"sha256": sha256_file(p)},
                                                          "meta": {"sha256": sha256_file(p)}},
            "qc": {"files": [{"duration": 40}]}, "script": {"file_id": "s"},
            "youtube": {"title": "t", "description": "d\n\n" + SAFETY_LINE, "tags": [], "categoryId": "27", "defaultLanguage": "en",
                        "defaultAudioLanguage": "en", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True},
            "meta": {"title": "t", "caption": "c\n\n" + SAFETY_LINE, "is_ai_generated": True}}


CFG = {"pipeline_status": "RUNNING", "channel": {"facebook_page_id": "1", "instagram_user_id": "2"}}


class PublishTests(unittest.TestCase):
    def run_publish(self, cal, drive, now, dry=False, cfg=CFG):
        calls = []

        def yt(meta, files, slot, n):
            self.assertEqual(cal.get("RM-S-001")["yt_status"], "UPLOADING")  # marked before the upload
            calls.append("youtube")
            return "YT123", None, slot

        def fb(meta, files, slot, page, dry=False):
            if slot - publish.now_utc() > publish.FB_MAX_WAIT:
                raise publish.Skip("later")
            if dry:
                return None
            self.assertEqual(cal.get("RM-S-001")["fb_status"], "UPLOADING")
            calls.append("facebook")
            return "FB456"

        def ig(meta, files, slot, user, item, dry):
            if slot - publish.now_utc() > publish.IG_MAX_WAIT:
                raise publish.Skip("later")
            calls.append("instagram")
            return "IG789"

        with mock.patch.object(publish, "Calendar", lambda: cal), \
                mock.patch.object(publish, "Drive", lambda: drive), \
                mock.patch.object(publish, "load_config", lambda d=None: cfg), \
                mock.patch.object(publish, "now_utc", lambda: now), \
                mock.patch.object(publish, "post_youtube", yt), \
                mock.patch.object(publish, "post_facebook", fb), \
                mock.patch.object(publish, "post_instagram", ig), \
                mock.patch.object(publish.fb_check, "confirm", lambda vid: ("PUBLISHED", "published=True")), \
                mock.patch("sys.argv", ["publish", "--rows", json.dumps(["RM-S-001"])]), \
                mock.patch.dict(os.environ, {"DRY_RUN": "true" if dry else "false"}):
            code = publish.main()
        return code, calls

    def setUp(self):
        self.meta = make_meta()
        self.drive = FakeDrive({"m": json.dumps(self.meta).encode(), "v": b"video-bytes"})

    def test_dry_run_writes_nothing(self):
        cal = FakeCal([row()])
        code, calls = self.run_publish(cal, self.drive, NOW, dry=True)
        self.assertEqual((code, calls, cal.writes), (0, [], []))

    def test_live_posts_once_and_never_twice(self):
        cal = FakeCal([row()])
        code, calls = self.run_publish(cal, self.drive, NOW)
        self.assertEqual(calls, ["youtube"])  # Instagram and Facebook wait until an hour before the slot
        r = cal.get("RM-S-001")
        self.assertEqual((r["yt_post_id"], r["fb_post_id"], r["ig_post_id"]), ("YT123", "", ""))
        self.assertEqual(r["status"], "APPROVED")
        later = NOW.replace(hour=16, minute=15)  # 11:15 New York, slot 12:00
        code, calls = self.run_publish(cal, self.drive, later)
        self.assertEqual(calls, ["instagram", "facebook"])  # Instagram first, Facebook straight after
        self.assertEqual((r["fb_post_id"], r["fb_status"]), ("FB456", "PUBLISHED"))  # the state Facebook reported
        self.assertEqual(r["status"], "PUBLISHED")
        code, calls = self.run_publish(cal, self.drive, later)
        self.assertEqual(calls, [])

    def test_failed_upload_is_not_retried(self):
        cal = FakeCal([row(platforms="youtube")])

        def boom(*a):
            raise publish.PipelineError("YouTube upload error 500")
        with mock.patch.object(publish, "post_youtube", boom):
            pass
        calls = []
        with mock.patch.object(publish, "Calendar", lambda: cal), mock.patch.object(publish, "Drive", lambda: self.drive), \
                mock.patch.object(publish, "load_config", lambda d=None: CFG), mock.patch.object(publish, "now_utc", lambda: NOW), \
                mock.patch.object(publish, "post_youtube", boom), \
                mock.patch("sys.argv", ["publish", "--rows", '["RM-S-001"]']), mock.patch.dict(os.environ, {"DRY_RUN": "false"}):
            self.assertEqual(publish.main(), 1)
        r = cal.get("RM-S-001")
        self.assertEqual((r["yt_status"], r["status"]), ("FAILED", "FAILED"))
        self.assertFalse(guard.due_for_publish(r, NOW))
        code, calls = self.run_publish(cal, self.drive, NOW)
        self.assertEqual(calls, [])

    def test_missing_safety_line_goes_back_and_posts_nothing(self):
        meta = make_meta()
        meta["meta"]["caption"] = "c"
        drive = FakeDrive({"m": json.dumps(meta).encode(), "v": b"video-bytes"})
        cal = FakeCal([row()])
        code, calls = self.run_publish(cal, drive, NOW)
        self.assertEqual(calls, [])
        r = cal.get("RM-S-001")
        self.assertEqual(r["status"], "RENDERED")
        self.assertIn("safety line", r["fail_reason"])

    def test_file_changed_after_gate3_goes_back(self):
        cal = FakeCal([row()])
        drive = FakeDrive(self.drive.files, modified="2027-01-05T12:00:00Z")
        code, calls = self.run_publish(cal, drive, NOW)
        self.assertEqual(calls, [])
        self.assertEqual(cal.get("RM-S-001")["status"], "RENDERED")

    def test_render_not_matching_approval(self):
        cal = FakeCal([row()])
        drive = FakeDrive({"m": json.dumps(self.meta).encode(), "v": b"other-bytes"})
        code, calls = self.run_publish(cal, drive, NOW)
        self.assertEqual(calls, [])

    def test_kill_switch(self):
        cal = FakeCal([row()])
        with self.assertRaises(SystemExit):
            self.run_publish(cal, self.drive, NOW, cfg={**CFG, "pipeline_status": "PAUSED"})
        self.assertEqual(cal.writes, [])

    def test_test_items_never_publish(self):
        cal = FakeCal([row(id="TEST-SHORT-001")])
        with mock.patch.object(publish, "Calendar", lambda: cal), mock.patch.object(publish, "Drive", lambda: self.drive), \
                mock.patch.object(publish, "load_config", lambda d=None: CFG), \
                mock.patch("sys.argv", ["publish", "--rows", '["TEST-SHORT-001"]']), mock.patch.dict(os.environ, {"DRY_RUN": "false"}):
            publish.main()
        self.assertEqual(cal.writes, [])


if __name__ == "__main__":
    unittest.main()
