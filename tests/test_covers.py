"""Covers: videos open on a real picture, and Facebook/Instagram get a cover that is not black (19 Dec 2026)."""
import datetime as dt
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("WORK_DIR", "/tmp/rm-test-work")

from pipeline import cover, meta_api, publish, qc  # noqa: E402
from pipeline.common import PipelineError  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
HAVE_FFMPEG = shutil.which("ffmpeg") is not None


def make_video(path, fade_in):
    vf = "fade=t=in:st=0:d=0.3," if fade_in else ""
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x1b2a4a:s=108x192:r=30:d=3",
                    "-vf", vf + "format=yuv420p", "-c:v", "libx264", str(path)], check=True)
    return path


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
class PickCover(unittest.TestCase):
    def setUp(self):
        self.d = Path("/tmp/rm-test-covers")
        self.d.mkdir(parents=True, exist_ok=True)

    def test_fade_from_black_has_black_first_frame(self):
        v = make_video(self.d / "fade.mp4", True)
        self.assertTrue(cover.is_black(cover.first_frame_luma(v)))

    def test_no_fade_first_frame_is_picture(self):
        v = make_video(self.d / "nofade.mp4", False)
        self.assertFalse(cover.is_black(cover.first_frame_luma(v)))

    def test_cover_is_picked_after_the_fade_and_saved(self):
        v = make_video(self.d / "fade2.mp4", True)
        t, jpg = cover.make(v, self.d / "cover.jpg")
        self.assertEqual(t, 1.0)
        self.assertTrue(jpg.exists() and jpg.stat().st_size > 0)
        self.assertFalse(cover.is_black(cover.luma_at(jpg, 0.0)))

    def test_reads_full_range_jpeg(self):
        # platform covers are full-range JPEGs (yuvj420p); signalstats needs them converted first
        jpg = self.d / "full.jpg"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x1b2a4a:s=320x568",
                        "-frames:v", "1", "-pix_fmt", "yuvj420p", str(jpg)], check=True)
        self.assertFalse(cover.is_black(cover.luma_at(jpg, 0.0)))
        blk = self.d / "black.jpg"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x568",
                        "-frames:v", "1", "-pix_fmt", "yuvj420p", str(blk)], check=True)
        self.assertTrue(cover.is_black(cover.luma_at(blk, 0.0)))

    def test_reads_a_downloaded_photo_jpeg(self):
        # a real-size cover JPEG, as a platform serves it
        v = make_video(self.d / "big.mp4", False)
        src = self.d / "big.jpg"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1", "-i", str(v), "-vf", "scale=1080:1920",
                        "-frames:v", "1", "-q:v", "2", str(src)], check=True)
        self.assertFalse(cover.is_black(cover.luma_at(src, 0.0)))

    def test_black_override_falls_back(self):
        v = make_video(self.d / "fade3.mp4", True)
        self.assertEqual(cover.pick(v, override=0.0), 1.0)


class Assemble(unittest.TestCase):
    def test_no_fade_in_from_black(self):
        src = (ROOT / "pipeline" / "assemble.py").read_text()
        self.assertNotIn("vf.append(f\"fade=t=in", src)
        self.assertNotIn("fade=t=in:st=0:d=0.3", src)
        self.assertIn("fade=t=out", src)


class QcBlackStart(unittest.TestCase):
    def run_qc(self, y, is_test=False):
        probe = {"streams": [{"codec_type": "video", "codec_name": "h264", "pix_fmt": "yuv420p", "width": 1080,
                              "height": 1920, "r_frame_rate": "30/1"},
                             {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2}],
                 "format": {"duration": "50", "size": "1000000"}}
        with mock.patch.object(qc, "probe", return_value=probe), \
                mock.patch.object(qc, "loudness", return_value=(-14.0, -1.5)), \
                mock.patch.object(qc.cover, "first_frame_luma", return_value=y):
            return qc.check_file(Path("meta.mp4"), "short", "meta", False, is_test=is_test)

    def test_black_first_frame_fails(self):
        self.assertTrue(any("first frame is black" in e for e in self.run_qc(16.0)["errors"]))

    def test_black_first_frame_only_warns_for_tests(self):
        r = self.run_qc(16.0, is_test=True)
        self.assertFalse(r["errors"])
        self.assertTrue(r["warnings"])

    def test_picture_first_frame_passes(self):
        self.assertFalse(self.run_qc(46.0)["errors"])


