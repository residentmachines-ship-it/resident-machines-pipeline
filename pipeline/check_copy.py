"""check_copy.py ITEM - small copies of a TEST- render for checking motion (never for posting).

Writes work/ITEM/check_small.mp4 (540x960, about 2-4 MB, under the Drive connector's 10 MB download limit)
and work/ITEM/frames_sheet.jpg (one frame every second), so a reviewer that cannot download the full
youtube.mp4 can still watch the moves, glows and labels. Real items are skipped. Best effort.
"""
import subprocess
import sys

from PIL import Image

from pipeline.common import is_test, item_dir, log, read_json

MAX_BYTES = 9_000_000
COLS = 6
W = 270


def main(item):
    if not is_test(item):
        log(f"{item}: check copy skipped (real items only get the full files)")
        return
    d = item_dir(item)
    asm = read_json(d / "assemble.json")
    video = d / "out" / asm["files"]["youtube"]
    small = d / "check_small.mp4"
    for crf in (30, 34, 38):
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", str(video), "-vf",
                        "scale=540:-2", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-c:a", "aac",
                        "-b:a", "96k", "-movflags", "+faststart", str(small)], check=True)
        if small.stat().st_size <= MAX_BYTES:
            break
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(video)], capture_output=True, text=True, check=True).stdout.strip())
    tmp = d / "check_frames"
    tmp.mkdir(exist_ok=True)
    frames = []
    t = 0.5
    while t < dur:
        out = tmp / f"f{len(frames):03d}.png"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-ss", f"{t:.2f}", "-i",
                        str(video), "-frames:v", "1", "-vf", f"scale={W}:-2", str(out)], check=True)
        frames.append(Image.open(out).convert("RGB"))
        t += 1.0
    h = frames[0].height
    rows = -(-len(frames) // COLS)
    sheet = Image.new("RGB", (COLS * W, rows * h), (20, 20, 20))
    for i, im in enumerate(frames):
        sheet.paste(im, ((i % COLS) * W, (i // COLS) * h))
    sheet.save(d / "frames_sheet.jpg", quality=82)
    log(f"{item}: check copy {small.stat().st_size / 1e6:.1f} MB, frames sheet {len(frames)} frames (one a second)")


if __name__ == "__main__":
    main(sys.argv[1])
