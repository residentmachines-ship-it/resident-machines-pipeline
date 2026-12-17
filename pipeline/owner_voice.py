"""owner_voice.py ITEM [--files PATH[,PATH]] [--selftest] - the owner's own recording as the narration.

Used for long videos whose calendar row has voice=owner (config.yaml autopilot.long_voice: OWNER).
The recording is one or more audio files the owner put in Drive
MediaCEO/<channel>/autopilot/voice/<ITEM>/ ; autopilot.py writes their Drive ids, in name order, to the
row's voice_file_id when they are ready. Test items (TEST-*) take local files with --files, or --selftest
makes a stand-in recording with ffmpeg's flite voice (with a restart and a long pause in it).

Writes the same files tts.py writes, so captions, labels, pictures and assembly work unchanged:
  work/ITEM/tts/scene_NN.wav   48 kHz mono, one per narrated scene
  work/ITEM/tts.json           engine "owner"; the words are the SCRIPT's words with the recording's timings
  work/ITEM/voice_report.json  numbers for Gate 3 (length, script found, cuts); uploaded with the preview

Steps:
  1 decode and join the parts, check level and length
  2 clean: high-pass 70 Hz, light noise reduction, gentle compression, two-pass loudness to -18 LUFS
    (assemble.py brings the finished mix to -14 LUFS like every other video)
  3 word timings with faster-whisper small.en (MIT, CPU)
  4 line the script's words up with the heard words; where a phrase was said twice, the last take wins
  5 cut restarts, stutters and filler sounds, and shorten pauses over 1.0 s to 0.6 s
  6 split at the silence between scenes

Problems only a new recording can fix end with exit code 4 (retry.sh does not retry them) and a short
reason in work/ITEM/.voice_problem; mark_failed.py then puts the row back to WAITING_VOICE so a new
upload is picked up. Reasons and logs never contain script text or what was heard.
"""
import argparse
import difflib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from pipeline.common import (PipelineError, is_test, item_dir, load_item_script, log, quiet_libraries,
                             timeline, write_json)

SR = 48000
ASR_SR = 16000
TARGET_LUFS = -18.0
MIN_INPUT_S = 6 * 60          # real items: anything shorter cannot make an 8-minute video
MAX_INPUT_S = 40 * 60
LONG_MIN_S = 480              # same rule as qc.py
MAX_PAUSE = 1.0               # pauses longer than this inside a scene ...
KEEP_PAUSE = 0.6              # ... are shortened to this
SCENE_LEAD = 0.15             # silence kept before a scene's first word
SCENE_TAIL = 0.30             # and after its last word
FADE = 0.012
MIN_FOUND = 0.85              # share of the script's words that must be heard
MIN_FOUND_SCENE = 0.60
MAX_UNSCRIPTED = 0.04         # heard words that are not in the script (and not a restart), share of the script
FILLERS = {"um", "uh", "er", "erm", "ah", "hmm", "mm", "uhm", "umm", "hm", "mhm"}
AUDIO_EXT = {".m4a", ".mp3", ".wav", ".aac", ".ogg", ".oga", ".opus", ".flac", ".webm", ".mp4", ".m4v",
             ".mov", ".3gp", ".amr", ".wma"}
EXIT_OWNER = 4


class VoiceProblem(PipelineError):
    """The recording itself needs the owner (record again or upload another file)."""


# ---------------------------------------------------------------- words

def norm(tok):
    return re.sub(r"[^a-z0-9]", "", str(tok).lower().replace("’", "'").replace("'", ""))


def subtokens(tok):
    """Matching pieces of one written word: 'two-door' -> ['two', 'door'], '8,000' -> ['8000']."""
    return [n for n in (norm(p) for p in re.split(r"[-–—/]+", str(tok))) if n]


def script_words(script):
    """[(scene index, display word)] for every narrated word, plus the matching pieces.

    Returns (words, pieces) where pieces is [(word position, piece)]."""
    words, pieces = [], []
    for i, sc in enumerate(script["scenes"], start=1):
        for w in (sc.get("narration") or "").split():
            words.append((i, w))
            for p in subtokens(w):
                pieces.append((len(words) - 1, p))
    return words, pieces


