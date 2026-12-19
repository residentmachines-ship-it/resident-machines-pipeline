"""assemble.py ITEM - FFmpeg assembly of one video (manual Section 7).

Inputs in work/ITEM/: script.md, tts.json + tts/*.wav, images/*.png, captions.ass, music.json.
Outputs in work/ITEM/out/:
  youtube.mp4   H.264 High, yuv420p BT.709, 30 fps, closed 2-second GOP, AAC 48 kHz stereo 192 kb/s,
                loudness -14 LUFS integrated, true peak -1.5 dBTP, +faststart.
  meta.mp4      only when Facebook/Instagram need a different mix (track not cleared off YouTube):
                same picture, voice-only audio.
Picture: Remotion kit clips for scenes with a remotion: block when renderer is mixed (remotion_scenes.py),
slow Ken Burns move on FLUX scenes, still cards, animated labels/arrows/flow on cutaway and
diagram scenes (motion.py, drawn frame by frame with Pillow and piped to FFmpeg), burned captions (current word in amber),
no fade-in (the first frame is the real picture, so covers and previews never
show black), 0.3 s fade-out at the end. Music is looped to length, faded, and ducked under the voice with a sidechain
compressor before the two-pass loudness step.
Nothing from the script is printed; FFmpeg output goes to work/ITEM/ffmpeg.log.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys

import numpy as np
import soundfile as sf

from PIL import Image

from pipeline import motion, remotion_scenes
from pipeline.common import (FONTS, FORMATS, PipelineError, item_dir, load_item_script, log, read_json, run,
                             segment_image, timeline, write_json)

FPS = 30
SR = 48000
LUFS, TP, LRA = -14.0, -1.5, 11.0
# AAC encoding can push peaks up by a dB or more on music with sharp hits, so the mix also goes through
# a 4x oversampled peak limiter (no make-up gain) and the encoded file is measured; if it still peaks
# above PEAK_GOAL the limiter ceiling is lowered and the audio encoded again (qc.py fails above -1.0).
LIMIT_START, PEAK_GOAL, LIMIT_TRIES = -2.5, -1.2, 6
# each try also checks loudness: if hard limiting pulled it below LUFS_LOW, the next try adds
# that much gain before the limiter, so the file stays inside qc.py's -14 +/- 1 LUFS.
LUFS_LOW, LUFS_HIGH = LUFS - 0.6, LUFS + 0.6
LOWPASS = "lowpass=f=16000:p=2,lowpass=f=16000:p=2"  # AAC drops this band anyway; limiting it first stops overshoot
# 320 kbps leaves less AAC noise on top of limited audio, so peaks overshoot 1 to 2 dB less than at 192k
# (YouTube suggests 384 kbps for stereo uploads).
AAC_BITRATE = "320k"
# background music level before ducking (0.30 until Dec 16; lowered about 3.5 dB on Balu's ask)
MUSIC_VOLUME = 0.20
ZOOM = 0.06


def esc(p):
    return str(p).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace(",", "\\,")


def ff(args, d):
    run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *args], log_path=d / "ffmpeg.log")


def segment_video(d, seg, n, i, W, H, flux_scene, out):
    img = segment_image(d, seg)
    color = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
    if flux_scene or seg["kind"] == "sting":
        z = f"1+{ZOOM}*on/{n}" if i % 2 == 0 else f"{1 + ZOOM}-{ZOOM}*on/{n}"
        dx = "+0" if seg["kind"] == "sting" else ("+iw*0.01*on/%d" % n if i % 4 < 2 else "-iw*0.01*on/%d" % n)
        vf = (f"scale={int(W * 1.5)}:{int(H * 1.5)}:flags=lanczos,"
              f"zoompan=z='{z}':x='iw/2-iw/zoom/2{dx}':y='ih/2-ih/zoom/2':d={n}:s={W}x{H}:fps={FPS},"
              f"{color}")
        inp = ["-i", str(img)]
    else:
        vf = f"scale={W}:{H}:flags=lanczos,fps={FPS},{color}"
        inp = ["-loop", "1", "-framerate", str(FPS), "-i", str(img)]
    ff([*inp, "-vf", vf, "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-an", str(out)], d)


def narration(d, segs, total, tts):
    sr = tts["sample_rate"]
    buf = np.zeros(int(round(total * sr)) + sr, dtype=np.float32)
    for g in segs:
        if g["wav"]:
            a, r = sf.read(d / g["wav"], dtype="float32")
            if r != sr:
                raise PipelineError("tts sample rate mismatch")
            s = int(round(g["voice_at"] * sr))
            buf[s:s + len(a)] += a[: max(0, len(buf) - s)]
    buf = buf[: int(round(total * sr))]
    out = d / "audio" / "narration.wav"
    sf.write(out, np.clip(buf, -1, 1), sr, subtype="PCM_16")
    return out


def mix(d, voice, music_file, total, out):
    if music_file:
        fc = (f"[0:a]aresample={SR},aformat=channel_layouts=stereo,asplit=2[v][sc];"
              f"[1:a]aresample={SR},aformat=channel_layouts=stereo,atrim=0:{total:.3f},asetpts=N/SR/TB,"
              f"volume={MUSIC_VOLUME},afade=t=in:d=1.0,afade=t=out:st={max(0.0, total - 2.5):.3f}:d=2.5[m];"
              f"[m][sc]sidechaincompress=threshold=0.02:ratio=12:attack=15:release=400[md];"
              f"[v][md]amix=inputs=2:duration=first:normalize=0[o]")
        ff(["-i", str(voice), "-stream_loop", "-1", "-i", str(music_file), "-filter_complex", fc,
            "-map", "[o]", "-t", f"{total:.3f}", "-c:a", "pcm_f32le", str(out)], d)
    else:
        ff(["-i", str(voice), "-af", f"aresample={SR},aformat=channel_layouts=stereo",
            "-t", f"{total:.3f}", "-c:a", "pcm_f32le", str(out)], d)


def loudnorm(d, src, out):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(src), "-af",
                        f"loudnorm=I={LUFS}:TP={TP}:LRA={LRA}:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p.stderr)
    if p.returncode != 0 or not m:
        raise PipelineError("loudness measurement failed")
    j = json.loads(m.group(0))
    if float(j["input_i"]) < -70:
        raise PipelineError("audio is silent")
    af = (f"loudnorm=I={LUFS}:TP={TP}:LRA={LRA}:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:"
          f"linear=true:print_format=summary,aresample={SR}")
    ff(["-i", str(src), "-af", af, "-c:a", "pcm_s16le", "-ar", str(SR), str(out)], d)


def limit(d, src, out, ceiling_db, gain_db=0.0):
    lin = max(0.0625, min(1.0, 10 ** (ceiling_db / 20)))
    af = (f"{LOWPASS},volume={gain_db:.2f}dB,aresample=192000,"
          f"alimiter=limit={lin:.4f}:level=0:attack=1:release=60:asc=1,aresample={SR}")
    ff(["-i", str(src), "-af", af, "-c:a", "pcm_s16le", "-ar", str(SR), str(out)], d)


def measure(path):
    from pipeline.qc import loudness
    return loudness(path)


def next_try(ceiling, gain, lufs, tp):
    """Return the ceiling and gain for the next try, or None when this try is good enough."""
    peak_ok, loud_ok = tp <= PEAK_GOAL, LUFS_LOW <= lufs <= LUFS_HIGH
    if peak_ok and loud_ok:
        return None
    if not peak_ok:
        ceiling -= max(0.5, (tp - PEAK_GOAL) / 2 + 0.3)
    if lufs < LUFS_LOW or lufs > LUFS_HIGH:
        gain += LUFS - lufs
    return max(-24.0, ceiling), max(-12.0, min(12.0, gain))


def score(lufs, tp):
    """Lower is better: how far a try is outside the QC limits (0 means it passes)."""
    from pipeline.qc import TARGET, TOL, MAX_TP
    return max(0.0, abs(lufs - TARGET) - TOL + 0.2) + max(0.0, tp - MAX_TP + 0.2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("item")
    a = ap.parse_args()
    d = item_dir(a.item)
    s = load_item_script(a.item)
    tts = read_json(d / "tts.json")
    music = read_json(d / "music.json") if (d / "music.json").exists() else {"youtube": None, "meta": None,
                                                                              "meta_same_as_youtube": True}
    platforms = read_json(d / "fetch.json").get("platforms", ["youtube"])
    fmt = FORMATS[s["format"]]
    W, H = fmt["w"], fmt["h"]
    segs, total = timeline(s, tts)
    for sub in ("segments", "audio", "out"):
        (d / sub).mkdir(exist_ok=True)
    for f in (d / "out").glob("*"):
        f.unlink()

    # picture: one clip per segment, frame boundaries rounded on the absolute timeline (no drift)
    lst = []
    for i, g in enumerate(segs):
        f0, f1 = round(g["start"] * FPS), round((g["start"] + g["duration"]) * FPS)
        n = f1 - f0
        sc = s["scenes"][g["index"] - 1] if g["kind"] == "scene" else None
        flux = bool(sc) and sc["visual"]["type"] == "flux"
        out = d / "segments" / f"seg_{i:03d}.mp4"
        pre = remotion_scenes.clip_for(d, g["index"]) if sc else None
        if pre:  # renderer: mixed, rendered by remotion_scenes.py with exactly n frames
            shutil.copyfile(pre, out)
        elif sc and motion.has_motion(sc):
            plate = Image.open(d / "images" / f"scene_{g['index']:02d}_plate.png")
            words = [dict(w, start=w["start"] - g["start"]) for w in g["words"]]
            motion.Scene(plate, sc, words, n / FPS, W, H, i).render(
                n, out, d / "ffmpeg.log", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p")
        else:
            segment_video(d, g, n, i, W, H, flux, out)
        lst.append(f"file '{out.name}'")
    (d / "segments" / "list.txt").write_text("\n".join(lst) + "\n")
    n_total = round(total * FPS)
    vf = []
    if s.get("burn_captions", True) and (d / "captions.ass").exists():
        vf.append(f"subtitles=filename='{esc(d / 'captions.ass')}':fontsdir='{esc(FONTS)}'")
    # no fade-in: Instagram and Facebook use the first frame as the cover by default (black tiles, 19 Dec 2026)
    vf.append(f"fade=t=out:st={n_total / FPS - 0.3:.3f}:d=0.3")
    vf.append("format=yuv420p")
    picture = d / "audio" / "picture.mp4"
    ff(["-f", "concat", "-safe", "0", "-i", str(d / "segments" / "list.txt"), "-vf", ",".join(vf),
        "-frames:v", str(n_total), "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-level", "4.2", "-crf", "19",
        "-maxrate", "16M", "-bufsize", "32M", "-g", str(2 * FPS), "-keyint_min", str(2 * FPS),
        "-sc_threshold", "0", "-flags", "+cgop", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-an", str(picture)], d)

    voice = narration(d, segs, n_total / FPS, tts)
    T = n_total / FPS

    def build(music_rel, name):
        raw, norm = d / "audio" / f"{name}_mix.wav", d / "audio" / f"{name}_norm.wav"
        mix(d, voice, d / music_rel if music_rel else None, T, raw)
        loudnorm(d, raw, norm)
        out = d / "out" / f"{name}.mp4"
        lim = d / "audio" / f"{name}_lim.wav"
        best = d / "out" / f"{name}_best.mp4"
        ceiling, gain, best_score = LIMIT_START, 0.0, None
        for attempt in range(1, LIMIT_TRIES + 1):
            limit(d, norm, lim, ceiling, gain)
            ff(["-i", str(picture), "-i", str(lim), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                "-c:a", "aac", "-b:a", AAC_BITRATE, "-ar", str(SR), "-ac", "2", "-movflags", "+faststart",
                "-shortest", str(out)], d)
            lufs, tp = measure(out)
            sc = score(lufs, tp)
            if best_score is None or sc < best_score:
                best_score = sc
                shutil.copyfile(out, best)
            nxt = next_try(ceiling, gain, lufs, tp)
            if nxt is None:
                break
            log(f"{a.item}: {name} try {attempt}: {lufs} LUFS, peak {tp} dBTP "
                f"(limiter {ceiling:.1f} dB, gain {gain:+.1f} dB), trying again")
            ceiling, gain = nxt
        shutil.move(str(best), str(out))
        return out

    files = {"youtube": build((music["youtube"] or {}).get("file"), "youtube").name}
    needs_meta = any(p in ("facebook", "instagram") for p in platforms)
    if needs_meta:
        if music["youtube"] and not music.get("meta"):
            files["meta"] = build(None, "meta").name  # voice-only for Facebook/Instagram
        else:
            files["meta"] = files["youtube"]
    write_json(d / "assemble.json", {"duration": round(T, 3), "segments": len(segs), "files": files,
                                     "music_youtube": bool(music["youtube"]),
                                     "music_meta": bool(music.get("meta")) if needs_meta else None})
    log(f"{a.item}: assembled {T:.1f}s, {len(segs)} segments, files={','.join(sorted(set(files.values())))}")


if __name__ == "__main__":
    try:
        main()
    except PipelineError as e:
        print("assemble failed:", e)
        sys.exit(1)
