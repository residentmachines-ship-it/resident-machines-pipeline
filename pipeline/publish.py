"""publish.py [--dry-run] - posts APPROVED rows that are due (manual Sections 4, 9 and 10).

For each row guard.py lists, and again before EVERY platform:
  * kill switch: config.yaml pipeline_status must be RUNNING and the PIPELINE_STATUS variable not PAUSED;
  * the row must still be APPROVED with gate3_approved_at later than last_changed_at;
  * the script and preview files must not have changed after Gate 3 (Drive modifiedTime and sha256);
  * the approved description and caption must carry the safety line (required on every video);
  * the platform must have no post ID and no UPLOADING/FAILED/SCHEDULED/PUBLISHED status.
Never post twice: <p>_status is set to UPLOADING before an upload starts and the post ID is written the
moment the platform returns it. A failed or interrupted upload stays FAILED until a human checks the
platform. Publishing is never retried automatically.

YouTube:   private upload with publishAt = slot (category, language en, made_for_kids false,
           containsSyntheticMedia true), thumbnail for long videos.
AI label:  always on, on all three platforms (owner decision, 19 Dec 2026), also for videos approved
           earlier with the label off. Only the label is added; the approved video, title, description
           and caption are posted exactly as approved.
Facebook:  Reels API, published AT the slot, like Instagram (no Facebook scheduling: scheduled Reels sat
           at SCHEDULED with no plays, Dec 2026). It runs only when the slot is at most 60 minutes away,
           uploads first, waits for the slot, then publishes. Right after, the Reel's real state is read
           back from Facebook (fb_check.py) and written to fb_status: PUBLISHED only when Facebook says it
           is live; PROCESSING, SCHEDULED, NOT_LIVE or ERROR otherwise, with Facebook's answer in run_log.
           Instagram goes first and Facebook straight after, so both land within a few minutes of the slot.
Instagram: Reels, resumable upload, published at the slot (the API has no scheduling), so it only
           runs when the slot is at most 60 minutes away and waits for it. If the account cannot use
           resumable uploads, the video goes briefly to a public GitHub release asset (deleted
           afterwards by cleanup_release_assets.py).
Covers:    the cover frame is picked from the approved Meta video (cover.py: the first frame from 1 s on that
           is not black). Instagram gets it as thumb_offset; Facebook gets it as the Reel's preferred
           thumbnail after the upload (best effort: the Reel is posted even if the thumbnail call fails).
           YouTube Shorts keep YouTube's own frame pick; long videos keep their approved thumbnail.
--dry-run (default for manual runs) reads everything, checks everything and writes nothing.
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

from pipeline import cover, fb_check, meta_api, metadata
from pipeline.common import (PLATFORM_KEYS, UTC, WORK, Calendar, Drive, PipelineError, check_id, iso, load_config,
                             log, now_utc, parse_time, paused, platforms_of, sha256_file)
from pipeline.guard import IG_LATE_GRACE, approval_ok, platform_done_or_blocked

IG_MAX_WAIT = dt.timedelta(minutes=60)
FB_MAX_WAIT = IG_MAX_WAIT       # Facebook is published at the slot too
FB_LATE_GRACE = IG_LATE_GRACE   # a Reel more than 30 minutes late waits for a human
PLATFORM_ORDER = {"youtube": 0, "instagram": 1, "facebook": 2}
DEFAULT_DAILY_CAPS = {"youtube": 6, "facebook": 25, "instagram": 25}


class Skip(Exception):
    """Not an error: this platform or row is left for a later run or a human."""


# ---------------------------------------------------------------- checks

def kill_switch(drive):
    cfg = load_config(drive)
    if paused(cfg):
        raise SystemExit("pipeline paused: stopping before any upload")
    return cfg


def posted_last_24h(cal, platform, now):
    k = PLATFORM_KEYS[platform]
    n = 0
    for r in cal.rows:
        try:
            t = parse_time(r.get(f"{k}_posted_at"))
        except (ValueError, PipelineError):
            continue
        if t and now - t < dt.timedelta(hours=24):
            n += 1
    return n


def unchanged_since_approval(drive, row, meta, files):
    approved = parse_time(row["gate3_approved_at"])
    ids = [row.get("metadata_file_id"), row.get("preview_youtube_file_id"), row.get("preview_meta_file_id"),
           row.get("thumbnail_file_id"), (meta.get("script") or {}).get("file_id")]
    for fid in [i for i in ids if i]:
        m = drive.meta(fid)
        if parse_time(m["modifiedTime"]) > approved:
            raise PipelineError("a script or preview file changed after Gate 3")
    for role, info in meta["files"].items():
        if sha256_file(files[role]) != info["sha256"]:
            raise PipelineError("preview file does not match the approved render")
    if files.get("thumbnail") and sha256_file(files["thumbnail"]) != (meta.get("thumbnail") or {}).get("sha256"):
        raise PipelineError("thumbnail does not match the approved render")


# ---------------------------------------------------------------- YouTube

def youtube_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    try:
        c = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"], client_id=os.environ["YT_CLIENT_ID"],
                        client_secret=os.environ["YT_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token")
    except KeyError as e:
        raise PipelineError(f"missing secret {e.args[0]}") from None
    return build("youtube", "v3", credentials=c, cache_discovery=False)


def post_youtube(meta, files, slot, now):
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    y = meta["youtube"]
    publish_at = max(slot, now + dt.timedelta(minutes=10))
    body = {
        "snippet": {"title": y["title"], "description": y["description"], "tags": y["tags"],
                    "categoryId": y["categoryId"], "defaultLanguage": y["defaultLanguage"],
                    "defaultAudioLanguage": y["defaultAudioLanguage"]},
        "status": {"privacyStatus": "private", "publishAt": iso(publish_at),
                   "selfDeclaredMadeForKids": False, "containsSyntheticMedia": bool(y["containsSyntheticMedia"]),
                   "embeddable": True, "license": "youtube"},
    }
    svc = youtube_service()
    media = MediaFileUpload(str(files["youtube"]), mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    req = svc.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=True)
    resp = None
    try:
        while resp is None:
            _, resp = req.next_chunk()
    except HttpError as e:
        raise PipelineError(f"YouTube upload error {getattr(e.resp, 'status', '?')}") from None
    vid = resp["id"]
    thumb_ok = None
    if files.get("thumbnail"):
        try:
            svc.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(files["thumbnail"]),
                                                                         mimetype="image/jpeg")).execute()
            thumb_ok = True
        except HttpError as e:
            thumb_ok = False  # video is up; the thumbnail can be set by hand (often needs a verified channel)
            log(f"YouTube thumbnail not set (error {getattr(e.resp, 'status', '?')})")
    return vid, thumb_ok, publish_at


# ---------------------------------------------------------------- Facebook Reels

def facebook_window(slot, now):
    """Skip when the slot is more than 60 minutes away; fail when it was missed by more than 30."""
    if slot - now > FB_MAX_WAIT:
        raise Skip("Facebook slot more than 60 minutes away; a later run posts it")
    if now - slot > FB_LATE_GRACE:
        raise PipelineError("Facebook slot missed by more than 30 minutes")


def post_facebook(meta, files, slot, page_id, dry=False):
    """Uploads the Reel, waits for the slot, publishes it. Returns the video id."""
    facebook_window(slot, now_utc())
    if dry:
        return None
    m = meta["meta"]
    start = meta_api.post(f"{page_id}/video_reels", upload_phase="start")
    vid = start["video_id"]
    meta_api.upload_binary(start.get("upload_url") or f"https://rupload.facebook.com/video-upload/{meta_api.VERSION}/{vid}",
                           files["meta"])
    finish = {"upload_phase": "finish", "video_id": vid, "description": m["caption"], "title": m["title"],
              "video_state": "PUBLISHED"}
    if m.get("is_ai_generated"):
        finish["is_ai_generated"] = "true"
    wait_s = (slot - now_utc()).total_seconds()
    if wait_s > 0:
        log(f"Facebook: waiting {int(wait_s)}s for the slot")
        time.sleep(wait_s)
    r = meta_api.post(f"{page_id}/video_reels", **finish)
    if not r.get("success", True):
        raise PipelineError("Facebook did not accept the Reel")
    if files.get("cover"):
        set_facebook_cover(vid, files["cover"])
    return vid


def set_facebook_cover(vid, jpg, tries=6, every=20):
    """Preferred thumbnail for a Facebook video. Facebook may still be processing the upload, so it is
    tried a few times; a failure is logged and never fails the post (the video is already up)."""
    last = None
    for n in range(tries):
        try:
            meta_api.post_file(f"{vid}/thumbnails", "source", jpg, is_preferred="true")
            log(f"Facebook cover set for video {vid}")
            return True
        except PipelineError as e:
            last = e
            if n + 1 < tries:
                time.sleep(every)
    log(f"Facebook cover not set for video {vid} ({last}); set it by hand in Meta Business Suite")
    return False


def with_cover(params, m):
    """Instagram thumb_offset (ms) for the picked cover frame; without it Instagram uses frame 0."""
    if m.get("_cover_ms") is not None:
        params["thumb_offset"] = str(int(m["_cover_ms"]))
    return params


# ---------------------------------------------------------------- Instagram Reels

def ig_container_resumable(ig_user, m, path):
    params = with_cover({"media_type": "REELS", "upload_type": "resumable", "caption": m["caption"],
                         "share_to_feed": "true"}, m)
    if m.get("is_ai_generated"):
        params["is_ai_generated"] = "true"
    c = meta_api.post(f"{ig_user}/media", **params)
    meta_api.upload_binary(c["uri"], path)
    return c["id"]


def ig_container_from_release(ig_user, m, path, item):
    """Fallback for accounts without resumable uploads: a short-lived public release asset."""
    import requests
    repo, gh = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
    if not repo or not gh:
        raise PipelineError("resumable upload refused and no GitHub token for the fallback")
    h = {"Authorization": f"Bearer {gh}", "Accept": "application/vnd.github+json"}
    tag = f"ig-tmp-{item}-{os.environ.get('GITHUB_RUN_ID', int(time.time()))}"
    r = requests.post(f"https://api.github.com/repos/{repo}/releases", headers=h, timeout=60,
                      json={"tag_name": tag, "name": tag, "body": "Temporary upload, deleted automatically.",
                            "prerelease": True})
    if r.status_code >= 300:
        raise PipelineError(f"could not create temporary release ({r.status_code})")
    up = r.json()["upload_url"].split("{")[0]
    with open(path, "rb") as f:
        a = requests.post(up, params={"name": "reel.mp4"}, data=f, timeout=1800,
                          headers={**h, "Content-Type": "video/mp4"})
    if a.status_code >= 300:
        raise PipelineError(f"could not upload temporary asset ({a.status_code})")
    params = with_cover({"media_type": "REELS", "video_url": a.json()["browser_download_url"],
                         "caption": m["caption"], "share_to_feed": "true"}, m)
    if m.get("is_ai_generated"):
        params["is_ai_generated"] = "true"
    return meta_api.post(f"{ig_user}/media", **params)["id"]


def post_instagram(meta, files, slot, ig_user, item, dry):
    now = now_utc()
    if slot - now > IG_MAX_WAIT:
        raise Skip("Instagram slot more than 60 minutes away; a later run posts it")
    if now - slot > IG_LATE_GRACE:
        raise PipelineError("Instagram slot missed by more than 30 minutes")
    if dry:
        return None
    m = meta["meta"]
    try:
        cid = ig_container_resumable(ig_user, m, files["meta"])
    except meta_api.GraphError as e:
        # The container step and the upload step both end up here. A refused container (codes below) or
        # any 4xx from the upload server means this way in does not work; the video_url way often does.
        # Nothing is public yet: an unpublished container is never shown and expires by itself.
        if 400 <= e.status < 500 and e.code not in (190, 4, 17, 32, 613):
            log(f"Instagram resumable upload refused ({e}); using the release fallback")
            cid = ig_container_from_release(ig_user, m, files["meta"], item)
        else:
            raise
    meta_api.wait(lambda: meta_api.get(cid, fields="status_code").get("status_code"),
                  done=lambda s: s == "FINISHED", failed=lambda s: s in ("ERROR", "EXPIRED"), limit=1200,
                  why=lambda: meta_api.get(cid, fields="status").get("status", ""))
    wait_s = (slot - now_utc()).total_seconds()
    if wait_s > 0:
        log(f"Instagram: waiting {int(wait_s)}s for the slot")
        time.sleep(wait_s)
    return meta_api.post(f"{ig_user}/media_publish", creation_id=cid)["id"]


# ---------------------------------------------------------------- main

def with_ai_label(meta):
    """The AI label on every platform, whatever the approved metadata says (see AI label above)."""
    meta.setdefault("youtube", {})["containsSyntheticMedia"] = True
    meta.setdefault("meta", {})["is_ai_generated"] = True
    return meta


def fetch_files(drive, row, item):
    d = WORK / "publish" / item
    d.mkdir(parents=True, exist_ok=True)
    meta = json.loads(drive.read_bytes(row["metadata_file_id"]))
    if meta.get("id") != item:
        raise PipelineError("metadata.json belongs to another item")
    if not metadata.has_safety_line(meta):
        raise PipelineError("approved description or caption is missing the safety line")
    with_ai_label(meta)
    files = {"youtube": drive.download(row["preview_youtube_file_id"], d / "youtube.mp4")}
    if row.get("preview_meta_file_id") and row["preview_meta_file_id"] != row["preview_youtube_file_id"]:
        files["meta"] = drive.download(row["preview_meta_file_id"], d / "meta.mp4")
    else:
        files["meta"] = files["youtube"]
    if meta["files"].get("meta", {}).get("sha256") == meta["files"]["youtube"]["sha256"]:
        files["meta"] = files["youtube"]
    if row.get("thumbnail_file_id"):
        files["thumbnail"] = drive.download(row["thumbnail_file_id"], d / "thumbnail.jpg")
    add_cover(meta, files, d)
    return meta, files


def add_cover(meta, files, d):
    """Cover frame for Facebook and Instagram, from the approved Meta video. Never blocks a post."""
    if meta.get("format") != "short":
        return
    try:
        t, jpg = cover.make(files["meta"], d / "cover.jpg", meta.get("cover_at"))
    except (PipelineError, OSError) as e:
        log(f"{meta.get('id')}: cover not picked ({e}); platforms will use the first frame")
        return
    files["cover"] = jpg
    meta.setdefault("meta", {})["_cover_ms"] = int(round(t * 1000))
    log(f"{meta.get('id')}: cover frame at {t:.1f}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", default=os.environ.get("ROWS", "[]"))
    ap.add_argument("--dry-run", action="store_true", default=os.environ.get("DRY_RUN", "true") != "false")
    a = ap.parse_args()
    ids = [check_id(i) for i in json.loads(a.rows or "[]")]
    if not ids:
        log("nothing due")
        return 0
    drive = Drive()
    cfg = kill_switch(drive)
    ch = cfg["channel"]
    caps = {**DEFAULT_DAILY_CAPS, **(cfg.get("daily_post_caps") or {})}
    cal = Calendar()
    failures = 0
    log(f"publish: {len(ids)} row(s), {'DRY RUN, nothing will be posted' if a.dry_run else 'LIVE'}")
    for item in ids:
        if item.startswith("TEST-"):
            log(f"{item}: test items are never published")
            continue
        row = cal.reload().get(item)
        if not row or not approval_ok(row):
            log(f"{item}: no longer APPROVED or changed after Gate 3; skipped")
            continue
        try:
            meta, files = fetch_files(drive, row, item)
            unchanged_since_approval(drive, row, meta, files)
        except PipelineError as e:
            log(f"{item}: {e}; back to Gate 3")
            if not a.dry_run:
                cal.update(item, {"status": "RENDERED", "fail_reason": str(e)[:200], "last_changed_at": iso(now_utc())})
                cal.log("publish", item, "BACK_TO_GATE3", str(e))
            continue
        slot = parse_time(row["slot"]).astimezone(UTC)
        for p in sorted(platforms_of(row), key=lambda q: PLATFORM_ORDER.get(q, 9)):
            k = PLATFORM_KEYS[p]
            # every check again, right before this platform
            kill_switch(drive)
            row = cal.reload().get(item)
            if not row or not approval_ok(row) or platform_done_or_blocked(row, p):
                continue
            now = now_utc()
            if posted_last_24h(cal, p, now) >= int(caps[p]):
                log(f"{item}: {p} daily cap reached; left for a later run")
                continue
            if p == "youtube" and meta["format"] == "short" and meta["qc"]["files"][0]["duration"] > 180:
                log(f"{item}: too long for a Short; skipped")
                continue
            if a.dry_run:
                try:
                    if p == "instagram":
                        post_instagram(meta, files, slot, ch["instagram_user_id"], item, dry=True)
                    elif p == "facebook":
                        post_facebook(meta, files, slot, ch["facebook_page_id"], dry=True)
                    log(f"{item}: DRY RUN would post to {p} for slot {iso(slot)}")
                except Skip as s:
                    log(f"{item}: {p}: {s}")
                except PipelineError as e:
                    log(f"{item}: DRY RUN {p} would fail: {e}")
                continue
            if p in ("instagram", "facebook"):
                try:  # time checks first, so nothing is marked UPLOADING for a slot that is not due
                    if slot - now_utc() > IG_MAX_WAIT:
                        raise Skip(f"{p.capitalize()} slot more than 60 minutes away; a later run posts it")
                except Skip as s:
                    log(f"{item}: {s}")
                    continue
            cal.update(item, {f"{k}_status": "UPLOADING"})
            try:
                if p == "youtube":
                    vid, thumb_ok, at = post_youtube(meta, files, slot, now)
                    vals = {"yt_post_id": vid, "yt_status": "SCHEDULED", "yt_posted_at": iso(now_utc())}
                    detail = f"scheduled {iso(at)}" + ("" if thumb_ok in (None, True) else ", thumbnail not set")
                elif p == "facebook":
                    vid = post_facebook(meta, files, slot, ch["facebook_page_id"])
                    # the id is written the moment it exists (never post twice), then the real state is read back
                    cal.update(item, {"fb_post_id": vid, "fb_status": "POSTED", "fb_posted_at": iso(now_utc())})
                    state, seen = fb_check.confirm(vid)
                    vals = {"fb_status": state}
                    detail = f"posted, Facebook says {seen}"
                    if state != "PUBLISHED":
                        cal.log("publish", item, "FACEBOOK_NOT_LIVE_YET", seen)
                else:
                    mid = post_instagram(meta, files, slot, ch["instagram_user_id"], item, dry=False)
                    vals = {"ig_post_id": mid, "ig_status": "PUBLISHED", "ig_posted_at": iso(now_utc())}
                    detail = "published"
                cal.update(item, vals)
                cal.log("publish", item, f"{p.upper()}_OK", detail)
                log(f"{item}: {p} {detail}")
            except (PipelineError, Skip) as e:
                failures += 1
                cal.update(item, {f"{k}_status": "FAILED", "fail_reason": f"{p}: {str(e)[:180]}",
                                  "last_changed_at": iso(now_utc())})
                cal.log("publish", item, f"{p.upper()}_FAILED", str(e))
                log(f"{item}: {p} FAILED: {e}")
        row = cal.reload().get(item)
        wanted = platforms_of(row)
        if row and all(row.get(f"{PLATFORM_KEYS[p]}_post_id") for p in wanted):
            cal.update(item, {"status": "PUBLISHED", "published_at": iso(now_utc())})
            cal.log("publish", item, "PUBLISHED")
        elif row and any(row.get(f"{PLATFORM_KEYS[p]}_status") == "FAILED" for p in wanted):
            cal.update(item, {"status": "FAILED"})
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PipelineError as e:
        print("publish stopped:", e)
        sys.exit(1)