def heard_pieces(heard):
    """heard: [(text, start, end)] from the recogniser -> [(piece, start, end)], split like script words."""
    out = []
    for text, a, b in heard:
        ps = subtokens(text)
        if not ps:
            continue
        step = (b - a) / len(ps)
        for k, p in enumerate(ps):
            out.append((p, a + k * step, a + (k + 1) * step))
    return out


# ---------------------------------------------------------------- alignment

MATCH, NEAR, SUB, GAP = 2, 0, -1, -1


def _similar(a, b):
    return a == b or (len(a) > 3 and len(b) > 3 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.75)


def align(want, got):
    """Global alignment of script pieces (want) to heard pieces (got).

    Returns ops [(op, i, j)]: op is 'match' (same word), 'sub' (a different word in the same place: kept,
    timed from the heard word), 'del' (script word not heard: timed between its neighbours) or 'ins' (heard
    word not in the script). Ties prefer pairing the LATER heard words, so when a phrase was said twice the
    second take is the one used and the first one becomes 'ins' (and is cut as a restart)."""
    n, m = len(want), len(got)
    prev = [j * GAP for j in range(m + 1)]
    back = [bytearray(m + 1) for _ in range(n + 1)]   # 1 diag, 2 up (del), 3 left (ins)
    for j in range(1, m + 1):
        back[0][j] = 3
    for i in range(1, n + 1):
        cur = [i * GAP] + [0] * m
        bi = back[i]
        bi[0] = 2
        w = want[i - 1]
        for j in range(1, m + 1):
            g = got[j - 1]
            s = MATCH if w == g else (NEAR if _similar(w, g) else SUB)
            d, u, l = prev[j - 1] + s, prev[j] + GAP, cur[j - 1] + GAP
            if d >= u and d >= l:
                cur[j], bi[j] = d, 1
            elif l >= u:
                cur[j], bi[j] = l, 3
            else:
                cur[j], bi[j] = u, 2
        prev = cur
    # walk back from the end; at a tie the diagonal wins, which pairs the later heard words
    ops, i, j = [], n, m
    while i > 0 or j > 0:
        b = back[i][j] if i > 0 and j > 0 else (2 if i > 0 else 3)
        if b == 1:
            ops.append(("match" if want[i - 1] == got[j - 1] else "sub", i - 1, j - 1))
            i, j = i - 1, j - 1
        elif b == 2:
            ops.append(("del", i - 1, None))
            i -= 1
        else:
            ops.append(("ins", None, j - 1))
            j -= 1
    ops.reverse()
    return ops


def classify_insertions(ops, want, got):
    """Split heard-only words into cuts (restarts, stutters, fillers) and kept unscripted words.

    Returns (cut heard indices, kept unscripted heard indices, restarts count, fillers count)."""
    cut, kept, restarts, fillers = set(), [], 0, 0
    k = 0
    while k < len(ops):
        if ops[k][0] != "ins":
            k += 1
            continue
        run = []
        while k < len(ops) and ops[k][0] == "ins":
            run.append(ops[k][2])
            k += 1
        # script position right after the run, and right before it
        nxt = next((o[1] for o in ops[k:] if o[1] is not None), len(want))
        before = [o[1] for o in ops[:k - len(run)] if o[1] is not None]
        prv = before[-1] + 1 if before else 0
        words = [got[j] for j in run]
        real = [(j, w) for j, w in zip(run, words) if w not in FILLERS]
        for j, w in zip(run, words):
            if w in FILLERS:
                cut.add(j)
                fillers += 1
        if not real:
            continue
        ahead = set(want[nxt:nxt + len(real) + 4])
        behind = set(want[max(0, prv - len(real) - 4):prv])
        hits_ahead = sum(w in ahead for _, w in real) / len(real)
        hits_behind = sum(w in behind for _, w in real) / len(real)
        first_ok = (nxt < len(want) and real[0][1] == want[nxt]) or (prv > 0 and real[-1][1] == want[prv - 1])
        if (len(real) >= 2 and max(hits_ahead, hits_behind) >= 0.5) or (len(real) == 1 and first_ok):
            cut.update(j for j, _ in real)
            restarts += 1
        else:
            kept.extend(j for j, _ in real)
    return cut, kept, restarts, fillers


# ---------------------------------------------------------------- timing plan (pure, unit-tested)

