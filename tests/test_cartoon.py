"""Offline checks for the cartoon mix (toon, wrongright, tally kit scenes): no node, no network."""
import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import autopilot, captions, music, originality, remotion_scenes as rs, short_openings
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
EX2 = EXAMPLES / "TEST-SHORT-005.md"
EX3 = EXAMPLES / "TEST-SHORT-006.md"
PARTS = ROOT / "remotion" / "src" / "kit" / "toon" / "parts.tsx"
ON = {"renderer": "mixed", "cartoon_scenes": True}


def ts_list(name):
    m = re.search(rf"export const {name} = \[(.*?)\] as const", PARTS.read_text(), re.S)
    return tuple(re.findall(r'"([a-z_]+)"', m.group(1)))


def ts_keys(name):
    body = PARTS.read_text().split(f"export const {name}", 1)[1].split("\n};", 1)[0]
    return tuple(re.findall(r"^  ([a-z_]+): ", body, re.M))


class ListsMatchTest(unittest.TestCase):
    def test_python_and_remotion_agree(self):
        for name in ("MACHINES", "MOODS", "EFFECTS", "ICONS", "POINTERS", "FACES", "TRANSITIONS"):
            self.assertEqual(getattr(rs, name), ts_list(name), name)
        self.assertEqual(rs.PALETTES, ts_keys("PALETTES"))
        self.assertEqual(tuple(rs.PARTS), ts_keys("PARTS"))

    def test_parts_names_match(self):
        body = PARTS.read_text().split("export const PARTS", 1)[1].split("\n};", 1)[0]
        for machine, parts in rs.PARTS.items():
            line = re.search(rf"^  {machine}: \{{(.*)\}},$", body, re.M).group(1)
            self.assertEqual(parts, tuple(re.findall(r"([a-z_]+): \[", line)), machine)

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
        self._bad(lambda s: s["scenes"][0]["remotion"].update(say=[{"text": "x" * 33, "cue": "skip that"}]))

    def test_bubble_cue_not_spoken(self):
        self._bad(lambda s: s["scenes"][0]["remotion"].update(say=[{"text": "Skip it", "cue": "never said"}]))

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
        s["scenes"][3]["remotion"]["say"] = [{"text": "How dirty is this?", "cue": "check how dirty"},
                                             {"text": "Washing to match", "cue": "to match"}]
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


class BrightStyleTest(unittest.TestCase):
    def setUp(self):
        self.s = load_script(EX)
        self.jobs = {i: p for i, _, p, _ in rs.plan("TEST-SHORT-004", self.s, fake_tts(self.s), Path(tempfile.mkdtemp()), ON)}

    def test_neighbouring_scenes_differ_in_colour(self):
        slots = [self.jobs[i]["spec"]["style"]["slot"] for i in sorted(self.jobs)]
        self.assertTrue(all(a != b for a, b in zip(slots, slots[1:])), slots)

    def test_big_words_replace_the_title(self):
        sp = self.jobs[2]["spec"]
        self.assertNotIn("title", sp)
        self.assertEqual([w["text"] for w in sp["words"]][:2], ["By hand", "27 gallons"])
        self.assertEqual(self.jobs[1]["spec"]["words"][0]["t"], 0.0)

    def test_words_are_short(self):
        s = load_script(EX)
        s["scenes"][0]["remotion"]["words"][0]["text"] = "Four whole words here"
        validate_script(s)
        self.assertEqual(len(s["_remotion_dropped"]), 1)

    def test_pointer_needs_a_real_part(self):
        s = load_script(EX)
        s["scenes"][0]["remotion"]["points"][0]["part"] = "engine"
        validate_script(s)
        self.assertEqual(len(s["_remotion_dropped"]), 1)

    def test_no_quiet_stretch_over_two_seconds(self):
        self.assertEqual(rs.beats([], 6.0), [1.8, 3.6])
        for dur in (3.0, 6.5, 9.0):
            pts = sorted([0.0, dur] + rs.beats([1.0], dur) + [1.0])
            self.assertTrue(all(b - a <= rs.BEAT_GAP + 1e-6 or b == dur for a, b in zip(pts, pts[1:])))

    def test_points_and_zoom_timed(self):
        sp = self.jobs[4]["spec"]
        self.assertEqual(sp["zoom"][0]["part"], "display")
        self.assertIn("t", sp["points"][0])


