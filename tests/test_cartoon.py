"""Offline checks for the cartoon mix (toon, wrongright, tally kit scenes): no node, no network."""
import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import autopilot, remotion_scenes as rs, short_openings
from pipeline.common import EXAMPLES, ROOT, load_script, validate_script


def fake_tts(s):
    """Word timings: each scene's narration spoken at 0.3 s per word."""
    scenes = []
    for i, sc in enumerate(s["scenes"], start=1):
        words = (sc.get("narration") or "").split()
        scenes.append({"index": i, "duration": 0.3 * len(words), "wav": f"tts/{i}.wav" if words else None,
                       "words": [{"text": w, "start": 0.3 * k, "end": 0.3 * k + 0.25} for k, w in enumerate(words)]})
    return {"sample_rate": 24000, "scenes": scenes}

EX = EXAMPLES / "TEST-SHORT-004.md"
PARTS = ROOT / "remotion" / "src" / "kit" / "toon" / "parts.tsx"
ON = {"renderer": "mixed", "cartoon_scenes": True}


def ts_list(name):
    m = re.search(rf"export const {name} = \[(.*?)\] as const", PARTS.read_text(), re.S)
    return tuple(re.findall(r'"([a-z_]+)"', m.group(1)))


class ListsMatchTest(unittest.TestCase):
    def test_python_and_remotion_agree(self):
        for name in ("MACHINES", "MOODS", "EFFECTS", "ICONS"):
            self.assertEqual(getattr(rs, name), ts_list(name), name)

    def test_no_shocked_or_scared_faces(self):
        for bad in ("shocked", "scared", "angry", "crying"):
            self.assertNotIn(bad, rs.MOODS)

    def test_router_knows_the_new_scenes(self):
        router = (ROOT / "remotion" / "src" / "SceneRouter.tsx").read_text()
        for kind in rs.CARTOON:
            self.assertIn(f'case "{kind}"', router)


class ValidateTest(unittest.TestCase):
    def test_example_is_valid(self):
        s = load_script(EX)
        self.assertEqual([(sc.get("remotion") or {}).get("scene") for sc in s["scenes"]],
                         ["toon", "tally", "wrongright", "toon", "toon"])
        self.assertNotIn("_remotion_dropped", s)

    def test_every_scene_keeps_a_classic_visual(self):
        for sc in load_script(EX)["scenes"]:
            self.assertIn(sc["visual"]["type"], ("flux", "card", "diagram"))

    def _bad(self, change):
        s = load_script(EX)
        change(s)
        validate_script(s)
        self.assertEqual(len(s.get("_remotion_dropped", [])), 1, s.get("_remotion_dropped"))

    def test_unknown_machine(self):
        self._bad(lambda s: s["scenes"][0]["remotion"].update(machine="robot"))

    def test_shocked_mood_is_refused(self):
        self._bad(lambda s: s["scenes"][0]["remotion"]["moods"].append({"mood": "shocked"}))

    def test_bubble_too_long(self):
        self._bad(lambda s: s["scenes"][0]["remotion"]["say"][0].update(text="x" * 33))

    def test_bubble_cue_not_spoken(self):
        self._bad(lambda s: s["scenes"][0]["remotion"]["say"][0].update(cue="never said"))

    def test_too_many_effects(self):
        self._bad(lambda s: s["scenes"][0]["remotion"].update(effects=[{"kind": "heat"}] * 4))

    def test_tally_too_big(self):
        self._bad(lambda s: s["scenes"][1]["remotion"]["groups"][0].update(value=31))

    def test_tally_odd_fraction(self):
        self._bad(lambda s: s["scenes"][1]["remotion"]["groups"][0].update(value=2.3))

    def test_tally_unknown_icon(self):
        self._bad(lambda s: s["scenes"][1]["remotion"]["groups"][0].update(icon="dollar"))

    def test_right_way_after_wrong_way(self):
        def swap(s):
            r = s["scenes"][2]["remotion"]
            r["wrong"]["cue"], r["right"]["cue"] = r["right"]["cue"], r["wrong"]["cue"]
        self._bad(swap)


