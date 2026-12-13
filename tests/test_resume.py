"""Offline tests for the picture time limit and the paused-render path (no network, no secrets)."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("WORK_DIR", tempfile.mkdtemp())
from pipeline import images, mark_failed  # noqa: E402
from pipeline.common import WORK  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class TimeLimitTests(unittest.TestCase):
    def test_no_start_time_means_no_limit(self):
        with mock.patch.dict(os.environ, {"JOB_STARTED": ""}):
            self.assertTrue(images.time_for_another(10_000))

    def test_stops_before_the_limit(self):
        with mock.patch.dict(os.environ, {"JOB_STARTED": "1000", "PICTURE_STOP_MIN": "250"}):
            # 200 min in, last picture took 26 min: 200 + 29.9 < 250, one more fits
            self.assertTrue(images.time_for_another(26 * 60, now=1000 + 200 * 60))
            # 225 min in: 225 + 29.9 > 250, stop
            self.assertFalse(images.time_for_another(26 * 60, now=1000 + 225 * 60))

    def test_first_picture_guesses_thirty_minutes(self):
        with mock.patch.dict(os.environ, {"JOB_STARTED": "0", "PICTURE_STOP_MIN": "250"}):
            self.assertTrue(images.time_for_another(0, now=219 * 60))
            self.assertFalse(images.time_for_another(0, now=221 * 60))

    def test_test_items_never_use_drive(self):
        with mock.patch.object(images, "Drive") as drive:
            store = images.PictureStore("TEST-SHORT-001", {"channel": {"name": "x"}})
        drive.assert_not_called()
        self.assertIsNone(store.folder)
        self.assertFalse(store.fetch(Path("scene_01_x.png")))
        store.keep(Path("scene_01_x.png"))  # no error, no upload


class PausedRowTests(unittest.TestCase):
    def test_paused_row_stays_compliance_pass(self):
        item = "RM-L002"
        d = WORK / item
        d.mkdir(parents=True, exist_ok=True)
        (d / ".partial").write_text(json.dumps({"done": 9, "total": 15}))
        cal = mock.MagicMock()
        cal.get.return_value = {"id": item, "status": "COMPLIANCE_PASS"}
        with mock.patch.object(mark_failed, "Calendar", return_value=cal), \
                mock.patch("sys.argv", ["mark_failed", "render", item]):
            mark_failed.main()
        vals = cal.update.call_args[0][1]
        self.assertNotIn("status", vals)
        self.assertIn("9 of 15", vals["fail_reason"])
        (d / ".partial").unlink()


class RetryTests(unittest.TestCase):
    def test_exit_three_is_not_retried(self):
        r = subprocess.run(["bash", str(ROOT / "pipeline" / "retry.sh"), "images", "bash", "-c", "exit 3"],
                           capture_output=True, text=True, env={**os.environ, "ITEM": ""}, timeout=30)
        self.assertEqual(r.returncode, 3)
        self.assertNotIn("attempt=1 failed", r.stdout)


class StoreUploadTests(unittest.TestCase):
    def test_stale_connection_is_reopened(self):
        calls = []

        class Flaky:
            def upload(self, path, parent, mime=None):
                calls.append(1)
                if len(calls) == 1:
                    raise BrokenPipeError()
                return "ID"

        store = images.PictureStore.__new__(images.PictureStore)
        store.drive, store.folder, store.have = Flaky(), "f", {}
        with mock.patch.object(images, "Drive", return_value=Flaky()), mock.patch.object(images.time, "sleep"):
            store.keep(Path("scene_01_x.png"))
        self.assertEqual(store.have.get("scene_01_x.png"), "ID")


if __name__ == "__main__":
    unittest.main()
