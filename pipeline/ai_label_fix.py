"""ai_label_fix.py [--dry-run] - turns the YouTube AI label on for videos already uploaded.

Owner decision, 19 Dec 2026: the AI label goes on every video. The launch batch (approved 17 Dec) was
uploaded with it off. publish.py now adds it to every new upload; this one-off fixes the ones already on
YouTube (public or scheduled).

For every calendar row with a yt_post_id it reads the video's status and, when containsSyntheticMedia is
not true, sends videos.update(part=status) with the status copied unchanged (privacy, scheduled publish
time, licence, embedding, public stats, made-for-kids) and only containsSyntheticMedia set to true.
YouTube replaces the whole status part on update, which is why every field is copied back.

Facebook and Instagram have no call to add the label to a post that is already live: the owner does those
in the apps (Edit post). This script never touches them.

Needs a token with the youtube.force-ssl scope (YT_PLAYLIST_REFRESH_TOKEN, as for playlists.py).
--dry-run (default for manual runs) reads everything and changes nothing. Logs show IDs only.
"""
import argparse
import os
import sys

from pipeline.common import Calendar, Drive, PipelineError, check_id, load_config, log, paused

# Fields videos.update accepts in the status part; anything else (uploadStatus, madeForKids, ...) is read-only.
WRITABLE = ("privacyStatus", "publishAt", "license", "embeddable", "publicStatsViewable",
            "selfDeclaredMadeForKids", "containsSyntheticMedia")


def rows_on_youtube(rows):
    """(item, video_id) for calendar rows that have a YouTube post. TEST- items are skipped."""
    out = []
    for r in rows:
        item, vid = str(r.get("id") or "").strip(), str(r.get("yt_post_id") or "").strip()
        if not item or not vid or item.startswith("TEST-"):
            continue
        try:
            check_id(item)
        except PipelineError:
            continue
        out.append((item, vid))
    return out


def new_status(current):
    """The status body to send, or None when the label is already on.

    Copies every writable field as it is now; a scheduled video keeps privacyStatus private and its
    publishAt, so its publish time does not move.
    """
    if current.get("containsSyntheticMedia") is True:
        return None
    body = {k: current[k] for k in WRITABLE if k in current}
    if body.get("privacyStatus") != "private":
        body.pop("publishAt", None)          # only allowed on private (scheduled) videos
    if "selfDeclaredMadeForKids" not in body:
        body["selfDeclaredMadeForKids"] = bool(current.get("madeForKids", False))
    body["containsSyntheticMedia"] = True
    return body


def fix(yt_svc, pairs, dry):
    """Returns (changed, already_on, missing)."""
    changed, already, missing = [], [], []
    ids = [v for _, v in pairs]
    status = {}
    for i in range(0, len(ids), 50):
        resp = yt_svc.videos().list(part="status", id=",".join(ids[i:i + 50]), maxResults=50).execute()
        for v in resp.get("items", []):
            status[v["id"]] = v.get("status") or {}
    for item, vid in pairs:
        cur = status.get(vid)
        if cur is None:
            log(f"{item}: video {vid} not found on the channel; skipped")
            missing.append(item)
            continue
        body = new_status(cur)
        if body is None:
            log(f"{item}: AI label already on")
            already.append(item)
            continue
        if dry:
            log(f"{item}: DRY RUN would turn the AI label on ({cur.get('privacyStatus')})")
        else:
            yt_svc.videos().update(part="status", body={"id": vid, "status": body}).execute()
            log(f"{item}: AI label turned on ({cur.get('privacyStatus')})")
        changed.append(item)
    return changed, already, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", default=os.environ.get("DRY_RUN", "true") != "false")
    a = ap.parse_args()
    drive = Drive()
    if paused(load_config(drive)):
        log("pipeline paused: nothing done")
        return 0
    from pipeline.playlists import YouTube    # same token and scope check as playlists
    yt = YouTube.connect()
    pairs = rows_on_youtube(Calendar().rows)
    log(f"ai_label_fix: {len(pairs)} video(s), {'DRY RUN, nothing will change' if a.dry_run else 'LIVE'}")
    changed, already, missing = fix(yt.svc, pairs, a.dry_run)
    log(f"done: {len(changed)} {'to change' if a.dry_run else 'changed'}, {len(already)} already on, "
        f"{len(missing)} not found")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PipelineError as e:
        print("ai_label_fix stopped:", e)
        sys.exit(1)
    except Exception as e:  # googleapiclient HttpError: reason only, never a body
        if type(e).__name__ != "HttpError":
            raise
        from pipeline.playlists import _http_reason
        print("ai_label_fix stopped: YouTube error", _http_reason(e))
        sys.exit(1)