class SwitchTest(unittest.TestCase):
    def setUp(self):
        self.s = load_script(EX)
        self.tts = fake_tts(self.s)
        self.tmp = Path(tempfile.mkdtemp())

    def test_off_by_default(self):
        self.assertFalse(rs.cartoon({}, "RM-S030"))
        self.assertFalse(rs.cartoon({"cartoon_scenes": "yes"}, "RM-S030"))
        self.assertTrue(rs.cartoon({"cartoon_scenes": True}, "RM-S030"))

    def test_off_means_classic_pictures(self):
        real = copy.deepcopy(self.s)
        real["id"] = "RM-S030"
        self.assertFalse(rs.wanted(real, {"renderer": "mixed"}, "RM-S030"))
        self.assertEqual(rs.plan("RM-S030", real, self.tts, self.tmp, {"renderer": "mixed"}), [])
        self.assertTrue(rs.wanted(real, ON, "RM-S030"))
        self.assertEqual(len(rs.plan("RM-S030", real, self.tts, self.tmp, ON)), 5)

    def test_needs_mixed_renderer_too(self):
        self.assertFalse(rs.wanted(self.s, {"cartoon_scenes": True}, "RM-S030"))

    def test_test_runs_only_for_test_items(self):
        with mock.patch.dict(os.environ, {"REMOTION_TEST": "true"}):
            self.assertTrue(rs.cartoon({}, "TEST-SHORT-004"))
            self.assertFalse(rs.cartoon({}, "RM-S030"))

    def test_other_kit_scenes_unchanged_when_off(self):
        s3 = load_script(EXAMPLES / "TEST-SHORT-003.md")
        self.assertTrue(rs.wanted(s3, {"renderer": "mixed"}, "RM-S030"))


class PropsTest(unittest.TestCase):
    def setUp(self):
        s = load_script(EX)
        self.jobs = {i: p for i, _, p, _ in rs.plan("TEST-SHORT-004", s, fake_tts(s), Path(tempfile.mkdtemp()), ON)}

    def test_first_mood_from_the_start(self):
        moods = self.jobs[1]["spec"]["moods"]
        self.assertEqual(moods[0]["t"], 0.0)
        self.assertGreater(moods[1]["t"], 0.0)
        self.assertEqual(self.jobs[1]["spec"]["machine"], "dishwasher")

    def test_bubbles_follow_cues(self):
        say = self.jobs[4]["spec"]["say"]
        self.assertLess(say[0]["t"], say[1]["t"])
        self.assertNotIn("cue", say[0])

    def test_right_way_comes_later(self):
        sp = self.jobs[3]["spec"]
        self.assertGreaterEqual(sp["right"]["t"], sp["wrong"]["t"] + 0.8)

    def test_tally_groups(self):
        g = self.jobs[2]["spec"]["groups"]
        self.assertEqual([x["value"] for x in g], [27, 3.5])
        self.assertEqual(g[1]["display"], "3.5")
        self.assertEqual(self.jobs[2]["spec"]["each"], "1 jug = 1 gallon")

    def test_props_are_json(self):
        for p in self.jobs.values():
            json.dumps(p)
            self.assertIn(p["layout"], ("A", "B"))


class TextSlideTest(unittest.TestCase):
    def setUp(self):
        self.s = load_script(EX)

    def test_off_checks_nothing(self):
        plain = copy.deepcopy(self.s)
        for sc in plain["scenes"]:
            sc.pop("remotion", None)
        self.assertEqual(short_openings.text_slide_problems(plain, {"renderer": "mixed"}), [])
        self.assertEqual(short_openings.text_slide_problems(plain, {"cartoon_scenes": True}), [])

    def test_example_passes(self):
        self.assertEqual(short_openings.text_slide_problems(self.s, ON), [])

    def test_one_plain_card_is_fine(self):
        s = copy.deepcopy(self.s)
        s["scenes"][3].pop("remotion")
        self.assertEqual(short_openings.text_slide_problems(s, ON), [])

    def test_two_plain_cards_sent_back(self):
        s = copy.deepcopy(self.s)
        s["scenes"][3].pop("remotion")
        s["scenes"][4].pop("remotion")
        why = short_openings.text_slide_problems(s, ON)
        self.assertEqual(len(why), 1)
        self.assertIn("2 text slides (scenes 4, 5)", why[0])

    def test_needs_one_cartoon_scene(self):
        s = load_script(EXAMPLES / "TEST-SHORT-003.md")
        why = short_openings.text_slide_problems(s, ON)
        self.assertTrue(any("at least one cartoon scene" in w for w in why))

    def test_long_videos_untouched(self):
        s = copy.deepcopy(self.s)
        s["format"] = "long_video"
        self.assertEqual(short_openings.text_slide_problems(s, ON), [])

    def test_wired_into_intake(self):
        s = copy.deepcopy(self.s)
        s["id"] = "RM-S030"
        s["scenes"][3].pop("remotion")
        s["scenes"][4].pop("remotion")
        comp = {"RM-S030": {"result": "PASS"}}
        with_on = autopilot.intake_checks(s, "", "RM-S030", set(), comp, [], ON)
        with_off = autopilot.intake_checks(s, "", "RM-S030", set(), comp, [], {"renderer": "mixed"})
        self.assertTrue(any("text slide" in w for w in with_on))
        self.assertFalse(any("text slide" in w for w in with_off))


if __name__ == "__main__":
    unittest.main()