def plan(script, heard, total_s):
    """Everything decided from the words alone.

    heard: [(text, start, end)] in seconds on the cleaned recording. Returns a dict with:
      scenes: {scene index: {"region": (a, b), "words": [(display, start, end)]}} in recording time
      remove: merged [(a, b)] intervals to cut out
      stats:  counts for the report and the checks"""
    words, pieces = script_words(script)
    got_p = heard_pieces(heard)
    want = [p for _, p in pieces]
    got = [p for p, _, _ in got_p]
    ops = align(want, got)
    cut, unscripted, restarts, fillers = classify_insertions(ops, want, got)

    # time for every script piece
    t_piece = [None] * len(want)
    exact = 0
    for op, i, j in ops:
        if op in ("match", "sub"):
            t_piece[i] = (got_p[j][1], got_p[j][2])
            exact += op == "match"
    filled = _interpolate(t_piece, total_s)

    # time for every display word = its first piece start .. last piece end
    w_time = {}
    for (wpos, _), t in zip(pieces, filled):
        a, b = w_time.get(wpos, (t[0], t[1]))
        w_time[wpos] = (min(a, t[0]), max(b, t[1]))
    found_scene = {}
    for (wpos, _), t in zip(pieces, t_piece):
        sc = words[wpos][0]
        f, n = found_scene.get(sc, (0, 0))
        found_scene[sc] = (f + (t is not None), n + 1)

    # heard words that stay in the recording, in time order
    keep_j = sorted(j for op, i, j in ops if op in ("match", "sub")) + list(unscripted)
    keep_j = sorted(set(keep_j))
    kept_t = [(got_p[j][1], got_p[j][2]) for j in keep_j]

    remove = []
    # restarts, stutters, fillers: cut from just after the kept word before to just before the kept word after
    for j in sorted(cut):
        a, b = got_p[j][1], got_p[j][2]
        before = [t for t in kept_t if t[1] <= a + 1e-6]
        after = [t for t in kept_t if t[0] >= b - 1e-6]
        lo = before[-1][1] if before else 0.0
        hi = after[0][0] if after else total_s
        pad_l = min(KEEP_PAUSE / 2, max(0.03, (a - lo) / 2))
        pad_r = min(KEEP_PAUSE / 2, max(0.03, (hi - b) / 2))
        remove.append((min(a, lo + pad_l), max(b, hi - pad_r)))
    # scene spans: first word start .. last word end
    order = sorted({words[p][0] for p in w_time})
    spans = {}
    for wpos, (a, b) in w_time.items():
        sc = words[wpos][0]
        s0, s1 = spans.get(sc, (a, b))
        spans[sc] = (min(s0, a), max(s1, b))
    edges = [(spans[x][1] + spans[y][0]) / 2 for x, y in zip(order, order[1:])]

    # long pauses between kept words inside a scene (the gap between scenes is set by the scene split)
    pauses = 0
    for (a0, b0), (a1, b1) in zip(kept_t, kept_t[1:]):
        if a1 - b0 > MAX_PAUSE and not any(b0 < e < a1 for e in edges):
            remove.append((b0 + KEEP_PAUSE / 2, a1 - KEEP_PAUSE / 2))
            pauses += 1
    remove = _merge(remove)

    # scene regions: from just before the first word to just after the last, split mid-gap
    scenes = {}
    for k, sc in enumerate(order):
        a, b = spans[sc]
        lo = 0.0 if k == 0 else (spans[order[k - 1]][1] + a) / 2
        hi = total_s if k == len(order) - 1 else (b + spans[order[k + 1]][0]) / 2
        region = (max(lo, a - SCENE_LEAD), min(hi, b + SCENE_TAIL))
        scenes[sc] = {"region": region,
                      "words": [(words[p][1], *w_time[p]) for p in sorted(w_time) if words[p][0] == sc]}
    stats = {"script_words": len(want), "heard_words": len(got), "found": exact,
             "found_share": round(exact / len(want), 3) if want else 0.0,
             "timed_from_neighbours": sum(t is None for t in t_piece),
             "restarts_cut": restarts, "fillers_cut": fillers, "pauses_shortened": pauses,
             "unscripted_words": len(unscripted),
             "scenes_low": sorted(sc for sc, (f, n) in found_scene.items() if n and f / n < MIN_FOUND_SCENE)}
    return {"scenes": scenes, "remove": remove, "stats": stats}


