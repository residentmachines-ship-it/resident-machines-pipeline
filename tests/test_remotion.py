"""Offline checks for the Remotion kit step (pipeline/remotion_scenes.py): no node, no network."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import remotion_scenes as rs
from pipeline.common import EXAMPLES, PipelineError, load_script, timeline, validate_script

EX = EXAMPLES / "TEST-SHORT-003.md"


def fake_tts(s):
    """Word timings: each scene's narration spoken at 0.3 s per word."""
    scenes = []
    for i, sc in enumerate(s["scenes"], start=1):
        words = (sc.get("narration") or "").split()
        scenes.append({"index": i, "duration": 0.3 * len(words), "wav": f"tts/{i}.wav" if words else None,
                       "words": [{"text": w, "start": 0.3 * k, "end": 0.3 * k + 0.25} for k, w in enumerate(words)]})
    return {"sample_rate": 24000, "scenes": scenes}


class ValidateTest(unittest.TestCase):
    def test_example_is_valid(self):
        s = load_script(EX)
        self.assertEqual(sum(1 for sc in s["scenes"] if sc.get("remotion")), 5)

    def test_every_scene_keeps_a_classic_visual(self):
        for sc in load_script(EX)["scenes"]:
            self.assertIn(sc["visual"]["type"], ("flux", "card", "diagram"))

    def _bad(self, change, scene=None):
        """A bad remotion block never rejects the script: it is dropped and the classic visual stays."""
        s = load_script(EX)
        change(s)
        before = sum(1 for sc in s["scenes"] if sc.get("remotion"))
        validate_script(s)
        self.assertEqual(sum(1 for sc in s["scenes"] if sc.get("remotion")), before - 1)
        self.assertEqual(len(s["_remotion_dropped"]), 1)

    def test_unknown_kind(self):
        self._bad(lambda s: s["scenes"][0]["remotion"].update(scene="sparkles"))

    def test_cue_not_spoken(self):
        self._bad(lambda s: s["scenes"][0]["remotion"]["items"][0].update(cue="ninety degrees"))

    def test_reveal_needs_flux(self):
        self._bad(lambda s: s["scenes"][3].__setitem__("remotion", {"scene": "reveal", "highlights": [
            {"point": [0.5, 0.5], "text": "x"}]}))

    def test_cycle_part_too_low(self):
        self._bad(lambda s: s["scenes"][2]["remotion"]["parts"][0].update(at=[0.3, 0.7]))

    def test_bad_layout(self):
        self._bad(lambda s: s["scenes"][4]["remotion"].update(layout="C"))

    def test_too_many_steps(self):
        self._bad(lambda s: s["scenes"][3]["remotion"].update(steps=[{"text": f"Step {k}"} for k in range(6)]))


class OriginalityTest(unittest.TestCase):
    def test_kit_scene_counts_in_the_layout(self):
        from pipeline import originality
        s = load_script(EX)
        plain = copy.deepcopy(s)
        for sc in plain["scenes"]:
            sc.pop("remotion", None)
        self.assertIn("card>thermo", originality.structure(s))
        self.assertNotEqual(originality.structure(s), originality.structure(plain))


class ModeTest(unittest.TestCase):
    def test_default_is_classic(self):
        self.assertEqual(rs.mode({}, "RM-S010"), "classic")
        self.assertEqual(rs.mode({"renderer": "something"}, "RM-S010"), "classic")

    def test_config_mixed(self):
        self.assertEqual(rs.mode({"renderer": "mixed"}, "RM-S010"), "mixed")

    def test_test_override_only_for_test_items(self):
        with mock.patch.dict(os.environ, {"REMOTION_TEST": "true"}):
            self.assertEqual(rs.mode({}, "TEST-SHORT-003"), "mixed")
            self.assertEqual(rs.mode({}, "RM-S010"), "classic")

    def test_long_videos_stay_classic(self):
        s = load_script(EX)
        self.assertTrue(rs.wanted(s, {"renderer": "mixed"}, "TEST-SHORT-003"))
        long = copy.deepcopy(s)
        long["format"] = "long_video"
        self.assertFalse(rs.wanted(long, {"renderer": "mixed"}, "TEST-SHORT-003"))
        self.assertFalse(rs.wanted(s, {"renderer": "classic"}, "TEST-SHORT-003"))


