"""Offline checks for the realistic look (photo, photovs kit scenes over FLUX photos): no node, no network."""
import copy
import tempfile
import unittest
from pathlib import Path

from pipeline import images, originality, remotion_scenes as rs
from pipeline.common import EXAMPLES, load_script, validate_script
from tests.test_cartoon import fake_tts

EX = EXAMPLES / "TEST-SHORT-007.md"
ON = {"renderer": "mixed", "realistic_scenes": True}


def preview():
    return load_script(EX)


def with_pictures(n):
    """An item folder holding scene_01.png ... scene_NN.png, as images.py leaves it."""
    d = Path(tempfile.mkdtemp())
    (d / "images").mkdir()
    for i in range(1, n + 1):
        (d / "images" / f"scene_{i:02d}.png").write_bytes(b"png")
    return d


class PreviewTest(unittest.TestCase):
    def test_preview_is_valid(self):
        validate_script(preview())

    def test_every_scene_is_a_photo(self):
        for sc in preview()["scenes"]:
            self.assertEqual(sc["visual"]["type"], "flux")
            self.assertIn(sc["visual"]["style"], ("photo", "macro", "studio"))
            self.assertEqual(sc["remotion"]["scene"], "photo")

    def test_off_means_classic_pictures(self):
        s = preview()
        self.assertEqual(rs.plan("RM-S040", s, fake_tts(s), Path(tempfile.mkdtemp()), {"renderer": "mixed"}), [])

    def test_on_plans_every_scene_with_its_own_plate(self):
        s = preview()
        jobs = rs.plan("RM-S040", s, fake_tts(s), with_pictures(3), ON)
        self.assertEqual(len(jobs), 3)
        for i, _, p, _ in jobs:
            self.assertEqual(p["spec"]["image"], f"plate_{i:02d}.png")


class FromSceneTest(unittest.TestCase):
    def test_reuses_an_earlier_photo(self):
        s = preview()
        sc = copy.deepcopy(s["scenes"][1])
        sc["narration"] = "The same spray arm spins again for the rinse."
        sc["remotion"] = {"scene": "photo", "from_scene": 2, "move": "pull_out",
                          "words": [{"text": "Rinse"}]}
        s["scenes"].append(sc)
        validate_script(s)
        jobs = {i: p for i, _, p, _ in rs.plan("RM-S040", s, fake_tts(s), with_pictures(4), ON)}
        self.assertEqual(jobs[4]["spec"]["image"], "plate_02.png")

    def test_from_scene_must_be_a_number(self):
        s = preview()
        s["scenes"][2]["remotion"]["from_scene"] = "two"
        validate_script(s)   # a bad block is dropped, the classic picture stays
        self.assertNotIn("remotion", s["scenes"][2])
        self.assertTrue(any("from_scene" in e for e in s["_remotion_dropped"]))


class StudioLightTest(unittest.TestCase):
    def test_backdrop_light_goes_into_the_prompt(self):
        sc = preview()["scenes"][0]
        self.assertIn("soft warm amber", images.flux_prompt(sc["visual"]))

    def test_photo_styles_ask_for_a_photo(self):
        for st in ("photo", "macro", "studio"):
            self.assertIn("photo", images.STYLES[st].lower())
            self.assertNotIn("cartoon", images.STYLES[st].lower().split("no ")[0])


def short(n, **look):
    s = preview()
    s["id"] = f"RM-S{n:03d}"
    s["look"] = {"mode": "realistic", **look}
    return s


class RealLookGateTest(unittest.TestCase):
    def test_realistic_counts_as_styled(self):
        self.assertTrue(originality.is_cartoon(short(40)))
        self.assertEqual(originality._keys(short(40))[0], "grade")

    def test_same_grade_as_the_short_before_fails(self):
        a = short(40, grade="warm", opening="close_up", focus="ring", camera="push_in", transition="pop")
        b = short(41, grade="warm", opening="question", focus="bracket", camera="pan", transition="wipe")
        why = originality.look_reasons([b], [a])["RM-S041"]
        self.assertTrue(any("grade" in w for w in why), why)

    def test_different_grade_and_opening_passes(self):
        a = short(40, grade="warm", opening="close_up", focus="ring", camera="push_in", transition="pop")
        b = short(41, grade="cool", opening="question", focus="ring", camera="push_in", transition="pop")
        self.assertEqual(originality.look_reasons([b], [a])["RM-S041"], [])

    def test_batch_needs_varied_camera(self):
        grades = rs.GRADES
        batch = [short(40 + i, grade=grades[i % len(grades)], opening=rs.OPENINGS[i % len(rs.OPENINGS)],
                       focus="ring", camera="push_in", transition=rs.TRANSITIONS[i % len(rs.TRANSITIONS)])
                 for i in range(4)]
        why = originality.look_variety(batch)
        self.assertTrue(any("camera" in w for w in why), why)
        self.assertTrue(any("focus" in w for w in why), why)


class RealismCheckTest(unittest.TestCase):
    def setUp(self):
        from pipeline import short_openings
        self.so = short_openings

    def test_preview_passes(self):
        s = preview()
        self.assertEqual(self.so.text_slide_problems(s, ON), [])
        self.assertEqual(self.so.style_problems(s, ON), [])

    def test_drawn_scene_fails(self):
        s = preview()
        s["scenes"][2]["remotion"] = {"scene": "tally", "groups": []}
        why = self.so.text_slide_problems(s, ON)
        self.assertTrue(any("drawn" in w for w in why), why)

    def test_photovs_needs_a_comparison(self):
        s = preview()
        s["scenes"][1]["remotion"] = {"scene": "photovs", "right_scene": 3,
                                      "left": {"label": "A"}, "right": {"label": "B"}}
        why = self.so.style_problems(s, ON)
        self.assertTrue(any("comparison" in w for w in why), why)
        s["hook_type"] = "comparison"
        self.assertFalse(any("comparison" in w for w in self.so.style_problems(s, ON)))

    def test_off_means_no_checks(self):
        s = preview()
        s["scenes"][2]["remotion"] = {"scene": "tally", "groups": []}
        self.assertEqual(self.so.text_slide_problems(s, {"renderer": "mixed"}), [])


