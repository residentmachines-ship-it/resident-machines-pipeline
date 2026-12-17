"""Offline tests for the owner's-voice narration (no network, no secrets, no Whisper download).

The recogniser is replaced by known word timings, so the alignment, cuts, scene split and the files the
later steps read are all checked. Audio tests use ffmpeg's flite voice, one word at a time.
"""
import datetime as dt
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("WORK_DIR", tempfile.mkdtemp())
import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from pipeline import autopilot, captions, mark_failed, narration, owner_voice as ov  # noqa: E402
from pipeline.common import WORK, load_script, read_json, timeline  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
UTC = dt.timezone.utc
HAS_FLITE = shutil.which("ffmpeg") and "flite" in subprocess.run(
    ["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout


def toks(s):
    return s.split()


def script(*narrations, fmt="long_video", sid="TEST-LONG-VOICE"):
    return {"id": sid, "format": fmt, "title": "t", "description": "d", "sources": ["x"],
            "scenes": [{"narration": n, "visual": {"type": "card", "title": "c"}} for n in narrations]}


def read_out(words, t0=0.5, rate=0.32, gap=0.08, pauses=None):
    """Heard words with even timings: [(text, start, end)]. pauses: {index: extra seconds before it}."""
    out, t = [], t0
    for k, w in enumerate(words):
        t += (pauses or {}).get(k, 0.0)
        out.append((w, round(t, 3), round(t + rate, 3)))
        t += rate + gap
    return out


class AlignTests(unittest.TestCase):
    def test_exact(self):
        ops = ov.align(toks("a b c"), toks("a b c"))
        self.assertEqual([o[0] for o in ops], ["match"] * 3)

    def test_restart_uses_the_last_take(self):
        want = toks("the pump pushes water up the pipe")
        got = toks("the pump pushes the pump pushes water up the pipe")
        ops = ov.align(want, got)
        matched = [j for op, i, j in ops if op == "match"]
        self.assertEqual(matched, list(range(3, 10)))          # the second take is the one paired
        cut, kept, restarts, fillers = ov.classify_insertions(ops, want, got)
        self.assertEqual(cut, {0, 1, 2})
        self.assertEqual((kept, restarts), ([], 1))

    def test_stutter_and_filler_are_cut(self):
        want = toks("the valve closes slowly")
        got = toks("the the valve um closes slowly")
        ops = ov.align(want, got)
        cut, kept, restarts, fillers = ov.classify_insertions(ops, want, got)
        self.assertEqual(cut, {0, 3})
        self.assertEqual((kept, restarts, fillers), ([], 1, 1))

    def test_unscripted_words_are_kept_and_counted(self):
        want = toks("heat moves from warm to cold")
        got = toks("heat always moves from warm places to cold")
        ops = ov.align(want, got)
        cut, kept, _, _ = ov.classify_insertions(ops, want, got)
        self.assertEqual(cut, set())
        self.assertEqual(len(kept), 2)

    def test_misheard_word_is_a_substitution(self):
        ops = ov.align(toks("the thermostat clicks"), toks("the thermostats clicks"))
        self.assertEqual([o[0] for o in ops], ["match", "sub", "match"])

    def test_pieces_split_hyphens_and_numbers(self):
        self.assertEqual(ov.subtokens("two-door"), ["two", "door"])
        self.assertEqual(ov.subtokens("8,000"), ["8000"])
        self.assertEqual(ov.subtokens("doesn't."), ["doesnt"])
        self.assertEqual(ov.subtokens("—"), [])


class PlanTests(unittest.TestCase):
    def test_scenes_regions_and_words(self):
        s = script("one two three four", "five six seven eight")
        heard = read_out(toks("one two three four five six seven eight"), pauses={4: 0.6})
        p = ov.plan(s, heard, 6.0)
        self.assertEqual(set(p["scenes"]), {1, 2})
        a1, b1 = p["scenes"][1]["region"]
        a2, b2 = p["scenes"][2]["region"]
        self.assertLessEqual(b1, a2)                      # regions never overlap
        self.assertAlmostEqual(a1, 0.5 - ov.SCENE_LEAD, places=3)
        self.assertEqual([w[0] for w in p["scenes"][2]["words"]], toks("five six seven eight"))
        self.assertEqual(p["stats"]["found_share"], 1.0)
        self.assertEqual(p["remove"], [])

    def test_long_pause_is_shortened(self):
        s = script("one two three four five six")
        heard = read_out(toks("one two three four five six"), pauses={3: 2.5})
        p = ov.plan(s, heard, 8.0)
        self.assertEqual(p["stats"]["pauses_shortened"], 1)
        (a, b), = p["remove"]
        w2_end, w3_start = heard[2][2], heard[3][1]
        self.assertAlmostEqual(a - w2_end + (w3_start - b), ov.KEEP_PAUSE, places=3)

    def test_restart_audio_is_removed(self):
        s = script("the pump pushes water up the pipe")
        heard = read_out(toks("the pump pushes the pump pushes water up the pipe"), pauses={3: 0.5})
        p = ov.plan(s, heard, 6.0)
        self.assertEqual(p["stats"]["restarts_cut"], 1)
        (a, b), = p["remove"]
        self.assertLessEqual(a, heard[0][1])
        self.assertGreaterEqual(b, heard[2][2])
        self.assertLess(b, heard[3][1])
        first = p["scenes"][1]["words"][0]
        self.assertEqual(first[1], heard[3][1])            # "the" is timed from the second take

    def test_missing_scene_fails_the_check(self):
        s = script("one two three four five six", "seven eight nine ten eleven twelve")
        heard = read_out(toks("one two three four five six"))
        st = ov.plan(s, heard, 6.0)["stats"]
        why = ov.check(st)
        self.assertTrue(any("2" in w and "missing" in w for w in why))
        self.assertTrue(any("50%" in w for w in why))

    def test_unscripted_speech_fails_the_check(self):
        base = " ".join(f"w{k}" for k in range(200))
        s = script(base)
        extra = " ".join(f"x{k}" for k in range(30))
        heard = read_out(toks(base[:400] + " " + extra + " " + base[400:]))
        st = ov.plan(s, heard, 200.0)["stats"]
        self.assertGreater(st["unscripted_words"], 20)
        self.assertTrue(any("not in the script" in w for w in ov.check(st)))

    def test_interpolates_unheard_words(self):
        out = ov._interpolate([(0, 1), None, None, (4, 5)], 10)
        self.assertEqual(out[1], (1.0, 2.5))
        self.assertEqual(out[2], (2.5, 4.0))


class LevelTests(unittest.TestCase):
    def test_silent_and_clipped(self):
        sr = ov.SR
        self.assertTrue(any("silent" in w for w in ov.level_problems(np.zeros(sr * 400, np.float32))))
        loud = np.ones(sr * 400, np.float32)
        self.assertTrue(any("distorted" in w for w in ov.level_problems(loud)))
        ok = (0.3 * np.sin(np.arange(sr * 400) / 20)).astype(np.float32)
        self.assertEqual(ov.level_problems(ok), [])
        self.assertTrue(any("minutes long" in w for w in ov.level_problems(ok[: sr * 60])))
        self.assertEqual(ov.level_problems(ok[: sr * 60], test=True), [])


@unittest.skipUnless(HAS_FLITE, "needs ffmpeg with flite")
class AudioBuildTests(unittest.TestCase):
    """Whole step on a real recording made word by word, with a restart and a long pause in it."""

    @classmethod
    def setUpClass(cls):
        cls.item = "TEST-LONG-001"
        d = WORK / cls.item
        d.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / "examples" / f"{cls.item}.md", d / "script.md")
        cls.script = load_script(d / "script.md")
        sr, parts, heard, t = ov.SR, [], [], 0.0
        tmp = Path(tempfile.mkdtemp())

        def word(w):
            txt, wav = tmp / "w.txt", tmp / "w.wav"
            txt.write_text(w)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"flite=textfile={txt}:voice=slt",
                            "-ar", str(sr), "-ac", "1", str(wav)], check=True)
            a, _ = sf.read(wav, dtype="float32")
            return a * 0.5

        def add(a, text=None):
            nonlocal t
            parts.append(a)
            if text:
                heard.append((text, round(t + 0.03, 3), round(t + len(a) / sr - 0.03, 3)))
            t += len(a) / sr

        def sil(s):
            add(np.zeros(int(s * sr), np.float32))

        sil(0.8)
        for i, sc in enumerate(cls.script["scenes"], start=1):
            ws = sc["narration"].split()
            if i == 2:                       # a restart: first four words, a breath, then the whole scene
                for w in ws[:4]:
                    add(word(w), w)
                    sil(0.05)
                sil(0.7)
            for k, w in enumerate(ws):
                if i == 3 and k == len(ws) // 2:
                    sil(2.5)                 # a long pause in the middle of scene 3
                add(word(w), w)
                sil(0.06)
            sil(1.0)
        cls.rec = tmp / "recording.wav"
        sf.write(cls.rec, np.concatenate(parts), sr, subtype="PCM_16")
        cls.heard = heard
        cls.report = ov.build(cls.item, cls.script, [cls.rec], recogniser=lambda y16: list(cls.heard))
        cls.d = d

    def test_files_have_the_tts_shape(self):
        tts = read_json(self.d / "tts.json")
        self.assertEqual(tts["engine"], "owner")
        self.assertEqual(tts["sample_rate"], ov.SR)
        self.assertEqual(len(tts["scenes"]), len(self.script["scenes"]))
        for sc, rec in zip(self.script["scenes"], tts["scenes"]):
            self.assertTrue((self.d / rec["wav"]).exists())
            a, r = sf.read(self.d / rec["wav"], dtype="float32")
            self.assertEqual(r, ov.SR)
            self.assertAlmostEqual(len(a) / r, rec["duration"], places=2)
            self.assertEqual([w["text"] for w in rec["words"]], sc["narration"].split())
            starts = [w["start"] for w in rec["words"]]
            self.assertEqual(starts, sorted(starts))
            self.assertLessEqual(rec["words"][-1]["end"], rec["duration"] + 1e-3)
            self.assertLess(rec["words"][0]["start"], 0.3)      # leading silence trimmed

    def test_cuts_and_report(self):
        r = self.report
        self.assertEqual(r["restarts_cut"], 1)
        self.assertEqual(r["pauses_shortened"], 1)
        self.assertEqual(r["found_share"], 1.0)
        self.assertEqual(r["unscripted_words"], 0)
        self.assertTrue((self.d / "voice_report.json").exists())
        self.assertFalse((self.d / "voice_clean.wav").exists())
        tts = read_json(self.d / "tts.json")
        s2 = tts["scenes"][1]
        n2 = len(self.script["scenes"][1]["narration"].split())
        self.assertLess(s2["duration"], n2 * 0.9 + 1.0)       # the restart is gone from scene 2
        s3 = tts["scenes"][2]
        gaps = [b["start"] - a["end"] for a, b in zip(s3["words"], s3["words"][1:])]
        self.assertLess(max(gaps), ov.KEEP_PAUSE + 0.15)       # the 2.5 s pause is shortened

    def test_later_steps_read_it(self):
        tts = read_json(self.d / "tts.json")
        segs, total = timeline(self.script, tts)
        self.assertGreater(total, 10)
        ass, srt, n = captions.build(self.script, tts)
        self.assertGreater(n, 5)
        self.assertIn("Dialogue:", ass)

    def test_clean_brings_loudness_near_target(self):
        out = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(self.d / "tts" / "scene_02.wav"),
                              "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
        import re
        i = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", out)[-1])
        self.assertGreater(i, ov.TARGET_LUFS - 4)
        self.assertLess(i, ov.TARGET_LUFS + 3)