class PlanTest(unittest.TestCase):
    def setUp(self):
        self.s = load_script(EX)
        self.tts = fake_tts(self.s)
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "images").mkdir()
        (self.tmp / "images" / "scene_02.png").write_bytes(b"png")

    def test_frames_match_assemble(self):
        segs, _ = timeline(self.s, self.tts)
        want = {g["index"]: round((g["start"] + g["duration"]) * 30) - round(g["start"] * 30)
                for g in segs if g["kind"] == "scene"}
        for index, frames, props, _ in rs.plan("TEST-SHORT-003", self.s, self.tts, self.tmp):
            self.assertEqual(frames, want[index])
            self.assertEqual(props["frames"], frames)
            self.assertEqual((props["width"], props["height"]), (1080, 1920))

    def test_cues_become_times(self):
        jobs = {i: p for i, _, p, _ in rs.plan("TEST-SHORT-003", self.s, self.tts, self.tmp)}
        items = jobs[1]["spec"]["items"]
        self.assertLess(items[0]["t"], items[1]["t"])
        self.assertNotIn("cue", items[0])
        parts = jobs[3]["spec"]["parts"]
        self.assertEqual(parts[0]["t"], 0.2)          # start: seconds
        self.assertEqual(parts[0]["at"], [0.3, 0.3])  # at: position, untouched
        steps = [st["t"] for st in jobs[4]["spec"]["steps"]]
        self.assertEqual(steps, sorted(steps))

    def test_reveal_uses_the_scene_picture(self):
        jobs = {i: (p, plate) for i, _, p, plate in rs.plan("TEST-SHORT-003", self.s, self.tts, self.tmp)}
        props, plate = jobs[2]
        self.assertEqual(props["spec"]["image"], "plate_02.png")
        self.assertEqual(plate.name, "scene_02.png")

    def test_reveal_without_picture_falls_back(self):
        (self.tmp / "images" / "scene_02.png").unlink()
        self.assertNotIn(2, [i for i, *_ in rs.plan("TEST-SHORT-003", self.s, self.tts, self.tmp)])

    def test_layout_is_fixed_by_id(self):
        a = rs.pick_layout("RM-S010", 3, {})
        self.assertEqual(a, rs.pick_layout("RM-S010", 3, {}))
        self.assertEqual(rs.pick_layout("RM-S010", 3, {"layout": "B"}), "B")
        self.assertEqual({rs.pick_layout(f"RM-S{k:03d}", 1, {}) for k in range(20)}, {"A", "B"})

    def test_props_are_json(self):
        for _, _, props, _ in rs.plan("TEST-SHORT-003", self.s, self.tts, self.tmp):
            json.dumps(props)


class ClipForTest(unittest.TestCase):
    def test_only_listed_existing_clips(self):
        d = Path(tempfile.mkdtemp())
        self.assertIsNone(rs.clip_for(d, 1))
        (d / "remotion" / "clips").mkdir(parents=True)
        (d / "remotion" / "clips" / "scene_01.mp4").write_bytes(b"x")
        (d / "remotion" / "remotion.json").write_text(json.dumps({"scenes": {"1": "clips/scene_01.mp4",
                                                                            "2": "clips/scene_02.mp4"}}))
        self.assertEqual(rs.clip_for(d, 1).name, "scene_01.mp4")
        self.assertIsNone(rs.clip_for(d, 2))
        self.assertIsNone(rs.clip_for(d, 3))


if __name__ == "__main__":
    unittest.main()
