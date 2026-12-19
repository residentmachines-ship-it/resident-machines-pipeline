"""cover.py - picks the frame that every platform shows as a video's cover.

Videos rendered before 19 Dec 2026 start with a 0.3 s fade from black, and Instagram uses the first
frame as the Reel's cover unless told otherwise, so those Reels showed a black tile. This module finds
the first frame from COVER_AT seconds on that is clearly not black, and saves it as a JPEG for the
platforms that take a picture (Facebook Reels). Instagram gets the same moment as thumb_offset.
Needs ffmpeg on the PATH.
"""
import re
import subprocess
from pathlib import Path

from pipeline.common import PipelineError

COVER_AT = 1.0                       # seconds; the opening title card is fully drawn by then
TRY_AT = (1.0, 1.5, 2.0, 3.0, 5.0, 8.0)
BLACK_Y = 20.0                       # mean luma in TV range: pure black is 16


def luma_at(video, t):
    """Mean luma (0-255, TV range) of the frame at t seconds."""
    seek = ["-ss", f"{t:.3f}"] if t > 0 else []  # -ss 0 on a JPEG makes ffmpeg read no frame
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", *seek, "-i",
                        str(video), "-frames:v", "1", "-vf", "format=yuv420p,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"YAVG=([\d.]+)", p.stdout + p.stderr)
    if p.returncode or not m:
        raise PipelineError("could not read a frame for the cover")
    return float(m.group(1))


def first_frame_luma(video):
    return luma_at(video, 0.0)


def is_black(y):
    return y <= BLACK_Y


def pick(video, override=None):
    """Seconds of the cover frame: the script's cover_at if it is not black, else the first good try."""
    tries = ([float(override)] if override is not None else []) + list(TRY_AT)
    for t in tries:
        try:
            if not is_black(luma_at(video, t)):
                return t
        except PipelineError:
            continue
    raise PipelineError("no cover frame found: the opening seconds are black")


def save(video, t, dest):
    dest = Path(dest)
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i",
                        str(video), "-frames:v", "1", "-q:v", "2", str(dest)], capture_output=True, text=True)
    if p.returncode or not dest.exists():
        raise PipelineError("could not save the cover frame")
    return dest


def make(video, dest, override=None):
    """(seconds, path) of the cover for this video."""
    t = pick(video, override)
    return t, save(video, t, dest)
