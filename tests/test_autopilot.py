"""Offline tests for the autopilot hard gates, approvals and scheduling (no network, no secrets)."""
import datetime as dt
import glob
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("WORK_DIR", tempfile.mkdtemp())
from pipeline import autopilot, originality, scheduler  # noqa: E402
from pipeline.common import parse_time  # noqa: E402

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 28, 6, 0, tzinfo=UTC)
CFG = {"phase": "PHASE1_OPERATIONS",
       "cadence": [{"format": "short", "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "slots": ["12:00"],
                    "timezone": "America/New_York"},
                   {"format": "long_video", "days": ["Wed", "Sat"], "slots": ["15:00"], "timezone": "America/New_York"}],
       "autopilot": {"enabled": True, "gate3_mode": "OWNER", "auto_formats": ["short"]}}

BODY = "| Claim | Source |\n|---|---|\n| one | energy.gov |\n| two | maker manual |\n"
SRC = ["US DOE, Heat pumps - https://www.energy.gov/a", "NIST - https://webbook.nist.gov/b",
       "This Old House - https://www.thisoldhouse.com/c"]


TOPICS = ["dishwasher spray arms", "heat pump defrost", "water heater anode", "solar inverter clipping",
          "dryer lint sensor", "sump pump float", "gas furnace flame sensor", "fridge door gasket"]


def script(i, fmt="short", **kw):
    n = int(i[-2:])
    kinds = [["flux", "card"], ["flux", "card", "flux"], ["flux", "flux", "card", "card"]][n % 3]  # Shorts open on a picture
    s = {"id": i, "format": fmt, "title": f"Why the {TOPICS[n % 8]} matters", "description": "d",
         "pillar": "Inside the Box", "hook_type": "question", "ai_disclosure": True, "sources": list(SRC),
         "angle": "Shows the actual measured numbers instead of the usual hand-waving explanation.",
         "scenes": [{"narration": " ".join(f"w{i}{m}{k}" for k in range(11 if fmt == "short" else 14)),
                     "visual": {"type": "flux", "prompt": "machine"} if kinds[m % len(kinds)] == "flux"
                     else {"type": "card", "title": "Card"}} for m in range(6 + n % 4)]}
    s.update(kw)
    return s


def row(i, **kw):
    r = {"id": i, "format": "short", "status": "RENDERED", "metadata_file_id": "m" + i,
         "rendered_at": "2026-12-27T10:00:00Z", "batch_id": "B2026-12-21", "slot": "", "_row": 2}
    r.update(kw)
    return r


