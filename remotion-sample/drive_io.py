"""drive_io.py get LIVE_PATH | put FILE... - Remotion sample only (branch remotion-sample).

get: downloads the live RM-S001 render from Drive MediaCEO/<channel>/previews/RM-S001/youtube.mp4.
put: uploads files to a NEW folder MediaCEO/<channel>/previews/remotion-sample/ (a re-run replaces the files in that one
     folder; the real previews and the calendar are never touched). Prints names and counts only.
"""
import sys

from pipeline.common import Drive, PipelineError, load_config, log


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("get", "put"):
        raise PipelineError("usage: drive_io.py get LIVE_PATH | put FILE...")
    drive = Drive()
    cfg = load_config(drive)
    previews = drive.child(drive.channel_folder(cfg), "previews", folders_only=True)
    if not previews:
        raise PipelineError("previews folder not found")
    if sys.argv[1] == "get":
        item = drive.child(previews["id"], "RM-S001", folders_only=True)
        live = item and drive.child(item["id"], "youtube.mp4")
        if not live:
            raise PipelineError("previews/RM-S001/youtube.mp4 not found")
        drive.download(live["id"], sys.argv[2])
        log("remotion sample: live RM-S001 downloaded")
        return
    folder = drive.ensure_folder(previews["id"], "remotion-sample")
    for old in drive.children(folder):  # only this sample folder, so a re-run replaces its files
        drive.trash(old["id"])
    mime = {".mp4": "video/mp4", ".json": "application/json", ".jpg": "image/jpeg"}
    for p in sys.argv[2:]:
        drive.upload(p, folder, mime=mime.get(p[p.rfind("."):]))
    log(f"remotion sample: {len(sys.argv) - 2} files uploaded to previews/remotion-sample")


if __name__ == "__main__":
    try:
        main()
    except PipelineError as e:
        print("drive_io failed:", e)
        sys.exit(1)
