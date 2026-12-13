import unittest

from pipeline import metadata


def _segs(starts):
    return [{"kind": "scene", "index": i, "start": t} for i, t in enumerate(starts, start=1)]


class Chapters(unittest.TestCase):
    S = {"format": "long_video", "id": "RM-X", "title": "T", "description": "First line.\n\nMore.",
         "sources": ["a"], "ai_disclosure": False, "safety_line": True, "tags": ["heat pump"],
         "scenes": [{"chapter": "Intro"}, {}, {"chapter": "Middle"}, {"chapter": "End"}]}

    def test_chapters_start_at_zero(self):
        c, w = metadata.chapters(self.S, _segs([0.15, 20, 42, 75]), 600)
        self.assertEqual(c, ["0:00 Intro", "0:42 Middle", "1:15 End"])
        self.assertIsNone(w)

    def test_short_chapter_drops_all(self):
        c, w = metadata.chapters(self.S, _segs([0, 20, 42, 75]), 80)
        self.assertEqual(c, [])
        self.assertIn("10 seconds", w)

    def test_shorts_never_get_chapters(self):
        s = dict(self.S, format="short")
        self.assertEqual(metadata.chapters(s, _segs([0, 20, 42, 75]), 600), ([], None))

    def test_description_gets_chapters_caption_does_not(self):
        m = metadata.build(self.S, {}, "youtube", None, None, ["0:00 Intro", "0:42 Middle", "1:15 End"])
        self.assertIn("Chapters:\n0:00 Intro", m["youtube"]["description"])
        self.assertNotIn("Chapters", m["meta"]["caption"])

    def test_no_chapters_keeps_old_output(self):
        a = metadata.build(self.S, {}, "youtube")
        self.assertNotIn("Chapters", a["youtube"]["description"])


class SourceCard(unittest.TestCase):
    def test_links_left_off_the_card(self):
        from PIL import ImageDraw
        from pipeline import images
        calls = []
        orig = ImageDraw.ImageDraw.text
        def spy(self, xy, text, *a, **k):
            calls.append(text)
            return orig(self, xy, text, *a, **k)
        ImageDraw.ImageDraw.text = spy
        try:
            images.draw_sources(1920, 1080, ["U.S. EPA, Refrigerant FAQ - https://www.epa.gov/x"], True)
        finally:
            ImageDraw.ImageDraw.text = orig
        self.assertTrue(any("U.S. EPA, Refrigerant FAQ" in c for c in calls))
        self.assertFalse(any("https://" in c for c in calls))


if __name__ == "__main__":
    unittest.main()
