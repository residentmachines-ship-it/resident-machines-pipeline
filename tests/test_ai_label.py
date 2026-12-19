"""AI label on every video (owner decision, 19 Dec 2026). No network."""
import unittest

from pipeline import ai_label_fix, metadata, publish
from pipeline.common import SAFETY_LINE


class FakeReq:
    def __init__(self, fn):
        self.fn = fn

    def execute(self):
        return self.fn()


class FakeVideos:
    def __init__(self, items):
        self.items, self.updates = items, []

    def list(self, part, id, maxResults):
        ids = id.split(",")
        return FakeReq(lambda: {"items": [v for v in self.items if v["id"] in ids]})

    def update(self, part, body):
        self.updates.append(body)
        return FakeReq(lambda: body)


class FakeSvc:
    def __init__(self, items):
        self.v = FakeVideos(items)

    def videos(self):
        return self.v


class TestPublishLabel(unittest.TestCase):
    def test_label_forced_on_old_metadata(self):
        meta = {"youtube": {"containsSyntheticMedia": False, "title": "t"},
                "meta": {"is_ai_generated": False, "caption": "c"}}
        publish.with_ai_label(meta)
        self.assertIs(meta["youtube"]["containsSyntheticMedia"], True)
        self.assertIs(meta["meta"]["is_ai_generated"], True)
        self.assertEqual(meta["youtube"]["title"], "t")      # nothing else changes
        self.assertEqual(meta["meta"]["caption"], "c")

    def test_metadata_build_always_labels(self):
        s = {"id": "RM-S900", "format": "short", "title": "t", "description": "d", "sources": ["s"],
             "ai_disclosure": False, "tags": ["fridge"]}
        m = metadata.build(s, {}, ["youtube", "facebook", "instagram"])
        self.assertIs(m["youtube"]["containsSyntheticMedia"], True)
        self.assertIs(m["meta"]["is_ai_generated"], True)
        self.assertIn(SAFETY_LINE, m["youtube"]["description"])


class TestFixUploaded(unittest.TestCase):
    def test_rows(self):
        rows = [{"id": "RM-S001", "yt_post_id": "A"}, {"id": "TEST-SHORT-001", "yt_post_id": "B"},
                {"id": "RM-S002", "yt_post_id": ""}, {"id": "RM-L001", "yt_post_id": "C"}]
        self.assertEqual(ai_label_fix.rows_on_youtube(rows), [("RM-S001", "A"), ("RM-L001", "C")])

    def test_scheduled_keeps_publish_time(self):
        cur = {"privacyStatus": "private", "publishAt": "2026-12-23T20:00:00Z", "license": "youtube",
               "embeddable": True, "publicStatsViewable": True, "madeForKids": False,
               "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False, "uploadStatus": "processed"}
        b = ai_label_fix.new_status(cur)
        self.assertEqual(b["publishAt"], "2026-12-23T20:00:00Z")
        self.assertEqual(b["privacyStatus"], "private")
        self.assertIs(b["containsSyntheticMedia"], True)
        self.assertNotIn("uploadStatus", b)
        self.assertNotIn("madeForKids", b)

    def test_public_video(self):
        b = ai_label_fix.new_status({"privacyStatus": "public", "publishAt": "x", "madeForKids": False})
        self.assertNotIn("publishAt", b)
        self.assertEqual(b["privacyStatus"], "public")
        self.assertIs(b["selfDeclaredMadeForKids"], False)

    def test_already_on(self):
        self.assertIsNone(ai_label_fix.new_status({"privacyStatus": "public", "containsSyntheticMedia": True}))

    def test_dry_run_changes_nothing(self):
        svc = FakeSvc([{"id": "A", "status": {"privacyStatus": "public", "containsSyntheticMedia": False}},
                       {"id": "C", "status": {"privacyStatus": "public", "containsSyntheticMedia": True}}])
        ch, on, miss = ai_label_fix.fix(svc, [("RM-S001", "A"), ("RM-L001", "C"), ("RM-S002", "Z")], dry=True)
        self.assertEqual((ch, on, miss), (["RM-S001"], ["RM-L001"], ["RM-S002"]))
        self.assertEqual(svc.v.updates, [])

    def test_live_updates_only_unlabelled(self):
        svc = FakeSvc([{"id": "A", "status": {"privacyStatus": "public", "containsSyntheticMedia": False}},
                       {"id": "C", "status": {"privacyStatus": "public", "containsSyntheticMedia": True}}])
        ai_label_fix.fix(svc, [("RM-S001", "A"), ("RM-L001", "C")], dry=False)
        self.assertEqual(len(svc.v.updates), 1)
        self.assertEqual(svc.v.updates[0]["id"], "A")
        self.assertIs(svc.v.updates[0]["status"]["containsSyntheticMedia"], True)


if __name__ == "__main__":
    unittest.main()
