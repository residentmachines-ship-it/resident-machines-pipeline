"""music.py ITEM [--local DIR]

Picks one cleared track from Drive MediaCEO/shared/music_cleared/ (listed in sources.csv) and
downloads it to work/ITEM/music/. Writes work/ITEM/music.json:
  {"youtube": track|null, "meta": track|null, "meta_same_as_youtube": bool}

Rules (manual Section 7 + the music step of the setup checklist):
  * Only tracks listed in sources.csv with a file present in the folder are used.
  * `use` column: short, long, or any.  `mood` matches the script's music_mood if set.
  * Facebook/Instagram versions use a track only if off_youtube_use_allowed is yes.
    Otherwise the meta version is voice-only (never risk a claim off YouTube).
  * Files in the folder that sources.csv does not list are never used.
  * A row whose notes say "check licence" is skipped until the owner clears the note.
  * attribution_text, when filled, is added to the description at publish time.
  * Script `music: none` or no sources.csv -> voice-only.
The choice is fixed per item id, so re-renders pick the same track.
--local DIR reads sources.csv and the files from a local folder (sandbox tests only).
"""
import argparse
import csv
import hashlib
import math
import re
import io
import shutil
import sys
from pathlib import Path

from pipeline.common import Drive, PipelineError, item_dir, load_item_script, log, read_json, write_json

YES = {"yes", "y", "true", "1"}


def eligible(rows, fmt, mood):
    want = "short" if fmt == "short" else "long"
    ok = [r for r in rows if (r.get("use") or "any").strip().lower() in (want, "any", "both", "")
          and (r.get("file_name") or "").strip()
          and "check licence" not in (r.get("notes") or "").lower()
          and "check license" not in (r.get("notes") or "").lower()]
    if mood:
        m = [r for r in ok if (r.get("mood") or "").strip().lower() == mood.lower()]
        if m:
            return m
    return ok


def pick(rows, item, rotate=False):
    """rotate (cartoon mix on): Shorts with neighbouring ids never get the same track, so two videos in a
    row never sound alike. Otherwise the track is fixed by a hash of the id, as before."""
    if not rows:
        return None
    rows = sorted(rows, key=lambda r: r["file_name"])
    m = re.match(r"^RM-[SL](\d+)$", item) if rotate else None
    if m and len(rows) > 1:
        n = len(rows)
        step = next(k for k in range(5, 5 + n * 2) if math.gcd(k, n) == 1)   # coprime: every track, no repeats in a row
        return rows[(int(m.group(1)) * step) % n]
    return rows[int(hashlib.sha256(item.encode()).hexdigest(), 16) % len(rows)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("item")
    ap.add_argument("--local", default="")
    a = ap.parse_args()
    d = item_dir(a.item)
    s = load_item_script(a.item)
    platforms = read_json(d / "fetch.json").get("platforms", ["youtube"])
    needs_meta = any(p in ("facebook", "instagram") for p in platforms)
    mdir = d / "music"
    mdir.mkdir(exist_ok=True)
    result = {"youtube": None, "meta": None, "meta_same_as_youtube": True}
    if str(s.get("music", "")).lower() in ("none", "false", "no"):
        write_json(d / "music.json", result)
        log(f"{a.item}: music off for this script")
        return

    if a.local:
        folder = Path(a.local)
        listing = {p.name: p for p in folder.iterdir()}
        csv_text = (folder / "sources.csv").read_text() if "sources.csv" in listing else None
        drive = None
    else:
        drive = Drive()
        fid = drive.music_folder()
        listing = {f["name"]: f for f in drive.children(fid)} if fid else {}
        csv_text = drive.read_bytes(listing["sources.csv"]["id"]).decode("utf-8-sig") if "sources.csv" in listing else None
    if not csv_text:
        write_json(d / "music.json", result)
        log(f"{a.item}: no sources.csv in music_cleared; voice-only render")
        return
    rows = [r for r in csv.DictReader(io.StringIO(csv_text)) if (r.get("file_name") or "").strip() in listing]
    cands = eligible(rows, s["format"], s.get("music_mood"))
    cfg = read_json(d / "config.json") if (d / "config.json").exists() else {}
    rot = (str(cfg.get("renderer", "")).lower() == "mixed" and s["format"] == "short"
           and (cfg.get("cartoon_scenes") is True or cfg.get("realistic_scenes") is True))
    if needs_meta:
        both = [r for r in cands if (r.get("off_youtube_use_allowed") or "").strip().lower() in YES]
        yt = pick(both, a.item, rot) or pick(cands, a.item, rot)
    else:
        yt = pick(cands, a.item, rot)
    if not yt:
        write_json(d / "music.json", result)
        log(f"{a.item}: no matching track listed; voice-only render")
        return

    def fetch(r):
        name = r["file_name"].strip()
        dest = mdir / Path(name).name
        if not dest.exists():
            if drive:
                drive.download(listing[name]["id"], dest)
            else:
                shutil.copy(listing[name], dest)
        return {"file": str(dest.relative_to(d)), "title": r.get("track_title", ""), "artist": r.get("artist", ""),
                "licence": r.get("licence_type", ""), "attribution": (r.get("attribution_text") or "").strip()}

    result["youtube"] = fetch(yt)
    if needs_meta:
        if (yt.get("off_youtube_use_allowed") or "").strip().lower() in YES:
            result["meta"] = result["youtube"]
        else:
            result["meta_same_as_youtube"] = False  # meta version renders voice-only
    write_json(d / "music.json", result)
    log(f"{a.item}: music picked, meta version {'same track' if result['meta'] else 'voice-only' if needs_meta else 'not needed'}")


if __name__ == "__main__":
    try:
        main()
    except PipelineError as e:
        print("music failed:", e)
        sys.exit(1)