def _interpolate(ts, total):
    """Fill missing (start, end) by spreading the words evenly between their timed neighbours."""
    out = list(ts)
    i = 0
    while i < len(out):
        if out[i] is not None:
            i += 1
            continue
        k = i
        while k < len(out) and out[k] is None:
            k += 1
        lo = out[i - 1][1] if i > 0 else 0.0
        hi = out[k][0] if k < len(out) else total
        if hi < lo:
            hi = lo
        step = (hi - lo) / (k - i)
        for q in range(i, k):
            out[q] = (lo + (q - i) * step, lo + (q - i + 1) * step)
        i = k
    return out


def _merge(iv):
    out = []
    for a, b in sorted(x for x in iv if x[1] - x[0] > 0.02):
        if out and a <= out[-1][1] + 0.01:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def check(stats, test=False):
    """Reasons the recording can't be used (owner must record again)."""
    why = []
    if stats["found_share"] < MIN_FOUND:
        why.append(f"only {stats['found_share']:.0%} of the script's words were found in the recording "
                   f"(need {MIN_FOUND:.0%}); please read the script as written")
    if stats["scenes_low"]:
        why.append("these parts of the script seem missing or different: "
                   + ", ".join(str(s) for s in stats["scenes_low"][:12]))
    limit = max(20, int(MAX_UNSCRIPTED * stats["script_words"]))
    if stats["unscripted_words"] > limit:
        why.append(f"about {stats['unscripted_words']} spoken words are not in the script (up to {limit} is fine); "
                   "the audited script must be what is said")
    return why


# ---------------------------------------------------------------- audio

def ffmpeg(args):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", *args],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise PipelineError("ffmpeg failed: " + (p.stderr.strip().splitlines() or ["?"])[-1][:160])
    return p