class CaptionBandTest(unittest.TestCase):
    def test_chip_on_the_subtitle_line_is_lifted(self):
        self.assertEqual(rs.clear_of_captions([0.5, 0.66]), [0.5, 0.55])
        self.assertEqual(rs.clear_of_captions([0.5, 0.8]), [0.5, 0.8])


class MixTest(unittest.TestCase):
    def test_pull_apart_shows_the_outside_photo_then_the_inside(self):
        s = load_script(EXAMPLES / "TEST-SHORT-009.md")
        self.assertIsNone(s.get("_remotion_dropped"))
        jobs = {i: (p, pl) for i, _, p, pl in rs.plan("TEST-SHORT-009", s, fake_tts(s), with_pictures(5), ON)}
        spec, plates = jobs[3][0]["spec"], jobs[3][1]
        self.assertEqual(spec["image"], "plate_03.png")
        self.assertEqual(spec["apart"]["image"], "plate_01.png")
        self.assertIn("plate_01.png", [n for _, n in plates])

    def test_wrong_right_over_a_real_photo(self):
        s = load_script(EXAMPLES / "TEST-SHORT-008.md")
        self.assertIsNone(s.get("_remotion_dropped"))
        jobs = {i: p for i, _, p, _ in rs.plan("TEST-SHORT-008", s, fake_tts(s), with_pictures(6), ON)}
        self.assertEqual(jobs[3]["kind"], "rwrongright")
        self.assertEqual(jobs[3]["spec"]["image"], "plate_02.png")
        self.assertLess(jobs[3]["spec"]["wrong"]["t"], jobs[3]["spec"]["right"]["t"])

    def test_pinned_chip_keeps_its_dot_on_the_part(self):
        s = load_script(EXAMPLES / "TEST-SHORT-008.md")
        jobs = {i: p for i, _, p, _ in rs.plan("TEST-SHORT-008", s, fake_tts(s), with_pictures(6), ON)}
        self.assertEqual(jobs[4]["spec"]["chips"][0]["point"], [0.5, 0.52])


class WrongRightCrossTest(unittest.TestCase):
    def test_cross_sits_on_the_mistake_and_reuses_the_sink_photo(self):
        s = load_script(EXAMPLES / "TEST-SHORT-008.md")
        jobs = {i: p for i, _, p, _ in rs.plan("TEST-SHORT-008", s, fake_tts(s), with_pictures(6), ON)}
        self.assertEqual(jobs[3]["spec"]["image"], "plate_02.png")
        self.assertEqual(jobs[3]["spec"]["wrong"]["point"], [0.63, 0.3])


class ApartHoldTest(unittest.TestCase):
    def test_fuse_pull_apart_takes_two_seconds(self):
        s = load_script(EXAMPLES / "TEST-SHORT-009.md")
        jobs = {i: p for i, _, p, _ in rs.plan("TEST-SHORT-009", s, fake_tts(s), with_pictures(5), ON)}
        self.assertEqual(jobs[3]["spec"]["apart"]["secs"], 2.0)


class CropTest(unittest.TestCase):
    def test_closer_crop_keeps_the_frame_size(self):
        from PIL import Image
        im = Image.new("RGB", (1080, 1920))
        self.assertEqual(images.crop_in(im, {"center": [0.5, 0.33], "zoom": 1.8}, 1080, 1920).size, (1080, 1920))


class SoftenTest(unittest.TestCase):
    def test_sharp_part_stays_and_the_rest_softens(self):
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (400, 700), (0, 0, 0))
        d = ImageDraw.Draw(im)
        for x in range(0, 400, 8):
            d.line([(x, 0), (x, 700)], fill=(255, 255, 255), width=3)
        out = images.soften(im, [0.3, 0.4, 0.7, 0.7], [])
        spread = lambda box: max(p[0] for p in out.crop(box).getdata()) - min(p[0] for p in out.crop(box).getdata())
        self.assertGreater(spread((180, 400, 220, 440)), 200)   # in focus: stripes kept
        self.assertLess(spread((20, 20, 60, 60)), 120)          # background: stripes melted


class AdoptionChecksTest(unittest.TestCase):
    def setUp(self):
        from pipeline import short_openings
        self.so = short_openings

    def test_drawn_infographic_fails_the_realism_check(self):
        s = preview()
        s["scenes"][1]["remotion"] = {"scene": "number", "value": 27}
        self.assertTrue(any("drawn" in w for w in self.so.text_slide_problems(s, ON)))

    def test_a_short_without_the_realistic_look_is_sent_back(self):
        s = preview()
        s.pop("look")
        self.assertTrue(any("look" in w for w in self.so.style_problems(s, ON)))

    def test_more_than_five_photos_is_sent_back(self):
        s = preview()
        for k in range(3):
            sc = copy.deepcopy(s["scenes"][2])
            sc["visual"]["prompt"] += f" variant {k}"
            s["scenes"].append(sc)
        self.assertTrue(any("photos" in w for w in self.so.text_slide_problems(s, ON)))

    def test_both_samples_pass_intake(self):
        for n in ("007", "008", "009"):
            s = load_script(EXAMPLES / f"TEST-SHORT-{n}.md")
            self.assertEqual(self.so.text_slide_problems(s, ON) + self.so.style_problems(s, ON), [], n)
