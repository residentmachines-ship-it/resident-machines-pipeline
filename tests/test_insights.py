"""Offline tests for pipeline/insights.py (no network, no secrets).
Run: python -m unittest discover -s tests"""
import datetime as dt
import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("WORK_DIR", tempfile.mkdtemp())
from pipeline import insights, meta_api  # noqa: E402

NOW = dt.datetime(2026, 12, 21, 2, 0, tzinfo=dt.timezone.utc)


def row(**kw):
    r = {"id": "RM-S001", "format": "short", "topic": "t", "slot": "2026-12-17T12:00:00-05:00",
         "yt_post_id": "yt1", "fb_post_id": "fb1", "ig_post_id": "ig1"}
    r.update(kw)
    return r


class PublishedItems(unittest.TestCase):
    def test_live_rows_only(self):
        rows = [row(), row(id="RM-S009", slot="2026-12-30T12:00:00-05:00"),  # not live yet
                row(id="TEST-SHORT-002"),                                    # tests never
                row(id="RM-S010", yt_post_id="", fb_post_id="", ig_post_id=""),  # nothing posted
                row(id="RM-S011", slot="2026-12-17T12:00:00")]               # no offset: skipped
        got = insights.published_items(rows, NOW)
        self.assertEqual([g["item"] for g in got], ["RM-S001"])
        self.assertEqual(got[0]["posts"], {"youtube": "yt1", "facebook": "fb1", "instagram": "ig1"})

    def test_partial_platforms(self):
        got = insights.published_items([row(fb_post_id="", ig_post_id="")], NOW)
        self.assertEqual(list(got[0]["posts"]), ["youtube"])


class Comments(unittest.TestCase):
    def test_masks_links_contacts_and_handles(self):
        t = insights.clean_comment("Great video! see https://x.example/a?b=1 mail me a.b@c.com "
                                   "or call +1 (555) 123-4567 @someone_99\nthanks")
        self.assertNotIn("http", t)
        self.assertNotIn("@c.com", t)
        self.assertNotIn("555", t)
        self.assertNotIn("someone_99", t)
        self.assertIn("[link]", t)
        self.assertIn("[email]", t)
        self.assertIn("[number]", t)
        self.assertNotIn("\n", t)

    def test_trims_and_drops_empty(self):
        self.assertEqual(insights.clean_comment("   "), "")
        self.assertEqual(len(insights.clean_comment("a" * 5000)), insights.COMMENT_CHARS)


class Retention(unittest.TestCase):
    def test_keep_at_nearest_point(self):
        curve = [(i / 100, 1 - i / 200) for i in range(1, 101)]
        k = insights.keep_at(curve)
        self.assertEqual(k[0.1], 95.0)
        self.assertEqual(k[0.5], 75.0)

    def test_empty(self):
        self.assertEqual(insights.keep_at([]), {})

    def test_fb_curve(self):
        c = insights.fb_retention_curve({"0": 1.0, "1": 0.5, "2": 0.25, "3": 0.1})
        self.assertEqual(len(c), 4)
        self.assertAlmostEqual(c[0][0], 0.125)
        self.assertEqual(insights.fb_retention_curve(None), [])


class Reach(unittest.TestCase):
    def test_sum_and_weighted_ctr_with_reissued_day(self):
        a = ("date,channel_id,video_id,video_thumbnail_impressions,video_thumbnail_impressions_ctr\n"
             "20261218,C,v1,1000,0.05\n20261219,C,v1,1000,0.03\n20261219,C,v2,10,0.1\n")
        b = ("date,channel_id,video_id,video_thumbnail_impressions,video_thumbnail_impressions_ctr\n"
             "20261219,C,v1,2000,0.04\n")  # corrected report for 19 Dec replaces the first one
        r = insights.merge_reach([a, b])
        self.assertEqual(r["v1"]["impressions"], 3000)
        self.assertEqual(r["v1"]["ctr_pct"], round(100 * (50 + 80) / 3000, 2))
        self.assertEqual(r["v2"]["impressions"], 10)


class Graph(unittest.TestCase):
    def test_values(self):
        d = [{"name": "views", "values": [{"value": 12}]}, {"name": "reach", "total_value": {"value": 9}}]
        self.assertEqual(insights.graph_values(d), {"views": 12, "reach": 9})

    def test_fallback_one_by_one_when_a_metric_is_refused(self):
        def fake_get(path, **kw):
            if "," in kw["metric"] or kw["metric"] == "bad":
                raise meta_api.GraphError(400, code=100)
            return {"data": [{"name": kw["metric"], "values": [{"value": 1}]}]}
        with mock.patch.object(meta_api, "get", side_effect=fake_get):
            got, missing = insights.graph_metrics("m", "insights", ["views", "bad", "reach"])
        self.assertEqual(got, {"views": 1, "reach": 1})
        self.assertEqual(missing, ["bad"])

    def test_permission_error_is_raised_not_hidden(self):
        with mock.patch.object(meta_api, "get", side_effect=meta_api.GraphError(403, code=10)):
            with self.assertRaises(meta_api.GraphError):
                insights.graph_metrics("m", "insights", ["views"])

    def test_social_actions(self):
        self.assertEqual(insights.social_actions({"SHARE": 2, "LIKE": 5}), {"share": 2, "like": 5})


class ReadOnly(unittest.TestCase):
    def test_refuses_calendar_tab(self):
        t = insights.Tabs.__new__(insights.Tabs)
        with self.assertRaises(insights.PipelineError):
            t.replace("calendar", ["a"], [])
        with self.assertRaises(insights.PipelineError):
            t.replace("run_log", ["a"], [])

    def test_no_write_calls_to_platforms(self):
        src = open(insights.__file__).read()
        for bad in ("meta_api.post", "insert(", ".delete(", "setModerationStatus", "markAsSpam",
                    "videos().update", "comments().update"):
            self.assertNotIn(bad, src)


if __name__ == "__main__":
    unittest.main()