class NoTemplateTest(unittest.TestCase):
    def setUp(self):
        self.a = load_script(EX)
        self.b = load_script(EX2)

    def _as(self, s, sid):
        s = copy.deepcopy(s)
        s["id"] = sid
        return s

    def test_samples_differ_in_every_choice(self):
        la, lb = originality.look(self.a), originality.look(self.b)
        for k in ("palette", "opening", "pointer", "face", "transition"):
            self.assertNotEqual(la[k], lb[k], k)
        self.assertNotEqual(originality.structure(self.a), originality.structure(self.b))

    def test_declared_opening_must_be_real(self):
        s = copy.deepcopy(self.b)
        s["cartoon"]["opening"] = "question"
        why = short_openings.style_problems(s, ON)
        self.assertTrue(any("does not open that way" in w for w in why))
        self.assertEqual(short_openings.style_problems(self.a, ON), [])
        self.assertEqual(short_openings.style_problems(self.b, ON), [])

    def test_look_must_be_named_when_on(self):
        s = copy.deepcopy(self.a)
        s.pop("cartoon")
        self.assertEqual(len(short_openings.style_problems(s, ON)), 2)
        self.assertEqual(short_openings.style_problems(s, {"renderer": "mixed"}), [])

    def test_unknown_look_value_dropped(self):
        s = load_script(EX)
        s["cartoon"]["palette"] = "neon"
        validate_script(s)
        self.assertNotIn("palette", s["cartoon"])

    def test_same_palette_as_the_short_before(self):
        prev = self._as(self.a, "RM-S040")
        new = self._as(self.b, "RM-S041")
        new["cartoon"]["palette"] = "sunny"
        why = originality.look_reasons([new], [prev])["RM-S041"]
        self.assertTrue(any("same cartoon palette" in w for w in why))

    def test_different_looks_pass(self):
        prev = self._as(self.a, "RM-S040")
        new = self._as(self.b, "RM-S041")
        self.assertEqual(originality.look_reasons([new], [prev])["RM-S041"], [])

    def test_same_whole_look_recently(self):
        old = self._as(self.a, "RM-S040")
        mid = self._as(self.b, "RM-S041")
        new = self._as(self.a, "RM-S042")
        why = originality.look_reasons([new], [old, mid])["RM-S042"]
        self.assertTrue(any("same cartoon look as RM-S040" in w for w in why))

    def test_batch_palette_limit(self):
        batch = [self._as(self.a, f"RM-S05{k}") for k in range(3)]
        self.assertTrue(any("palette sunny" in w for w in originality.look_variety(batch)))

    def test_old_shorts_without_cartoon_are_ignored(self):
        old = load_script(EXAMPLES / "TEST-SHORT-003.md")
        old["id"] = "RM-S040"
        self.assertFalse(originality.is_cartoon(old))
        self.assertEqual(originality.look_reasons([self._as(self.a, "RM-S041")], [old])["RM-S041"], [])

    def test_wired_into_check_batch(self):
        prev = self._as(self.a, "RM-S040")
        new = self._as(self.b, "RM-S041")
        new["cartoon"]["opening"] = "question"   # same as the Short before it (and not what scene 1 does)
        per, _ = originality.check_batch([(new, "")], [prev])
        self.assertTrue(any("same cartoon opening" in w for w in per["RM-S041"]))


class VersusTest(unittest.TestCase):
    def setUp(self):
        self.s = load_script(EX3)

    def test_example_is_valid(self):
        self.assertNotIn("_remotion_dropped", self.s)
        self.assertEqual(short_openings.opening_of(self.s), ["versus"])
        self.assertEqual(short_openings.style_problems(self.s, ON), [])

    def test_only_for_comparison_topics(self):
        s = copy.deepcopy(self.s)
        s["hook_type"] = "question"
        self.assertTrue(any("comparison topics only" in w for w in short_openings.style_problems(s, ON)))

    def test_bad_side_dropped(self):
        s = load_script(EX3)
        s["scenes"][0]["remotion"]["left"]["label"] = "A very long label here"
        validate_script(s)
        self.assertEqual(len(s["_remotion_dropped"]), 1)

    def test_props(self):
        jobs = {i: p for i, _, p, _ in rs.plan("TEST-SHORT-006", self.s, fake_tts(self.s), Path(tempfile.mkdtemp()), ON)}
        sp = jobs[1]["spec"]
        self.assertEqual((sp["left"]["machine"], sp["right"]["machine"]), ("fuse_box", "panel"))
        self.assertLessEqual(sp["vs_t"], sp["right"]["t"] + 0.01)
        self.assertEqual(jobs[5]["spec"]["right"]["moods"][0]["t"], 0.0)
        self.assertEqual(jobs[2]["spec"]["effects"][0]["kind"], "current")

    def test_three_samples_all_differ(self):
        looks = [originality.look(load_script(p)) for p in (EX, EX2, EX3)]
        for k in ("palette", "opening", "pointer", "face", "transition"):
            self.assertEqual(len({lk[k] for lk in looks}), 3, k)


class WordBoxTest(unittest.TestCase):
    def setUp(self):
        self.s = load_script(EX3)

    def test_box_under_every_spoken_word(self):
        ass, _, n = captions.build(self.s, fake_tts(self.s), word_box=True)
        boxes = [ln for ln in ass.splitlines() if ln.startswith("Dialogue: 0,") and "\\p1" in ln]
        words = [ln for ln in ass.splitlines() if ln.startswith("Dialogue: 1,")]
        self.assertGreater(n, 0)
        self.assertEqual(len(boxes), len(words))

    def test_off_keeps_the_old_captions(self):
        ass, _, _ = captions.build(self.s, fake_tts(self.s))
        self.assertNotIn("\\p1", ass)

    def test_boxes_follow_each_other_left_to_right(self):
        st = captions.STYLE["short"]
        b = captions.WordBox(st).boxes(["the", "same", "job."])
        self.assertTrue(b[0][2] < b[1][2] < b[2][2])
        self.assertTrue(all(st["ml"] - 20 <= x0 and x1 <= st["resx"] - st["mr"] + 20 for x0, _, x1, _ in b))

    def test_too_wide_falls_back(self):
        self.assertIsNone(captions.WordBox(captions.STYLE["short"]).boxes(["extraordinarily", "uncomfortable", "machines"]))


class MusicRotationTest(unittest.TestCase):
    ROWS = [{"file_name": f"track{k:02d}.mp3"} for k in range(14)]

    def test_neighbouring_shorts_never_share_a_track(self):
        picks = [music.pick(self.ROWS, f"RM-S{n:03d}", rotate=True)["file_name"] for n in range(20, 60)]
        self.assertTrue(all(a != b for a, b in zip(picks, picks[1:])))
        self.assertEqual(len(set(picks)), 14)

    def test_off_keeps_the_old_pick(self):
        self.assertEqual(music.pick(self.ROWS, "RM-S030"), music.pick(self.ROWS, "RM-S030", rotate=False))


if __name__ == "__main__":
    unittest.main()
