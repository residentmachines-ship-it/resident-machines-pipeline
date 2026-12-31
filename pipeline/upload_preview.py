"""upload_preview.py ITEM [--dry-run] - puts the render where Gate 3 reviews it.

Drive: MediaCEO/<channel>/previews/<ITEM>/  (old files there go to Drive's trash first)
  youtube.mp4, meta.mp4 (only if it differs), thumbnail.jpg (long videos), review_sheet.jpg, captions.srt,
  qc.json, voice_report.json (owner's recording only), metadata.json (exact title, description, tags, captions and AI disclosure to be posted).
Calendar (real items only): status RENDERED plus the Drive file IDs, rendered_at, render_run_id,
last_changed_at. Test items (TEST-*) go to Drive only and never touch the calendar.
Never uploads anything to YouTube, Facebook or Instagram and never as an Actions artifact.
"""
import argparse
import os
import sys

from pipeline import metadata
from pipeline.common import (Calendar, Drive, PipelineError, is_test, item_dir, iso, load_item_script, log,
                             now_utc, read_json, sha256_file, timeline, write_json)

MIME = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".srt": "application/x-subrip", ".json": "application/json"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("item")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    item = a.item
    d = item_dir(item)
    s = load_item_script(item)
    qc = read_json(d / "qc.json")
    if not qc.get("passed"):
        raise PipelineError("QC did not pass")
    asm = read_json(d / "assemble.json")
    music = read_json(d / "music.json") if (d / "music.json").exists() else {}
    fetch = read_json(d / "fetch.json")
    cfg = read_json(d / "config.json")
    cal = row = None
    if not is_test(item) and not a.dry_run:
        cal = Calendar()
        row = cal.get(item)
        if not row or row.get("status") != "COMPLIANCE_PASS":
            raise PipelineError("calendar row changed during the render; not updating it")
    chapter_lines = []
    if (d / "tts.json").exists():
        segs, total = timeline(s, read_json(d / "tts.json"))
        chapter_lines, warn = metadata.chapters(s, segs, total)
        if warn:
            log("chapters: " + warn)
    meta = metadata.build(s, music, fetch["platforms"], row, cfg, chapter_lines)
    files = {"youtube": d / "out" / asm["files"]["youtube"]}
    if "meta" in asm["files"]:
        files["meta"] = d / "out" / asm["files"]["meta"]
    meta["files"] = {k: {"name": p.name, "sha256": sha256_file(p)} for k, p in files.items()}
    meta["script"] = {"source": fetch.get("source"), "file_id": fetch.get("file_id", ""),
                      "modifiedTime": fetch.get("modifiedTime", ""), "sha256": sha256_file(d / "script.md")}
    meta["rendered_at"] = iso(now_utc())
    meta["render_run_id"] = os.environ.get("GITHUB_RUN_ID", "")
    meta["qc"] = {"passed": True, "files": [{k: f[k] for k in ("file", "duration", "lufs", "true_peak")}
                                             for f in qc["files"]]}
    if (d / "thumbnail.jpg").exists():
        meta["thumbnail"] = {"name": "thumbnail.jpg", "sha256": sha256_file(d / "thumbnail.jpg")}
    write_json(d / "metadata.json", meta)

    uploads = [files["youtube"]]
    if "meta" in files and files["meta"] != files["youtube"]:
        uploads.append(files["meta"])
    for extra in ("thumbnail.jpg", "label_check.jpg", "review_sheet.jpg", "captions.srt", "qc.json", "voice_report.json",
                  "metadata.json", "check_small.mp4", "frames_sheet.jpg"):
        if (d / extra).exists():
            uploads.append(d / extra)
    if a.dry_run:
        log(f"{item}: dry run, would upload {len(uploads)} files: " + ", ".join(p.name for p in uploads))
        return

    drive = Drive()
    previews = drive.ensure_folder(drive.channel_folder(cfg), "previews")
    folder = drive.ensure_folder(previews, item)
    for old in drive.children(folder):
        drive.trash(old["id"])
    ids = {}
    for p in uploads:
        ids[p.name] = drive.upload(p, folder, mime=MIME.get(p.suffix))
    log(f"{item}: preview uploaded to Drive ({len(ids)} files)")
    if is_test(item):
        log(f"{item}: test item, calendar not touched")
        return
    cal.reload()
    row = cal.get(item)
    if not row or row.get("status") != "COMPLIANCE_PASS":
        raise PipelineError("calendar row changed during the upload; not updating it")
    now = iso(now_utc())
    cal.update(item, {
        "status": "RENDERED",
        "ai_disclosure": "yes" if meta["youtube"]["containsSyntheticMedia"] else "no",
        "preview_folder_id": folder,
        "preview_youtube_file_id": ids[files["youtube"].name],
        "preview_meta_file_id": ids.get(files["meta"].name, "") if "meta" in files else "",
        "thumbnail_file_id": ids.get("thumbnail.jpg", ""),
        "metadata_file_id": ids["metadata.json"],
        "rendered_at": now,
        "render_run_id": os.environ.get("GITHUB_RUN_ID", ""),
        "last_changed_at": now,
        "fail_reason": "",
    })
    cal.log("render", item, "RENDERED")
    log(f"{item}: calendar set to RENDERED, waiting for Gate 3")


if __name__ == "__main__":
    try:
        main()
    except PipelineError as e:
        print("upload_preview failed:", e)
        sys.exit(1)
