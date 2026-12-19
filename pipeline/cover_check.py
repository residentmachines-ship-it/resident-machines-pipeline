"""cover_check.py [--fix ITEM,ITEM] - checks the cover of every posted video on all three platforms.

Run by hand through the cover-check workflow. For each calendar row with a post ID it downloads the
cover each platform shows (Instagram thumbnail_url, Facebook preferred thumbnail, YouTube's
thumbnail) and prints its brightness, so a black cover is visible in the log. Without --fix it only
reads: it changes nothing on any platform and never writes to the calendar.

--fix (only for the items listed, and only when the owner said yes):
  * Facebook: sets the Reel's preferred thumbnail to the cover frame picked by cover.py;
  * YouTube long videos: sets the approved thumbnail.jpg again (it failed once with 403);
  * Instagram: the API cannot change a published Reel's cover, so the log says to change it in the app.
"""
import argparse
import sys
import tempfile
from pathlib import Path

import requests

from pipeline import cover, meta_api, publish
from pipeline.common import Calendar, Drive, PipelineError, check_id, load_config, log, paused


def luma_of_url(url, dest):
    try:
        r = requests.get(url, timeout=60)
        if r.status_code != 200 or not r.content:
            return None
        Path(dest).write_bytes(r.content)
        return cover.luma_at(dest, 0.0)
    except (requests.RequestException, PipelineError, OSError):
        return None


def verdict(y):
    if y is None:
        return "could not read the cover"
    return f"BLACK cover (luma {y:.0f})" if cover.is_black(y) else f"picture (luma {y:.0f})"


def ig_cover(mid, tmp):
    j = meta_api.get(mid, fields="media_type,media_product_type,thumbnail_url,permalink")
    url = j.get("thumbnail_url")
    return luma_of_url(url, tmp / f"ig_{mid}.jpg") if url else None


def fb_cover(vid, tmp):
    j = meta_api.get(vid, fields="picture,thumbnails{uri,is_preferred}")
    thumbs = (j.get("thumbnails") or {}).get("data") or []
    pref = [t for t in thumbs if t.get("is_preferred")] or thumbs
    url = (pref[0].get("uri") if pref else None) or j.get("picture")
    return luma_of_url(url, tmp / f"fb_{vid}.jpg") if url else None


def yt_cover(svc, vid, tmp):
    items = svc.videos().list(part="snippet", id=vid).execute().get("items") or []
    if not items:
        return None
    th = items[0]["snippet"].get("thumbnails") or {}
    best = th.get("maxres") or th.get("high") or th.get("default")
    return luma_of_url(best["url"], tmp / f"yt_{vid}.jpg") if best else None


def check(rows, svc, tmp):
    for row in rows:
        item = row["id"]
        for name, pid, fn in (("instagram", row.get("ig_post_id"), lambda p: ig_cover(p, tmp)),
                              ("facebook", row.get("fb_post_id"), lambda p: fb_cover(p, tmp)),
                              ("youtube", row.get("yt_post_id"), lambda p: yt_cover(svc, p, tmp) if svc else None)):
            if not pid:
                continue
            try:
                log(f"{item}: {name}: {verdict(fn(pid))}")
            except PipelineError as e:
                log(f"{item}: {name}: could not read ({e})")


def fix(drive, rows, svc, items):
    for row in rows:
        item = row["id"]
        if item not in items:
            continue
        meta, files = publish.fetch_files(drive, row, item)
        if row.get("fb_post_id") and files.get("cover"):
            publish.set_facebook_cover(row["fb_post_id"], files["cover"], tries=2, every=10)
        if meta.get("format") == "long_video" and row.get("yt_post_id") and files.get("thumbnail") and svc:
            from googleapiclient.errors import HttpError
            from googleapiclient.http import MediaFileUpload
            try:
                svc.thumbnails().set(videoId=row["yt_post_id"], media_body=MediaFileUpload(
                    str(files["thumbnail"]), mimetype="image/jpeg")).execute()
                log(f"{item}: youtube thumbnail set")
            except HttpError as e:
                log(f"{item}: youtube thumbnail not set (error {getattr(e.resp, 'status', '?')})")
        if row.get("ig_post_id"):
            t = meta.get("meta", {}).get("_cover_ms")
            at = f" at {t / 1000:.1f}s" if t is not None else ""
            log(f"{item}: instagram: the API cannot change a posted Reel's cover; change it in the Instagram "
                f"app (Reel > ... > Edit > Edit cover), picking the frame{at}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fix", default="", help="comma-separated items whose covers to fix")
    a = ap.parse_args()
    items = {check_id(i.strip()) for i in a.fix.split(",") if i.strip()}
    drive = Drive()
    cfg = load_config(drive)
    if paused(cfg):
        raise SystemExit("pipeline paused: nothing checked")
    rows = [r for r in Calendar().rows if any(r.get(k) for k in ("yt_post_id", "fb_post_id", "ig_post_id"))]
    try:
        svc = publish.youtube_service()
    except PipelineError as e:
        log(f"youtube not checked ({e})")
        svc = None
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        log(f"cover check: {len(rows)} posted item(s){', fixing ' + ','.join(sorted(items)) if items else ', read only'}")
        if items:
            fix(drive, rows, svc, items)
        check(rows, svc, tmp)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PipelineError as e:
        print("cover check stopped:", e)
        sys.exit(1)
