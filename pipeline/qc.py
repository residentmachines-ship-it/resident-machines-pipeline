"""qc.py ITEM - checks every rendered file before it goes to Drive (manual Section 7.3).

Hard fails (exit 1): wrong size/fps/codec, missing audio, loudness off by more than 1 LU,
true peak above -1.0 dBTP, Short over 60 s with music or over 90 s for Reels, Short under 3 s,
captions missing for a format that burns them, title/description limits, a black first frame
(platforms use it as the cover).
Long videos must be at least 8 minutes (owner's rule, 13 Dec 2026); TEST- items only get a warning.
Writes work/ITEM/qc.json; prints only numbers and pass/fail.
"""
import json
import re
import subprocess
import sys

from pipeline import cover
from pipeline.common import FORMATS, PipelineError, item_dir, load_item_script, log, read_json, write_json

TARGET, TOL, MAX_TP = -14.0, 1.0, -1.0


def probe(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if p.returncode:
        raise PipelineError("ffprobe failed")
    return json.loads(p.stdout)


def loudness(path):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", str(path), "-map", "0:a:0",
                        "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    tail = p.stderr[p.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    tp = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS", tail)
    if not i or not tp:
        raise PipelineError("loudness check failed")
    return float(i.group(1)), float("-inf") if tp.group(1) == "-inf" else float(tp.group(1))


def check_file(path, fmt, role, has_music, is_test=False):
    errs, warns = [], []
    j = probe(path)
    v = [s for s in j["streams"] if s["codec_type"] == "video"]
    a = [s for s in j["streams"] if s["codec_type"] == "audio"]
    dur = float(j["format"]["duration"])
    f = FORMATS[fmt]
    if not v or v[0]["codec_name"] != "h264" or v[0]["pix_fmt"] != "yuv420p":
        errs.append("video must be H.264 yuv420p")
    elif (v[0]["width"], v[0]["height"]) != (f["w"], f["h"]):
        errs.append(f"size {v[0]['width']}x{v[0]['height']}")
    elif v[0]["r_frame_rate"] != f"{f['fps']}/1":
        errs.append(f"frame rate {v[0]['r_frame_rate']}")
    if not a or a[0]["codec_name"] != "aac" or int(a[0]["sample_rate"]) != 48000 or a[0]["channels"] != 2:
        errs.append("audio must be AAC 48 kHz stereo")
    y0 = cover.first_frame_luma(path)
    if cover.is_black(y0):
        (warns if is_test else errs).append(f"first frame is black (luma {y0:.0f}); it becomes the cover")
    lufs, tp = loudness(path)
    if abs(lufs - TARGET) > TOL:
        errs.append(f"loudness {lufs} LUFS")
    if tp > MAX_TP:
        errs.append(f"true peak {tp} dBTP")
    if fmt == "short":
        if dur < 3:
            errs.append("Short under 3 s")
        if role == "youtube" and has_music and dur > 60:
            errs.append("Short with music over 60 s")
        if role == "youtube" and dur > 180:
            errs.append("Short over 3 minutes")
        if role == "meta" and dur > 90:
            errs.append("Reel over 90 s")
    else:
        if dur < 480:
            msg = f"long video is {dur:.0f}s, minimum is 8 minutes (480 s)"
            (warns if is_test else errs).append(msg)
    return {"file": path.name, "duration": round(dur, 2), "lufs": lufs, "true_peak": tp,
            "size_mb": round(int(j["format"]["size"]) / 1e6, 1), "errors": errs, "warnings": warns}


def main(item):
    d = item_dir(item)
    s = load_item_script(item)
    asm = read_json(d / "assemble.json")
    music = read_json(d / "music.json") if (d / "music.json").exists() else {}
    errs, results = [], []
    if len(s["title"]) > 100:
        errs.append("title over 100 characters")
    if len(s["description"]) > 4500:
        errs.append("description over 4500 characters")
    if s.get("burn_captions", True) and not (d / "captions.ass").exists():
        errs.append("captions missing")
    if "safety_line" in s and s["safety_line"] is not True:
        errs.append("safety_line is required on every video (true or left out)")
    seen = set()
    for role, name in asm["files"].items():
        if name in seen:
            continue
        seen.add(name)
        has_music = bool(music.get("youtube")) if role == "youtube" else bool(music.get("meta"))
        r = check_file(d / "out" / name, s["format"], role, has_music, is_test=item.upper().startswith("TEST-"))
        if role == "youtube" and "meta" in asm["files"] and asm["files"]["meta"] == name and r["duration"] > 90 \
                and s["format"] == "short":
            r["errors"].append("Reel over 90 s")
        results.append(r)
        errs += [f"{name}: {e}" for e in r["errors"]]
    if s["format"] == "long_video" and not (d / "thumbnail.jpg").exists():
        errs.append("thumbnail missing")
    write_json(d / "qc.json", {"passed": not errs, "errors": errs, "files": results})
    for r in results:
        log(f"{item}: {r['file']} {r['duration']}s {r['lufs']} LUFS peak {r['true_peak']} dBTP {r['size_mb']} MB"
            + (f" warnings={len(r['warnings'])}" if r["warnings"] else ""))
        for w in r["warnings"]:
            log("  warning:", w)
    if errs:
        for e in errs:
            log("  QC fail:", e)
        raise PipelineError("QC failed")
    log(f"{item}: QC passed")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except PipelineError as e:
        print("qc failed:", e)
        sys.exit(1)
