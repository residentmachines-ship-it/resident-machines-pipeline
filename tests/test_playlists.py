"""Offline tests for pipeline/playlists.py (no network, no secrets).
Run: python -m unittest discover -s tests"""
import datetime as dt
import os
import tempfile
import unittest

os.environ.setdefault("WORK_DIR", tempfile.mkdtemp())
from pipeline import playlists  # noqa: E402

NOW = dt.datetime(2026, 12, 21, 2, 0, tzinfo=dt.timezone.utc)
DEFS = playlists.load_defs()

LAUNCH = {  # title, tags from the launch scripts
    "heat-air": [("How a heat pump works: it moves heat instead of making it", ["heat pump", "home heating", "HVAC explained"]),
                 ("Heat pump in cold weather: where does the heat come from?", ["heat pump", "refrigerant"]),
                 ("What refrigerant does, in 60 seconds", ["refrigerant", "air conditioner", "freon"])],
    "inside-box": [("How a refrigerator works: follow the heat out of the box", ["refrigerator", "kitchen appliances", "fridge"]),
                   ("Refrigerator coils on the back: what they actually do", ["refrigerator", "condenser coils", "kitchen"])],
    "power": [("Why breakers trip: the 4 reasons, explained", ["circuit breaker", "electrical panel", "GFCI breaker"]),
              ("Breaker vs fuse: what's the difference?", ["circuit breaker", "fuse"]),
              ("Why LED bulbs run cool (they still make heat)", ["light bulbs", "LED bulbs", "heat sink"]),
              ("What a GFCI outlet does (and why it has two buttons)", ["electrical safety", "outlet", "GFCI"])],
    "water": [("Why water heaters have an anode rod", ["water heater", "anode rod", "plumbing"])],
}
PLAN = {  # 30-day plan titles, no tags
    "How a thermostat knows the temperature": "heat-air",
    "What sediment does inside a water heater": "water",
    "Why the dryer lint filter matters": "inside-box",
    "How an induction hob heats the pan": "inside-box",
    "How a sump pump knows when to start": "water",
    "How an inverter turns solar DC into AC": "power",
    "Myth: do ceiling fans cool the air?": "heat-air",
    "How a P-trap blocks sewer smell": "water",
    "Why metal sparks in a microwave": "inside-box",
}


class Defs(unittest.TestCase):
    def test_four_valid_playlists(self):
        self.assertEqual(set(DEFS), {"heat-air", "inside-box", "power", "water"})
        for d in DEFS.values():
            self.assertLessEqual(len(d["title"]), 150)
            self.assertIn("licensed professional", d["description"])


class Classify(unittest.TestCase):
    def test_launch_videos(self):
        for key, vids in LAUNCH.items():
            for title, tags in vids:
                self.assertEqual(playlists.classify(title, tags, DEFS), key, title)

    def test_plan_titles(self):
        for title, key in PLAN.items():
            self.assertEqual(playlists.classify(title, [], DEFS), key, title)

    def test_no_match_and_whole_words(self):
        self.assertIsNone(playlists.classify("How a doorbell camera sees at night", [], DEFS))
        self.assertIsNone(playlists.classify("Sledding basics", ["sled"], DEFS))   # 'led' is not in 'sled'

    def test_script_field_wins(self):
        self.assertEqual(playlists.choose("water", "Heat pump basics", ["heat pump"], DEFS), ("water", "script"))
        self.assertEqual(playlists.choose("nope", "Heat pump basics", [], DEFS)[0], "heat-air")


class Req:
    def __init__(self, v):
        self.v = v

    def execute(self):
        return self.v


class FakeYT(playlists.YouTube):
    def __init__(self, have, items, vids):
        self.have, self.items, self.vids, self.added, self.created = dict(have), items, vids, [], []

    def my_playlists(self):
        return dict(self.have)

    def video_ids_in(self, pid):
        return set(self.items.get(pid, ()))

    def videos(self, ids):
        return {i: self.vids[i] for i in ids if i in self.vids}

    def create(self, d):
        self.created.append(d["title"])
        return "new"

    def add(self, pid, vid):
        self.added.append((pid, vid))


def row(item, vid, slot="2026-12-17T12:00:00-05:00", **kw):
    return dict(id=item, yt_post_id=vid, slot=slot, **kw)


def pub(title, tags=(), privacy="public"):
    return {"privacy": privacy, "title": title, "tags": list(tags)}


class Sync(unittest.TestCase):
    def setUp(self):
        self.have = {d["title"]: "PL_" + k for k, d in DEFS.items()}

    def test_adds_public_missing_only(self):
        yt = FakeYT(self.have, {"PL_power": {"v3"}}, {
            "v1": pub("How a heat pump works", ["heat pump"]),
            "v2": pub("Why water heaters have an anode rod", privacy="private"),   # scheduled, not yet public
            "v3": pub("Breaker vs fuse"),                                          # already in a playlist
            "v4": pub("How a doorbell camera sees at night"),                      # nothing fits
        })
        rows = [row("RM-S001", "v1"), row("RM-S007", "v2"), row("RM-S003", "v3"), row("RM-S009", "v4"),
                row("RM-S010", "v5", slot="2026-12-30T12:00:00-05:00"),   # slot not reached
                row("TEST-SHORT-001", "v6"), row("RM-S011", "")]
        added, failed = playlists.sync(yt, DEFS, rows, NOW, dry=False)
        self.assertEqual((added, failed), (1, 0))
        self.assertEqual(yt.added, [("PL_heat-air", "v1")])

    def test_dry_run_changes_nothing(self):
        yt = FakeYT(self.have, {}, {"v1": pub("How a heat pump works")})
        playlists.sync(yt, DEFS, [row("RM-S001", "v1")], NOW, dry=True)
        self.assertEqual(yt.added, [])

    def test_script_field_from_metadata(self):
        yt = FakeYT(self.have, {}, {"v1": pub("How a heat pump works")})
        playlists.sync(yt, DEFS, [row("RM-S001", "v1")], NOW, dry=False, metadata_key=lambda r: "water")
        self.assertEqual(yt.added, [("PL_water", "v1")])

    def test_nothing_before_playlists_exist(self):
        yt = FakeYT({}, {}, {"v1": pub("How a heat pump works")})
        self.assertEqual(playlists.sync(yt, DEFS, [row("RM-S001", "v1")], NOW, dry=False), (0, 0))
        self.assertEqual(yt.added, [])

    def test_cap_per_run(self):
        vids = {f"v{i}": pub("How a heat pump works") for i in range(5)}
        yt = FakeYT(self.have, {}, vids)
        rows = [row(f"RM-S00{i}", f"v{i}") for i in range(5)]
        self.assertEqual(playlists.sync(yt, DEFS, rows, NOW, dry=False, max_adds=2)[0], 2)


class Create(unittest.TestCase):
    def test_creates_only_missing(self):
        first = next(iter(DEFS.values()))["title"]
        yt = FakeYT({first: "PL_x"}, {}, {})
        pids = playlists.create_missing(yt, DEFS, dry=False)
        self.assertEqual(len(yt.created), 3)
        self.assertNotIn(first, yt.created)
        self.assertEqual(len(pids), 4)

    def test_dry_run(self):
        yt = FakeYT({}, {}, {})
        self.assertEqual(playlists.create_missing(yt, DEFS, dry=True), {})
        self.assertEqual(yt.created, [])


if __name__ == "__main__":
    unittest.main()
