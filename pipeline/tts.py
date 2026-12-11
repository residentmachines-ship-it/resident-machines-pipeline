"""tts.py ITEM --engine kokoro --voice af_heart

Makes one WAV per scene with word timings, for captions and scene lengths.
  work/ITEM/tts/scene_NN.wav  (24 kHz mono)
  work/ITEM/tts.json          {"sample_rate", "scenes": [{"index", "wav", "duration", "words": [...]}]}

Engines:
  kokoro  Kokoro-82M (Apache 2.0) on CPU. The production voice.
  flite   ffmpeg's built-in flite voice, ONLY for local pipeline tests without model downloads.
          Word timings are spread evenly. Never use it for a real video.
Narration text is never printed.
"""
import argparse
import re
import subprocess
import sys

import numpy as np
import soundfile as sf

from pipeline.common import PipelineError, is_test, item_dir, load_item_script, log, quiet_libraries, write_json

SR = 24000
WORD_RE = re.compile(r"[A-Za-z0-9]")


def kokoro_scene(pipe, text, voice, speed):
    audio, words, offset = [], [], 0.0
    for res in pipe(text, voice=voice, speed=speed, split_pattern=r"\n+"):
        if res.audio is None:
            continue
        a = res.audio.detach().cpu().numpy().astype(np.float32)
        for t in res.tokens or []:
            if t.start_ts is None or t.end_ts is None:
                continue
            words.append({"text": t.text, "ws": bool(t.whitespace),
                          "start": round(offset + float(t.start_ts), 3), "end": round(offset + float(t.end_ts), 3)})
        audio.append(a)
        offset += len(a) / SR
    if not audio:
        raise PipelineError("voice produced no audio")
    return np.concatenate(audio), words


def flite_scene(text, tmp):
    # Test-only stand-in. Text goes through a file, never the command line or the log.
    txt = tmp.with_suffix(".txt")
    txt.write_text(text)
    wav = tmp.with_suffix(".flite.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"flite=textfile={txt}:voice=slt",
                    "-ar", str(SR), "-ac", "1", str(wav)], check=True)
    a, _ = sf.read(wav, dtype="float32")
    txt.unlink(); wav.unlink()
    toks = re.findall(r"\S+", text)
    dur = len(a) / SR
    lead, tail = 0.15, 0.2
    span = max(dur - lead - tail, 0.1)
    weights = [max(len(re.sub(r"\W", "", t)), 1) + 1 for t in toks]
    total, t0, words = sum(weights), lead, []
    for tok, w in zip(toks, weights):
        d = span * w / total
        m = re.match(r"^(.*?)([.,!?;:]*)$", tok)
        words.append({"text": m.group(1), "ws": not m.group(2), "start": round(t0, 3), "end": round(t0 + d * 0.9, 3)})
        if m.group(2):
            words.append({"text": m.group(2), "ws": True, "start": round(t0 + d * 0.9, 3), "end": round(t0 + d, 3)})
        t0 += d
    return a, words


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("item")
    ap.add_argument("--engine", default="kokoro", choices=["kokoro", "flite"])
    ap.add_argument("--voice", default="af_heart")
    a = ap.parse_args()
    if a.engine == "flite" and not is_test(a.item):
        raise PipelineError("the flite test voice is only for TEST- items")
    quiet_libraries()
    s = load_item_script(a.item)
    d = item_dir(a.item)
    out = d / "tts"
    out.mkdir(exist_ok=True)
    voice = s.get("voice") or a.voice
    speed = float(s.get("speed", 1.0))
    if not 0.7 <= speed <= 1.3:
        raise PipelineError("speed must be between 0.7 and 1.3")
    pipe = None
    if a.engine == "kokoro":
        from kokoro import KPipeline
        pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    scenes = []
    for i, sc in enumerate(s["scenes"], start=1):
        text = (sc.get("narration") or "").strip()
        rec = {"index": i, "wav": None, "duration": 0.0, "words": []}
        if text:
            if a.engine == "kokoro":
                audio, words = kokoro_scene(pipe, text, voice, speed)
            else:
                audio, words = flite_scene(text, out / f"scene_{i:02d}")
            peak = float(np.max(np.abs(audio))) or 1.0
            audio = audio * min(1.0, 0.89 / peak)  # keep headroom, no clipping
            wav = out / f"scene_{i:02d}.wav"
            sf.write(wav, audio, SR, subtype="PCM_16")
            rec.update(wav=str(wav.relative_to(d)), duration=round(len(audio) / SR, 3), words=words)
        scenes.append(rec)
    total = sum(x["duration"] for x in scenes)
    write_json(d / "tts.json", {"engine": a.engine, "voice": voice, "speed": speed, "sample_rate": SR, "scenes": scenes})
    log(f"{a.item}: voice done, engine={a.engine}, scenes={len(scenes)}, narration={total:.1f}s")


if __name__ == "__main__":
    try:
        main()
    except PipelineError as e:
        print("tts failed:", e)
        sys.exit(1)
