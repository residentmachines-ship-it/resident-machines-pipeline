"""Short openings: answer first, short, no bait, related_long must be live."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("WORK_DIR", "/tmp/rm-test-work")

from pipeline.short_openings import short_problems  # noqa: E402

PIC = {"type": "flux", "prompt": "a breaker panel cut away"}
CARD = {"type": "card", "title": "Breaker vs fuse"}


def short(scenes, **kw):
    return dict({"id": "RM-S020", "format": "short", "title": "Breaker vs fuse", "scenes": scenes}, **kw)


ROWS = [{"id": "RM-L003", "format": "long_video", "status": "PUBLISHED", "yt_post_id": "abc"},
        {"id": "RM-L009", "format": "long_video", "status": "APPROVED", "yt_post_id": ""},
        {"id": "RM-S003", "format": "short", "status": "PUBLISHED", "yt_post_id": "x"}]


class ShortOpenings(unittest.TestCase):
    def test_good_short_passes(self):
        s = short([{"narration": "A fuse melts. A breaker flips. Both stop too much current.", "visual": PIC},
                   {"narration": "Why do breakers trip? Our eight-minute video covers all four causes.",
                    "visual": CARD}], related_long="RM-L003")
        self.assertEqual(short_problems(s, ROWS), [])

    def test_card_opening_fails(self):
        s = short([{"narration": "A fuse and a breaker do the same job.", "visual": CARD}])
        self.assertTrue(any("answer picture" in w for w in short_problems(s)))

    def test_title_card_fails(self):
        s = short([{"narration": "A fuse melts.", "visual": PIC, "on_screen": "Breaker vs fuse!"}])
        self.assertTrue(any("title card" in w for w in short_problems(s)))

    def test_long_first_line_and_too_many_words(self):
        s = short([{"narration": "word " * 25, "visual": PIC}, {"narration": "more " * 90, "visual": CARD}])
        w = short_problems(s)
        self.assertTrue(any("first line" in x for x in w))
        self.assertTrue(any("115 words" in x for x in w))

    def test_bait_fails(self):
        s = short([{"narration": "A fuse melts. Comment below which one you have.", "visual": PIC}])
        self.assertTrue(any("bait" in w for w in short_problems(s)))

    def test_related_long_must_be_live_long_video(self):
        base = [{"narration": "A fuse melts.", "visual": PIC}]
        self.assertTrue(any("not live" in w for w in short_problems(short(base, related_long="RM-L009"), ROWS)))
        self.assertTrue(any("not a long video" in w for w in short_problems(short(base, related_long="RM-S003"), ROWS)))
        self.assertTrue(any("not a long video" in w for w in short_problems(short(base, related_long="RM-L777"), ROWS)))

    def test_long_videos_are_not_checked_here(self):
        self.assertEqual(short_problems({"format": "long_video", "scenes": [{"visual": CARD}]}), [])


if __name__ == "__main__":
    unittest.main()
