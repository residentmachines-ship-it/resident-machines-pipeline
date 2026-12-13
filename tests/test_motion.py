"""Offline tests for the cutaway style (labels, arrows, flow, diagrams). No network, no models."""
import os
import tempfile
import unittest

os.environ.setdefault("WORK_DIR", tempfile.mkdtemp())
from PIL import Image  # noqa: E402

from pipeline import motion  # noqa: E402
from pipeline.common import PipelineError, validate_script  # noqa: E402


def script(**scene):
    sc = {"narration": "The compressor squeezes the warm gas.", "visual": {"type": "flux", "prompt": "a compressor"}}
    sc.update(scene)
    return {"id": "TEST-X", "format": "short", "title": "t", "description": "d", "sources": ["s"], "scenes": [sc]}


class MotionTests(unittest.TestCase):
    def test_cue_found(self):
        words = [{"text": "The", "start": 0.1}, {"text": "compressor", "start": 0.4}, {"text": ",", "start": 0.9},
                 {"text": "squeezes", "start": 1.0}]
        self.assertEqual(motion.cue_time("Compressor squeezes", words), 0.4)
        self.assertIsNone(motion.cue_time("valve", words))

    def test_valid_label(self):
        validate_script(script(labels=[{"text": "Compressor", "cue": "compressor", "point": [0.5, 0.5]}]))

    def test_cue_must_be_spoken(self):
        with self.assertRaises(PipelineError):
            validate_script(script(labels=[{"text": "Valve", "cue": "valve"}]))

    def test_point_range(self):
        with self.assertRaises(PipelineError):
            validate_script(script(arrows=[{"from": [0.1, 0.2], "to": [1.2, 0.5]}]))

    def test_too_many_labels(self):
        with self.assertRaises(PipelineError):
            validate_script(script(labels=[{"text": f"L{i}"} for i in range(5)]))

    def test_no_labels_on_cards(self):
        with self.assertRaises(PipelineError):
            validate_script(script(visual={"type": "card", "title": "x"}, labels=[{"text": "a"}]))

    def test_unknown_style(self):
        with self.assertRaises(PipelineError):
            validate_script(script(visual={"type": "flux", "prompt": "x", "style": "anime"}))

    def test_diagram_links_need_parts(self):
        v = {"type": "diagram", "parts": [{"name": "A", "at": [0.3, 0.4]}, {"name": "B", "at": [0.7, 0.4]}],
             "links": [{"from": "A", "to": "C"}]}
        with self.assertRaises(PipelineError):
            validate_script(script(visual=v))

    def test_frames_render(self):
        plate = Image.new("RGB", (1080, 1920), (14, 23, 38))
        sc = script(labels=[{"text": "Compressor", "at": 0.0, "point": [0.5, 0.5]}],
                    arrows=[{"from": [0.3, 0.6], "to": [0.6, 0.4], "at": 0.2}],
                    flow=[{"path": [[0.2, 0.3], [0.8, 0.3]], "at": 0.1}])["scenes"][0]
        s = motion.Scene(plate, sc, [], 3.0, 1080, 1920, 0)
        self.assertEqual(s.frame(0.0).size, (1080, 1920))
        self.assertNotEqual(s.frame(0.0).tobytes(), s.frame(2.0).tobytes())


if __name__ == "__main__":
    unittest.main()
