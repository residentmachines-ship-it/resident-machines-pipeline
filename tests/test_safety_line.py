"""The safety line is required on every video: description, caption and end card. No network, no models."""
import os
import tempfile
import unittest

os.environ.setdefault("WORK_DIR", tempfile.mkdtemp())

from pipeline import metadata  # noqa: E402
from pipeline.common import SAFETY_LINE, PipelineError, validate_script  # noqa: E402


def script(**over):
    s = {"id": "TEST-X", "format": "short", "title": "t", "description": "First line.\n\nMore.",
         "sources": ["s"], "ai_disclosure": True, "tags": ["fridge"],
         "scenes": [{"narration": "The compressor squeezes the gas.",
                     "visual": {"type": "flux", "prompt": "a compressor"}}]}
    s.update(over)
    return s


class Validation(unittest.TestCase):
    def test_true_and_missing_pass(self):
        validate_script(script(safety_line=True))
        s = script()
        s.pop("safety_line", None)
        validate_script(s)

    def test_false_and_odd_values_fail(self):
        for v in (False, None, "no", "yes", 0, 1, ""):
            with self.assertRaises(PipelineError, msg=repr(v)):
                validate_script(script(safety_line=v))


class Metadata(unittest.TestCase):
    def _both(self, m):
        self.assertIn(SAFETY_LINE, m["youtube"]["description"])
        self.assertIn(SAFETY_LINE, m["meta"]["caption"])
        self.assertTrue(metadata.has_safety_line(m))

    def test_added_when_true(self):
        self._both(metadata.build(script(safety_line=True), {}, "youtube"))

    def test_added_when_left_out(self):
        self._both(metadata.build(script(), {}, "youtube"))

    def test_added_with_custom_meta_caption(self):
        self._both(metadata.build(script(meta_caption="My own caption"), {}, "youtube"))

    def test_added_once(self):
        m = metadata.build(script(safety_line=True), {}, "youtube")
        self.assertEqual(m["youtube"]["description"].count(SAFETY_LINE), 1)
        self.assertEqual(m["meta"]["caption"].count(SAFETY_LINE), 1)

    def test_build_refuses_false(self):
        with self.assertRaises(PipelineError):
            metadata.build(script(safety_line=False), {}, "youtube")

    def test_has_safety_line_catches_missing(self):
        m = metadata.build(script(), {}, "youtube")
        bad_yt = {**m, "youtube": {**m["youtube"], "description": "no line here"}}
        bad_meta = {**m, "meta": {**m["meta"], "caption": "no line here"}}
        self.assertFalse(metadata.has_safety_line(bad_yt))
        self.assertFalse(metadata.has_safety_line(bad_meta))
        self.assertFalse(metadata.has_safety_line({}))

    def test_long_description_still_fits(self):
        # qc allows a 4,500-character script description; with the line it must stay under YouTube's limit
        m = metadata.build(script(description="First line.\n\n" + "x" * 4480), {}, "youtube")
        self.assertLessEqual(len(m["youtube"]["description"]), 5000)


class EndCard(unittest.TestCase):
    def test_card_always_shows_the_line(self):
        from PIL import ImageDraw
        from pipeline import images
        calls = []
        orig = ImageDraw.ImageDraw.text

        def spy(self, xy, text, *a, **k):
            calls.append(text)
            return orig(self, xy, text, *a, **k)
        ImageDraw.ImageDraw.text = spy
        try:
            images.draw_sources(1080, 1920, ["U.S. DOE, Heat pump basics"], True)
        finally:
            ImageDraw.ImageDraw.text = orig
        shown = " ".join(calls)
        self.assertIn("licensed", shown)


if __name__ == "__main__":
    unittest.main()
