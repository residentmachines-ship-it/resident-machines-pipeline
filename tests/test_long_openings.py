"""Long-video openings: the answer first, no slow intro, no sting right after the hook."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("WORK_DIR", "/tmp/rm-test-work")

from pipeline.long_openings import long_problems  # noqa: E402

PIC = {"type": "flux", "prompt": "a fridge cut away"}
CARD = {"type": "card", "title": "Words"}


def long(scenes, **kw):
    return dict({"id": "RM-L010", "format": "long_video", "scenes": scenes, "sting_after_scene": 0}, **kw)


class LongOpenings(unittest.TestCase):
    def test_good_opening_passes(self):
        s = long([{"narration": "Your fridge never makes cold. It pumps heat out of the box, and you can feel it on the coils.",
                   "visual": PIC}, {"narration": "Here is how that loop works.", "visual": CARD}])
        self.assertEqual(long_problems(s), [])

    def test_card_first_and_long_first_line(self):
        w = long_problems(long([{"narration": "word " * 40, "visual": CARD}]))
        self.assertTrue(any("not a card" in x for x in w))
        self.assertTrue(any("40 words" in x for x in w))

    def test_slow_intro_fails(self):
        s = long([{"narration": "The light comes on at once.", "visual": PIC},
                  {"narration": "Before we start, a few words we'll use a lot.", "visual": CARD}])
        self.assertTrue(any("slow intro" in x for x in long_problems(s)))

    def test_sting_rule(self):
        base = [{"narration": "The light comes on at once.", "visual": PIC}]
        self.assertTrue(any("sting" in x for x in long_problems(long(base, sting_after_scene=1))))
        self.assertTrue(any("sting" in x for x in long_problems({"format": "long_video", "scenes": base})))
        self.assertEqual(long_problems(long(base, sting_after_scene=3)), [])

    def test_subscribe_at_the_end_is_fine(self):
        s = long([{"narration": "The light comes on at once.", "visual": PIC},
                  {"narration": "Here is the trip.", "visual": PIC},
                  {"narration": "Subscribe for more of the machines you live with.", "visual": CARD}])
        self.assertEqual(long_problems(s), [])

    def test_shorts_are_not_checked_here(self):
        self.assertEqual(long_problems({"format": "short", "scenes": [{"visual": CARD}]}), [])


if __name__ == "__main__":
    unittest.main()