class NarrationChoiceTests(unittest.TestCase):
    def test_choice(self):
        self.assertEqual(narration.choose({"voice": "owner", "voice_file_id": "a, b"}),
                         ("owner", ["--drive-ids", "a,b"]))
        self.assertEqual(narration.choose({"voice": "owner", "voice_file_id": ""}), ("owner", []))
        self.assertEqual(narration.choose({"voice": "ai"})[0], "ai")
        self.assertEqual(narration.choose({})[0], "ai")                 # launch rows have no voice column
        self.assertEqual(narration.choose(None, "selftest"), ("owner", ["--selftest"]))

    def test_no_recording_stops_without_ai_voice(self):
        item = "TEST-LONG-NOREC"
        d = WORK / item
        d.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / "examples" / "TEST-LONG-001.md", d / "script.md")
        with mock.patch("sys.argv", ["owner_voice", item]), self.assertRaises(SystemExit) as e:
            ov.main()
        self.assertEqual(e.exception.code, ov.EXIT_OWNER)
        self.assertIn("no recording", (d / ".voice_problem").read_text())


class MarkFailedVoiceTests(unittest.TestCase):
    def test_voice_problem_goes_back_to_waiting(self):
        item = "RM-L901"
        d = WORK / item
        d.mkdir(parents=True, exist_ok=True)
        (d / ".voice_problem").write_text("only 60% of the script's words were found")
        cal = mock.MagicMock()
        cal.get.return_value = {"id": item, "status": "COMPLIANCE_PASS"}
        with mock.patch.object(mark_failed, "Calendar", return_value=cal), \
                mock.patch("sys.argv", ["mark_failed", "render", item]):
            mark_failed.main()
        vals = cal.update.call_args[0][1]
        self.assertEqual(vals["status"], "WAITING_VOICE")
        self.assertTrue(vals["fail_reason"].startswith("voice: only 60%"))