def decode(path):
    """Any audio or video file -> float32 mono at SR."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "1",
                        "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if p.returncode != 0 or not p.stdout:
        raise VoiceProblem("a recording file could not be read; save it as m4a, mp3 or wav and upload again")
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


def join_parts(paths):
    gap = np.zeros(int(0.4 * SR), dtype=np.float32)
    parts = []
    for p in paths:
        parts += [decode(p), gap]
    return np.concatenate(parts[:-1]) if parts else np.zeros(0, dtype=np.float32)


def level_problems(x, test=False):
    why = []
    dur = len(x) / SR
    if not test and dur < MIN_INPUT_S:
        why.append(f"the recording is {dur / 60:.1f} minutes long; a long video needs at least 8 minutes of reading")
    if dur > MAX_INPUT_S:
        why.append(f"the recording is {dur / 60:.0f} minutes long (over {MAX_INPUT_S // 60}); is it the right file?")
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    if peak < 0.02:
        why.append("the recording is almost silent; check the microphone and record again")
    elif float(np.mean(np.abs(x) >= 0.999)) > 0.001:
        why.append("the recording is distorted (too loud, it clips); hold the phone a little further away and record again")
    return why


def clean(src, dst):
    """High-pass, light noise reduction, gentle compression, then two-pass loudness to TARGET_LUFS."""
    pre = "highpass=f=70,afftdn=nr=10:nf=-45:tn=1,acompressor=threshold=0.1:ratio=2.5:attack=15:release=250"
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(src), "-af",
                        f"{pre},loudnorm=I={TARGET_LUFS}:TP=-2:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p.stderr)
    if p.returncode != 0 or not m:
        raise PipelineError("loudness measure failed")
    import json
    j = json.loads(m.group(0))
    ln = (f"loudnorm=I={TARGET_LUFS}:TP=-2:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    ffmpeg(["-i", str(src), "-af", f"{pre},{ln},aresample={SR}", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_f32le", str(dst)])
    y, _ = sf.read(dst, dtype="float32")
    peak = float(np.max(np.abs(y))) or 1.0
    return (y * min(1.0, 0.89 / peak)).astype(np.float32), float(j["input_i"])


def noise_floor_db(y):
    f = int(0.05 * SR)
    if len(y) < f * 10:
        return None
    frames = y[: len(y) // f * f].reshape(-1, f)
    rms = np.sqrt(np.mean(frames ** 2, axis=1)) + 1e-9
    return round(float(20 * np.log10(np.percentile(rms, 10))), 1)


def cut_region(y, region, remove):
    """Audio of one scene region with the removed intervals taken out. Returns (audio, mapper)."""
    a, b = region
    keep, t = [], a
    for r0, r1 in remove:
        if r1 <= a or r0 >= b:
            continue
        if r0 > t:
            keep.append((t, r0))
        t = max(t, r1)
    if t < b:
        keep.append((t, b))
    pieces, offsets, out_t = [], [], 0.0
    nf = int(FADE * SR)
    for k0, k1 in keep:
        seg = y[int(round(k0 * SR)): int(round(k1 * SR))].copy()
        if len(seg) > 2 * nf and len(keep) > 1:
            ramp = np.linspace(0, 1, nf, dtype=np.float32)
            seg[:nf] *= ramp
            seg[-nf:] *= ramp[::-1]
        pieces.append(seg)
        offsets.append((k0, k1, out_t))
        out_t += len(seg) / SR

    def mapper(t):
        for k0, k1, o in offsets:
            if t < k0:
                return o
            if t <= k1:
                return o + (t - k0)
        return out_t
    audio = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
    return audio, mapper


# ---------------------------------------------------------------- recogniser

def whisper_words(y16):
    """[(text, start, end)] from faster-whisper. Model and size come from models.lock defaults."""
    from faster_whisper import WhisperModel
    name = os.environ.get("WHISPER_MODEL", "small.en")
    model = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
    segs, _ = model.transcribe(y16, language="en", word_timestamps=True, beam_size=5,
                               condition_on_previous_text=False, vad_filter=True,
                               vad_parameters={"min_silence_duration_ms": 500})
    out = []
    for s in segs:
        for w in s.words or []:
            out.append((w.word.strip(), float(w.start), float(w.end)))
    return out


def resample16(y):
    with tempfile.TemporaryDirectory() as t:
        src, dst = Path(t) / "a.wav", Path(t) / "b.wav"
        sf.write(src, y, SR, subtype="FLOAT")
        ffmpeg(["-i", str(src), "-ac", "1", "-ar", str(ASR_SR), "-c:a", "pcm_f32le", str(dst)])
        z, _ = sf.read(dst, dtype="float32")
    return z


# ---------------------------------------------------------------- main

def build(item, script, paths, recogniser=whisper_words):
    """Make tts.json + per-scene wavs from the recording files. Raises VoiceProblem for the owner."""
    d = item_dir(item)
    test = is_test(item)
    if script["format"] != "long_video" and not test:
        raise PipelineError("the owner's voice is only used for long videos")
    raw = join_parts(paths)
    why = level_problems(raw, test)
    if why:
        raise VoiceProblem("; ".join(why))
    out = d / "tts"
    out.mkdir(exist_ok=True)
    raw_wav = d / "voice_raw.wav"
    sf.write(raw_wav, raw, SR, subtype="FLOAT")
    y, input_lufs = clean(raw_wav, d / "voice_clean.wav")
    raw_wav.unlink()
    total = len(y) / SR
    heard = recogniser(resample16(y))
    if not heard:
        raise VoiceProblem("no speech was found in the recording")
    p = plan(script, heard, total)
    st = p["stats"]
    why = check(st, test)
    if why:
        raise VoiceProblem("; ".join(why))
    scenes = []
    for i, sc in enumerate(script["scenes"], start=1):
        rec = {"index": i, "wav": None, "duration": 0.0, "words": []}
        if i in p["scenes"]:
            g = p["scenes"][i]
            audio, mp = cut_region(y, g["region"], p["remove"])
            wav = out / f"scene_{i:02d}.wav"
            sf.write(wav, audio, SR, subtype="PCM_16")
            dur = len(audio) / SR
            ws, last = [], 0.0
            for text, a, b in g["words"]:
                s0 = max(last, min(mp(a), dur))
                s1 = max(s0 + 0.02, min(mp(b), dur))
                ws.append({"text": text, "ws": True, "start": round(s0, 3), "end": round(s1, 3)})
                last = s0
            rec.update(wav=str(wav.relative_to(d)), duration=round(dur, 3), words=ws)
        scenes.append(rec)
    tts = {"engine": "owner", "voice": "owner", "speed": 1.0, "sample_rate": SR, "scenes": scenes}
    _, video_len = timeline(script, tts)
    speech = sum(s["duration"] for s in scenes)
    report = {"source_files": len(paths), "recording_minutes": round(total / 60, 2),
              "narration_minutes": round(speech / 60, 2), "video_minutes": round(video_len / 60, 2),
              "input_loudness_lufs": round(input_lufs, 1), "noise_floor_db": noise_floor_db(y), **st,
              "warnings": []}
    if report["noise_floor_db"] is not None and report["noise_floor_db"] > -50:
        report["warnings"].append("background noise is audible; a quieter room or a closer phone helps")
    if st["timed_from_neighbours"] > 0.05 * st["script_words"]:
        report["warnings"].append("some words were timed from their neighbours; captions may drift a little")
    if video_len < LONG_MIN_S and not test:
        raise VoiceProblem(f"the video would be {int(video_len // 60)}:{int(video_len % 60):02d} long; long videos "
                           "need 8:00. Read a little slower, with natural pauses, and record again")
    (d / "voice_clean.wav").unlink(missing_ok=True)
    write_json(d / "tts.json", tts)
    write_json(d / "voice_report.json", report)
    log(f"{item}: owner voice done, parts={len(paths)}, narration={speech:.1f}s, video={video_len:.1f}s, "
        f"found={st['found_share']:.0%}, restarts cut={st['restarts_cut']}, pauses shortened={st['pauses_shortened']}, "
        f"unscripted={st['unscripted_words']}")
    return report


def selftest_recording(script, dest):
    """Stand-in recording for TEST- items: flite reads each scene, with a restart in scene 2 and a 2.5 s
    pause in scene 3, so the cuts are exercised end to end with the real recogniser."""
    parts = []
    with tempfile.TemporaryDirectory() as t:
        def say(text, name):
            txt, wav = Path(t) / f"{name}.txt", Path(t) / f"{name}.wav"
            txt.write_text(text)
            ffmpeg(["-f", "lavfi", "-i", f"flite=textfile={txt}:voice=slt", "-ar", str(SR), "-ac", "1", str(wav)])
            a, _ = sf.read(wav, dtype="float32")
            return a
        sil = lambda s: np.zeros(int(s * SR), dtype=np.float32)  # noqa: E731
        parts.append(sil(1.0))
        for i, sc in enumerate(script["scenes"], start=1):
            text = (sc.get("narration") or "").strip()
            if not text:
                continue
            if i == 2:
                parts += [say(" ".join(text.split()[:5]), "restart"), sil(0.8)]
            if i == 3:
                w = text.split()
                half = len(w) // 2
                parts += [say(" ".join(w[:half]), f"s{i}a"), sil(2.5), say(" ".join(w[half:]), f"s{i}b")]
            else:
                parts.append(say(text, f"s{i}"))
            parts.append(sil(1.2))
    sf.write(dest, np.concatenate(parts) * 0.5, SR, subtype="PCM_16")
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("item")
    ap.add_argument("--files", default="", help="test items: local recording files, comma-separated, in order")
    ap.add_argument("--drive-ids", default="", help="Drive file ids, comma-separated, in order")
    ap.add_argument("--selftest", action="store_true", help="test items: make a stand-in recording with flite")
    a = ap.parse_args()
    d = item_dir(a.item)
    problem = d / ".voice_problem"
    problem.unlink(missing_ok=True)
    try:
        quiet_libraries()
        script = load_item_script(a.item)
        if a.drive_ids:
            from pipeline.common import Drive
            drive, paths = Drive(), []
            rec = d / "recording"
            rec.mkdir(exist_ok=True)
            for n, fid in enumerate(x.strip() for x in a.drive_ids.split(",") if x.strip()):
                paths.append(drive.download(fid, rec / f"part_{n + 1:02d}"))
        elif is_test(a.item) and (a.files or a.selftest):
            paths = [Path(x) for x in a.files.split(",") if x] or [selftest_recording(script, d / "selftest.wav")]
        else:
            raise VoiceProblem("no recording is linked to this video yet")
        build(a.item, script, paths)
    except VoiceProblem as e:
        problem.write_text(str(e)[:400])
        print("owner voice needs a new recording:", e)
        sys.exit(EXIT_OWNER)


if __name__ == "__main__":
    try:
        main()
    except PipelineError as e:
        print("owner voice failed:", e)
        sys.exit(1)