class Intake(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(autopilot.intake_checks(script("RM-S011"), BODY, "RM-S011", set(),
                                                 {"RM-S011": {"result": "PASS"}}), [])

    def test_compliance_fail_cannot_pass(self):
        why = autopilot.intake_checks(script("RM-S011"), BODY, "RM-S011", set(), {"RM-S011": {"result": "FAIL", "reasons": "x"}})
        self.assertTrue(any("FAIL" in w for w in why))
        why = autopilot.intake_checks(script("RM-S011"), BODY, "RM-S011", set(), {})
        self.assertTrue(any("no PASS" in w for w in why))

    def test_reused_id_and_wrong_letter(self):
        why = autopilot.intake_checks(script("RM-S011", fmt="long_video"), BODY, "RM-S011", {"RM-S011"},
                                      {"RM-S011": {"result": "PASS"}})
        self.assertTrue(any("already in the calendar" in w for w in why))
        self.assertTrue(any("letter" in w for w in why))

    def test_long_under_8_minutes(self):
        s = script("RM-L004", fmt="long_video")
        why = autopilot.intake_checks(s, BODY, "RM-L004", set(), {"RM-L004": {"result": "PASS"}})
        self.assertTrue(any("8 min rule" in w for w in why))


class Originality(unittest.TestCase):
    def test_copy_is_blocked(self):
        old = script("RM-S001")
        new = script("RM-S012", scenes=old["scenes"], title=old["title"])
        per, _ = originality.check_batch([(new, BODY)], [old])
        self.assertTrue(per["RM-S012"])

    def test_replaces_skips_held_video(self):
        old = script("RM-S009")
        new = script("RM-S012", scenes=old["scenes"], replaces="RM-S009")
        per, _ = originality.check_batch([(new, BODY)], [old])
        self.assertEqual(per["RM-S012"], [])

    def test_research_required(self):
        s = script("RM-S012", sources=SRC[:1], angle="", ai_disclosure=False)
        self.assertGreaterEqual(len(originality.research(s, "")), 4)

    def test_same_hook_type_batch_blocked(self):
        items = [script(f"RM-S0{20 + n}", pillar=["Inside the Box", "Heat & Air", "Water Works"][n % 3]) for n in range(5)]
        self.assertTrue(any("hook_type" in w for w in originality.batch_variety(items)))

    def test_launch_scripts_do_not_flag_each_other(self):
        files = sorted(glob.glob("/mnt/project-files/media-ceo/launch-videos/scripts/*.md"))
        if not files:
            self.skipTest("launch scripts not here")
        hist = [autopilot.parse_md(Path(f).read_text())[0] for f in files]
        for i, s in enumerate(hist):
            for o in hist[:i]:
                self.assertEqual(originality.compare(s, o), [], (s["id"], o["id"]))


class Approvals(unittest.TestCase):
    def appr(self, **kw):
        a = {"batch_id": "B2026-12-21", "approved_by": "owner", "owner_message_id": "cmsg_x", "owner_words": "yes",
             "approved_at": "2026-12-28T05:00:00Z", "items": []}
        a.update(kw)
        return a

    def test_owner_ok(self):
        self.assertEqual(autopilot.approval_problems(self.appr(), CFG, NOW, "B2026-12-21"), [])

    def test_auto_refused_unless_owner_turned_it_on(self):
        self.assertTrue(autopilot.approval_problems(self.appr(approved_by="auto"), CFG, NOW, "B2026-12-21"))
        cfg = dict(CFG, autopilot={"gate3_mode": "AUTO"})
        self.assertEqual(autopilot.approval_problems(self.appr(approved_by="auto"), cfg, NOW, "B2026-12-21"), [])

    def test_stale_or_no_words(self):
        self.assertTrue(autopilot.approval_problems(self.appr(approved_at="2026-12-20T00:00:00Z"), CFG, NOW, "B2026-12-21"))
        self.assertTrue(autopilot.approval_problems(self.appr(owner_words=""), CFG, NOW, "B2026-12-21"))

    def test_item_changed_after_preview(self):
        e = {"id": "RM-S011", "metadata_file_id": "mRM-S011", "rendered_at": "2026-12-27T10:00:00Z"}
        self.assertEqual(autopilot.item_approval_problem(e, row("RM-S011"), CFG, "owner"), "")
        self.assertIn("changed", autopilot.item_approval_problem(e, row("RM-S011", metadata_file_id="new"), CFG, "owner"))
        self.assertIn("status", autopilot.item_approval_problem(e, row("RM-S011", status="COMPLIANCE_PASS"), CFG, "owner"))
        self.assertIn("long_video", autopilot.item_approval_problem(e, row("RM-S011", format="long_video"), CFG, "auto"))


class RenderAndSlots(unittest.TestCase):
    def test_candidates(self):
        rows = [row("RM-L004", format="long_video", status="COMPLIANCE_PASS"), row("RM-S011", status="COMPLIANCE_PASS"),
                row("RM-S012", status="FAILED", fail_reason="render failed at images (run 1)", render_attempts="0"),
                row("RM-S013", status="FAILED", fail_reason="render failed at qc (run 1)"),
                row("RM-S014", status="FAILED", fail_reason="render failed at tts (run 1)", render_attempts="2"),
                row("RM-S001", status="COMPLIANCE_PASS", batch_id="")]
        pick, retry = autopilot.render_candidates(rows, 9)
        self.assertEqual(pick, ["RM-S011", "RM-S012", "RM-L004"])
        self.assertEqual(retry, ["RM-S012"])

    def test_slots_skip_taken(self):
        rows = [{"id": "A", "format": "short", "status": "APPROVED", "slot": "2026-12-29T12:00:00-05:00"}]
        got = scheduler.assign(CFG, rows, [("B", "short"), ("C", "long_video")], NOW, parse_time)
        self.assertEqual(got["B"], "2026-12-28T12:00:00-05:00")
        self.assertEqual(got["C"], "2026-12-30T15:00:00-05:00")
        got = scheduler.assign(CFG, rows, [("B", "short"), ("D", "short")], NOW, parse_time)
        self.assertEqual(got["D"], "2026-12-30T12:00:00-05:00")

    def test_hole_fill_and_cleanup(self):
        rows = [row("RM-S020", status="APPROVED")]
        self.assertEqual(autopilot.hole_fill(CFG, rows, NOW), {"RM-S020": "2026-12-28T12:00:00-05:00"})
        pub = row("RM-S001", status="PUBLISHED", preview_folder_id="f", published_at="2026-11-20T17:00:00Z")
        self.assertTrue(autopilot.due_for_cleanup(pub, NOW))
        self.assertFalse(autopilot.due_for_cleanup(dict(pub, cleaned_at="x"), NOW))


if __name__ == "__main__":
    unittest.main()


class FakeDrive:
    def __init__(self, files):
        self.files = files            # name -> text, all in one flat store
        self.uploaded = []

    def child(self, parent, name, folders_only=False):
        if folders_only:
            return {"id": name}
        return {"id": name} if (parent, name) in self.uploaded else None

    def children(self, parent):
        return []

    def channel_folder(self, cfg):
        return "chan"

    def upload(self, p, parent, name=None, mime=None):
        self.uploaded.append((parent, Path(p).name))
        return "id"


class FakeInbox:
    def __init__(self, files):
        self.f = files
        self.results = {}

    def files(self, folder):
        return {n: {"id": n, "name": n} for n in (self.f if folder == "batches" else self.results)}

    def text(self, f):
        return self.f[f["id"]]

    def write_result(self, name, data):
        self.results[name] = data


class FakeCal:
    def __init__(self):
        self.rows, self.logged = [], []

    def append_rows(self, rows):
        self.rows += rows

    def log(self, *a):
        self.logged.append(a)


def md(s, body=BODY):
    import yaml
    return "---\n" + yaml.safe_dump(s, sort_keys=False) + "---\n" + body


class IntakeFlow(unittest.TestCase):
    def test_batch(self):
        import json
        pillars = ["Inside the Box", "Heat & Air", "Water Works"]
        good = [script(f"RM-S0{30 + n}", pillar=pillars[n % 3], hook_type=["question", "story", "myth"][n % 3])
                for n in range(3)]
        copy = script("RM-S040", scenes=good[0]["scenes"], pillar="Heat & Air", hook_type="number")
        files = {f"B2026-12-21__{s['id']}.md": md(s) for s in good + [copy]}
        files["B2026-12-21__manifest.json"] = json.dumps({"items": [s["id"] for s in good + [copy]]})
        files["B2026-12-21__compliance.json"] = json.dumps(
            {"items": {s["id"]: {"result": "PASS"} for s in good + [copy]}})
        inbox, cal, drive = FakeInbox(files), FakeCal(), FakeDrive(files)
        autopilot.step_intake(cal, drive, inbox, CFG, dry=False)
        res = inbox.results["B2026-12-21__intake.json"]
        self.assertEqual(res["accepted"], ["RM-S030", "RM-S031", "RM-S032"])
        self.assertIn("RM-S040", res["rejected"])
        self.assertEqual([r["status"] for r in cal.rows], ["COMPLIANCE_PASS"] * 3)
        self.assertEqual(len(drive.uploaded), 3)
        autopilot.step_intake(cal, drive, inbox, CFG, dry=False)   # second run does nothing new
        self.assertEqual(len(cal.rows), 3)


class HeartbeatTest(unittest.TestCase):
    """The heartbeat must not depend on a run landing in one exact UTC hour."""

    def test_due_without_any_heartbeat(self):
        self.assertTrue(autopilot.heartbeat_due(None, NOW))

    def test_not_due_soon_after_one(self):
        self.assertFalse(autopilot.heartbeat_due(NOW - dt.timedelta(hours=3), NOW))

    def test_due_after_20_hours_at_any_hour(self):
        late = dt.datetime(2026, 12, 28, 1, 25, tzinfo=UTC)   # the 00:20 run started late, as GitHub does
        self.assertTrue(autopilot.heartbeat_due(late - dt.timedelta(hours=21), late))

    def test_writes_once_when_due(self):
        class Cal:
            def __init__(self, last):
                self.last, self.lines = last, []

            def last_log_time(self, wf, result):
                return self.last

            def log(self, *a):
                self.lines.append(a)

        c = Cal(None)
        autopilot.heartbeat(c)
        self.assertEqual(c.lines, [("autopilot", "-", "HEARTBEAT", "daily")])
        c = Cal(autopilot.now_utc() - dt.timedelta(hours=1))
        autopilot.heartbeat(c)
        self.assertEqual(c.lines, [])