class AutopilotVoiceTests(unittest.TestCase):
    NOW = dt.datetime(2026, 12, 22, 6, 0, tzinfo=UTC)

    def test_mode(self):
        self.assertEqual(autopilot.long_voice_mode({}), "AI")
        self.assertEqual(autopilot.long_voice_mode({"autopilot": {"long_voice": "ai"}}), "AI")
        self.assertEqual(autopilot.long_voice_mode({"autopilot": {"long_voice": "OWNER"}}), "OWNER")
        self.assertEqual(autopilot.long_voice_mode({"autopilot": {"long_voice": "me"}}), "OWNER")
        cfg = {"autopilot": {"long_voice": "OWNER"}}
        self.assertEqual(autopilot.voice_for("long_video", cfg), "owner")
        self.assertEqual(autopilot.voice_for("short", cfg), "ai")

    def test_read_aloud(self):
        s = script("First part here.", "", "Second  part\nhere.", sid="RM-L004")
        s["scenes"][1]["hold"] = 3
        txt = autopilot.read_aloud_text(s)
        self.assertIn("[1]\nFirst part here.", txt)
        self.assertIn("[3]\nSecond part here.", txt)
        self.assertNotIn("[2]", txt)
        self.assertIn("6 words", txt)

    def test_recording_parts(self):
        folder = [{"id": "1", "name": "part 10.m4a", "mimeType": "audio/mp4"},
                  {"id": "2", "name": "part 2.m4a", "mimeType": "audio/mp4"},
                  {"id": "3", "name": "RM-L004 read aloud", "mimeType": "application/vnd.google-apps.document"},
                  {"id": "4", "name": "notes.txt", "mimeType": "text/plain"}]
        root = [{"id": "5", "name": "RM-L004 extra.mp3", "mimeType": "audio/mpeg"},
                {"id": "6", "name": "RM-L0041.mp3", "mimeType": "audio/mpeg"},
                {"id": "7", "name": "RM-L005.m4a", "mimeType": "audio/mp4"}]
        parts = autopilot.recording_parts(folder, root, "RM-L004")
        self.assertEqual([f["id"] for f in parts], ["2", "1", "5"])

    def test_voice_ready(self):
        old = (self.NOW - dt.timedelta(minutes=30)).isoformat()
        new = (self.NOW - dt.timedelta(minutes=5)).isoformat()
        parts = [{"id": "a", "name": "x.m4a", "modifiedTime": old, "md5Checksum": "m", "size": "1000"}]
        self.assertEqual(autopilot.voice_ready([], {}, self.NOW), (False, ""))
        self.assertEqual(autopilot.voice_ready(parts, {}, self.NOW), (True, ""))
        self.assertEqual(autopilot.voice_ready(parts, {"voice_file_rev": "a:m"}, self.NOW), (False, ""))
        settling = parts + [{"id": "b", "name": "y.m4a", "modifiedTime": new, "size": "10"}]
        self.assertEqual(autopilot.voice_ready(settling, {}, self.NOW), (False, ""))
        big = [dict(parts[0], size=str(600 * 1024 * 1024))]
        self.assertIn("500 MB", autopilot.voice_ready(big, {}, self.NOW)[1])

    def test_ai_voice_release(self):
        ok = {"id": "RM-L004", "approved_by": "owner", "owner_message_id": "cmsg_1", "owner_words": "use AI voice",
              "approved_at": (self.NOW - dt.timedelta(hours=1)).isoformat()}
        row = {"id": "RM-L004", "voice": "owner", "status": "WAITING_VOICE"}
        self.assertEqual(autopilot.ai_voice_problems(ok, "RM-L004", row, self.NOW), [])
        self.assertTrue(autopilot.ai_voice_problems(dict(ok, owner_words=""), "RM-L004", row, self.NOW))
        stale = dict(ok, approved_at=(self.NOW - dt.timedelta(hours=80)).isoformat())
        self.assertTrue(autopilot.ai_voice_problems(stale, "RM-L004", row, self.NOW))
        self.assertTrue(autopilot.ai_voice_problems(ok, "RM-L004", dict(row, status="RENDERED"), self.NOW))
        self.assertTrue(autopilot.ai_voice_problems(dict(ok, id="RM-L005"), "RM-L004", row, self.NOW))

    def test_approval_file_names(self):
        m = autopilot.APPROVAL_RE.match
        self.assertEqual(m("B2026-12-21__approval.json").group(1), "B2026-12-21")
        self.assertTrue(m("B2026-12-21__approval-2.json"))
        self.assertIsNone(m("B2026-12-21__approval_result.json"))
        self.assertIsNone(m("RM-L004__ai_voice.json"))
        self.assertTrue(autopilot.AI_VOICE_RE.match("RM-L004__ai_voice.json"))

    def test_waiting_voice_is_never_rendered(self):
        rows = [{"id": "RM-L004", "format": "long_video", "status": "WAITING_VOICE", "batch_id": "B2026-12-21"},
                {"id": "RM-S020", "format": "short", "status": "COMPLIANCE_PASS", "batch_id": "B2026-12-21"}]
        self.assertEqual(autopilot.render_candidates(rows, 9), (["RM-S020"], []))

    def test_owner_voice_never_auto_approved(self):
        row = {"id": "RM-L004", "format": "long_video", "status": "RENDERED", "voice": "owner",
               "metadata_file_id": "m", "rendered_at": "t"}
        entry = {"metadata_file_id": "m", "rendered_at": "t"}
        cfg = {"autopilot": {"auto_formats": ["short", "long_video"]}}
        self.assertIn("owner", autopilot.item_approval_problem(entry, row, cfg, "auto"))
        self.assertEqual(autopilot.item_approval_problem(entry, row, cfg, "owner"), "")


if __name__ == "__main__":
    unittest.main()
