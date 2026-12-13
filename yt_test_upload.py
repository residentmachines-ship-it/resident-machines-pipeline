"""yt_test_upload.py ITEM - one PRIVATE YouTube upload of a TEST- item's Drive preview (manual Section 2A step 5).

Proves the YouTube publishing path before launch. It:
  * only accepts TEST- items, and stops if the pipeline is paused;
  * reads previews/<ITEM>/youtube.mp4 and metadata.json from Drive and checks they belong together;
  * uploads ONCE as private: no publishAt, so it can never go public by itself, and no subscriber
    notification; made for kids false, AI disclosure, language and category from metadata.json;
  * reads the video back from YouTube and fails if visibility, audience, language or category differ;
  * writes test_upload.json into the same Drive preview folder, so a second run refuses to upload again.
Never touches the calendar, Facebook or Instagram. Deleting the test video is done by hand in YouTube Studio.
"""
import argparse
import json
import os
import sys

from pipeline.common import WORK, Drive, PipelineError, check_id, is_test, iso, load_config, log, now_utc, paused, sha256_file

TITLE_PREFIX = "TEST - "
SHORT_MAX_SECONDS = 180


def find_preview(drive, cfg, item):
    previews = drive.child(drive.channel_folder(cfg), "previews", folders_only=True)
    if not previews:
        raise PipelineError("no previews folder in Drive; run the render first")
    folder = drive.child(previews["id"], item, folders_only=True)
    if not folder:
        raise PipelineError(f"no preview folder for {item} in Drive; run the render in Test mode first")
    files = {f["name"]: f for f in drive.children(folder["id"])}
    for need in ("youtube.mp4", "metadata.json"):
        if need not in files:
            raise PipelineError(f"{need} missing from the {item} preview folder")
    return folder["id"], files


def build_body(meta, item):
    y = meta["youtube"]
    return {
        "snippet": {"title": (TITLE_PREFIX + y["title"])[:100], "description": y["description"], "tags": y["tags"],
                    "categoryId": str(y["categoryId"]), "defaultLanguage": y["defaultLanguage"],
                    "defaultAudioLanguage": y["defaultAudioLanguage"]},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": bool(y["containsSyntheticMedia"]),
                   "embeddable": True, "license": "youtube"},
    }


def compare(body, got):
    """Returns a list of (setting, wanted, got, ok). containsSyntheticMedia is not returned by videos.list."""
    s, st = got.get("snippet", {}), got.get("status", {})
    wanted = body["snippet"]
    rows = [
        ("visibility", "private", st.get("privacyStatus")),
        ("scheduled publish time", "none", st.get("publishAt") or "none"),
        ("made for kids (your setting)", False, st.get("selfDeclaredMadeForKids")),
        ("made for kids (YouTube's view)", False, st.get("madeForKids")),
        ("category", wanted["categoryId"], s.get("categoryId")),
        ("default language", wanted["defaultLanguage"], s.get("defaultLanguage")),
        ("audio language", wanted["defaultAudioLanguage"], s.get("defaultAudioLanguage")),
    ]
    out = []
    for name, want, have in rows:
        # owner-only field may be absent; YouTube's own madeForKids appears only after processing finishes
        ok = have == want or (name.startswith("made for kids") and have is None)
        out.append((name, want, have, ok))
    return out


def youtube_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    try:
        c = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"], client_id=os.environ["YT_CLIENT_ID"],
                        client_secret=os.environ["YT_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token")
    except KeyError as e:
        raise PipelineError(f"missing secret {e.args[0]}") from None
    return build("youtube", "v3", credentials=c, cache_discovery=False)


def upload(svc, body, path):
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    media = MediaFileUpload(str(path), mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    req = svc.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=False)
    resp = None
    try:
        while resp is None:
            _, resp = req.next_chunk()
    except HttpError as e:
        raise PipelineError(f"YouTube upload error {getattr(e.resp, 'status', '?')}") from None
    return resp


def main(argv=None, drive=None, svc=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("item")
    a = ap.parse_args(argv)
    item = check_id(a.item.strip())
    if not is_test(item):
        raise PipelineError("only TEST- items can use the private test upload")
    drive = drive or Drive()
    cfg = load_config(drive)
    if paused(cfg):
        raise PipelineError("pipeline paused: nothing uploaded")
    folder, files = find_preview(drive, cfg, item)
    if "test_upload.json" in files:
        raise PipelineError(f"{item} was already test-uploaded once (test_upload.json is in its preview folder); "
                            "delete that video in YouTube Studio and render again before another test")
    meta = json.loads(drive.read_bytes(files["metadata.json"]["id"]))
    if meta.get("id") != item:
        raise PipelineError("metadata.json belongs to another item")
    d = WORK / "test_upload" / item
    d.mkdir(parents=True, exist_ok=True)
    video = drive.download(files["youtube.mp4"]["id"], d / "youtube.mp4")
    if sha256_file(video) != meta["files"]["youtube"]["sha256"]:
        raise PipelineError("youtube.mp4 does not match its metadata.json; render again")
    if meta.get("format") == "short":
        dur = (meta.get("qc", {}).get("files") or [{}])[0].get("duration") or 0
        if dur > SHORT_MAX_SECONDS:
            raise PipelineError("too long for a Short")
    body = build_body(meta, item)
    if body["status"]["privacyStatus"] != "private" or "publishAt" in body["status"]:
        raise PipelineError("refusing: the test upload must be private with no publish time")

    if paused(load_config(drive)):  # kill switch again right before the upload
        raise PipelineError("pipeline paused: nothing uploaded")
    svc = svc or youtube_service()
    log(f"{item}: uploading to YouTube as PRIVATE (no publish time, no subscriber notification)")
    resp = upload(svc, body, video)
    vid = resp["id"]
    record = {"item": item, "video_id": vid, "uploaded_at": iso(now_utc()),
              "run_id": os.environ.get("GITHUB_RUN_ID", ""),
              "ai_disclosure_sent": body["status"]["containsSyntheticMedia"],
              "ai_disclosure_in_upload_reply": resp.get("status", {}).get("containsSyntheticMedia")}
    rec_path = d / "test_upload.json"
    rec_path.write_text(json.dumps(record, indent=2))
    drive.upload(rec_path, folder, mime="application/json")  # marker first, so nothing uploads twice
    log(f"{item}: uploaded, video ID {vid}")
    log(f"{item}: open https://studio.youtube.com/video/{vid}/edit to check it, then delete it there")

    got = svc.videos().list(part="snippet,status", id=vid).execute().get("items") or []
    if not got:
        raise PipelineError("YouTube did not return the uploaded video when read back")
    rows = compare(body, got[0])
    log("check                           wanted        on YouTube")
    for name, want, have, ok in rows:
        log(f"{'OK ' if ok else 'BAD'} {name:<28} {str(want):<13} {have}")
    log(f"AI disclosure sent: {record['ai_disclosure_sent']} "
        f"(upload reply: {record['ai_disclosure_in_upload_reply']}); check it in YouTube Studio")
    if not all(ok for *_, ok in rows):
        raise PipelineError("some settings on YouTube differ from what was sent; see the BAD lines")
    log(f"{item}: all readable settings match")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PipelineError as e:
        print("test upload stopped:", e)
        sys.exit(1)
