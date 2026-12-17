"""review_sheet.py ITEM - one picture per scene, beside its narration, for the Gate 3 look.

Takes a frame from the middle of every scene of out/youtube video and puts it next to the first words
of that scene's narration, so a picture that doesn't match what is said is easy to spot
(the RM-S002 and RM-S006 openings at launch). Writes work/ITEM/review_sheet.jpg; upload_preview.py
puts it in the preview folder. Best effort: a failure here never stops the render.
"""
import subprocess
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont

from pipeline.common import FONT_B, FONT_M, item_dir, load_item_script, log, read_json, timeline

COLS = 4
THUMB_W = 480
TEXT_H = 120
PAD = 16


def frame(video, t, out, w):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                    "-vf", f"scale={w}:-2", str(out)], check=True)
    return Image.open(out).convert("RGB")


def main(item):
    d = item_dir(item)
    s = load_item_script(item)
    asm = read_json(d / "assemble.json")
    video = d / "out" / asm["files"]["youtube"]
    segs, _ = timeline(s, read_json(d / "tts.json"))
    scenes = [g for g in segs if g["kind"] == "scene"]
    tiles = []
    for g in scenes:
        img = frame(video, g["start"] + g["duration"] / 2, d / f"rs_{g['index']:02d}.jpg", THUMB_W)
        sc = s["scenes"][g["index"] - 1]
        words = " ".join((sc.get("narration") or "").split()[:22])
        tiles.append((g["index"], (sc.get("visual") or {}).get("type", ""), img, words))
    th = max(t[2].height for t in tiles)
    rows = -(-len(tiles) // COLS)
    W = COLS * (THUMB_W + PAD) + PAD
    H = rows * (th + TEXT_H + PAD) + PAD + 50
    sheet = Image.new("RGB", (W, H), (245, 245, 242))
    dr = ImageDraw.Draw(sheet)
    fb, fm = ImageFont.truetype(str(FONT_B), 22), ImageFont.truetype(str(FONT_M), 17)
    dr.text((PAD, 14), f"{item}  {s.get('title', '')[:90]}", font=fb, fill=(20, 20, 20))
    for n, (idx, kind, img, words) in enumerate(tiles):
        x = PAD + (n % COLS) * (THUMB_W + PAD)
        y = 50 + PAD + (n // COLS) * (th + TEXT_H + PAD)
        sheet.paste(img, (x, y))
        dr.text((x, y + th + 4), f"Scene {idx}  ({kind})", font=fb, fill=(20, 20, 20))
        for k, line in enumerate(textwrap.wrap(words, 52)[:3]):
            dr.text((x, y + th + 32 + k * 22), line, font=fm, fill=(60, 60, 60))
    sheet.save(d / "review_sheet.jpg", quality=82)
    for p in d.glob("rs_*.jpg"):
        p.unlink()
    log(f"{item}: review sheet with {len(tiles)} scenes")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as e:  # never stops the render
        print("review sheet skipped:", type(e).__name__)