class Instagram(unittest.TestCase):
    def test_thumb_offset_on_resumable_container(self):
        m = {"caption": "c", "_cover_ms": 1000}
        with mock.patch.object(meta_api, "post", return_value={"id": "C1", "uri": "u"}) as post, \
                mock.patch.object(meta_api, "upload_binary"):
            publish.ig_container_resumable("IG", m, "f.mp4")
        self.assertEqual(post.call_args.kwargs["thumb_offset"], "1000")

    def test_no_cover_no_thumb_offset(self):
        with mock.patch.object(meta_api, "post", return_value={"id": "C1", "uri": "u"}) as post, \
                mock.patch.object(meta_api, "upload_binary"):
            publish.ig_container_resumable("IG", {"caption": "c"}, "f.mp4")
        self.assertNotIn("thumb_offset", post.call_args.kwargs)

    def test_thumb_offset_on_release_container(self):
        class R:
            status_code = 201
            def __init__(s, j): s._j = j
            def json(s): return s._j
        import requests
        os.environ.update(GITHUB_REPOSITORY="o/r", GH_TOKEN="t")
        with mock.patch.object(requests, "post", side_effect=[R({"upload_url": "https://u{?name}"}),
                                                              R({"browser_download_url": "https://x/reel.mp4"})]), \
                mock.patch("builtins.open", mock.mock_open(read_data=b"v")), \
                mock.patch.object(meta_api, "post", return_value={"id": "C2"}) as post:
            publish.ig_container_from_release("IG", {"caption": "c", "_cover_ms": 1500}, "f.mp4", "RM-S004")
        self.assertEqual(post.call_args.kwargs["thumb_offset"], "1500")


class Facebook(unittest.TestCase):
    def post_fb(self, files, cover_ok=True):
        meta = {"meta": {"caption": "c", "title": "t"}}
        slot = publish.now_utc() + dt.timedelta(minutes=5)
        with mock.patch.object(meta_api, "post", side_effect=[{"video_id": "V1"}, {"success": True}]), \
                mock.patch.object(meta_api, "upload_binary"), \
                mock.patch.object(publish.time, "sleep"), \
                mock.patch.object(publish, "set_facebook_cover", return_value=cover_ok) as sc:
            out = publish.post_facebook(meta, files, slot, "PAGE")
        return out, sc

    def test_cover_set_after_upload(self):
        out, sc = self.post_fb({"meta": "f.mp4", "cover": "c.jpg"})
        self.assertEqual(out, "V1")
        sc.assert_called_once_with("V1", "c.jpg")

    def test_no_cover_file_no_call(self):
        _, sc = self.post_fb({"meta": "f.mp4"})
        sc.assert_not_called()

    def test_cover_failure_never_fails_the_post(self):
        with mock.patch.object(meta_api, "post_file", side_effect=meta_api.GraphError(400, code=100)), \
                mock.patch.object(publish.time, "sleep"):
            self.assertFalse(publish.set_facebook_cover("V1", "c.jpg", tries=3, every=0))

    def test_cover_retries_then_succeeds(self):
        with mock.patch.object(meta_api, "post_file", side_effect=[meta_api.GraphError(400), {"success": True}]) as pf, \
                mock.patch.object(publish.time, "sleep"):
            self.assertTrue(publish.set_facebook_cover("V1", "c.jpg", tries=3, every=0))
        self.assertEqual(pf.call_args.args, ("V1/thumbnails", "source", "c.jpg"))
        self.assertEqual(pf.call_args.kwargs, {"is_preferred": "true"})


class AddCover(unittest.TestCase):
    def test_failure_is_logged_not_raised(self):
        meta = {"id": "RM-S004", "format": "short", "meta": {}}
        files = {"meta": "f.mp4"}
        with mock.patch.object(cover, "make", side_effect=PipelineError("no ffmpeg")):
            publish.add_cover(meta, files, Path("/tmp"))
        self.assertNotIn("cover", files)
        self.assertNotIn("_cover_ms", meta["meta"])

    def test_sets_ms_and_file(self):
        meta = {"id": "RM-S004", "format": "short", "meta": {}}
        files = {"meta": "f.mp4"}
        with mock.patch.object(cover, "make", return_value=(1.0, Path("/tmp/cover.jpg"))):
            publish.add_cover(meta, files, Path("/tmp"))
        self.assertEqual(meta["meta"]["_cover_ms"], 1000)
        self.assertEqual(files["cover"], Path("/tmp/cover.jpg"))

    def test_long_videos_skipped(self):
        meta = {"id": "RM-L003", "format": "long_video", "meta": {}}
        with mock.patch.object(cover, "make") as mk:
            publish.add_cover(meta, {"meta": "f.mp4"}, Path("/tmp"))
        mk.assert_not_called()


class CoverCheckIsReadOnly(unittest.TestCase):
    def test_check_path_writes_nothing(self):
        src = (ROOT / "pipeline" / "cover_check.py").read_text().split('"""', 2)[2]
        for bad in ("media_publish", "post_facebook", "post_instagram", "post_youtube", "cal.update", ".update(",
                    "videos().insert", "delete"):
            self.assertNotIn(bad, src)
        check_src = src[src.index("def check("):src.index("def fix(")]
        self.assertNotIn("set_facebook_cover", check_src)
        self.assertNotIn("thumbnails().set", check_src)


if __name__ == "__main__":
    unittest.main()
