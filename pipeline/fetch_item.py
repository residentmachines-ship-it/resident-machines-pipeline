"""fetch_item.py ITEM - copy the item's script file into work/ITEM/script.md and check it.

Real items: Drive  MediaCEO/<channel>/scripts/<ITEM>.md  (row must be COMPLIANCE_PASS).
Test items (TEST-*): examples/<ITEM>.md from this repo; Drive is not read for the script.
Also saves config.yaml as work/ITEM/config.json for later steps.
"""
import os
import shutil
import sys

from pipeline.common import (EXAMPLES, Calendar, Drive, PipelineError, check_id, is_test, item_dir,
                             load_config, load_script, log, paused, platforms_of, write_json)

DEFAULT_PLATFORMS = {"short": "youtube,facebook,instagram", "long_video": "youtube"}


def main(item):
    check_id(item)
    d = item_dir(item)
    local_cfg = os.environ.get("LOCAL_CONFIG", "")
    if local_cfg and is_test(item):  # sandbox tests only: no Drive at all
        import yaml
        drive, cfg = None, yaml.safe_load(open(local_cfg))
    else:
        drive = Drive()
        cfg = load_config(drive)
    if paused(cfg):
        raise PipelineError("pipeline paused")
    if is_test(item):
        src = EXAMPLES / f"{item}.md"
        if not src.exists():
            raise PipelineError("no example script for this test id")
        shutil.copy(src, d / "script.md")
        meta = {"source": "examples", "modifiedTime": ""}
        platforms = None
    else:
        row = Calendar().get(item)
        if not row or row.get("status") != "COMPLIANCE_PASS":
            raise PipelineError("calendar row is not COMPLIANCE_PASS")
        scripts = drive.child(drive.channel_folder(cfg), "scripts", folders_only=True)
        if not scripts:
            raise PipelineError("scripts folder not found in channel folder")
        f = drive.child(scripts["id"], f"{item}.md")
        if not f:
            raise PipelineError("script file not found in scripts folder")
        drive.download(f["id"], d / "script.md")
        meta = {"source": "drive", "file_id": f["id"], "modifiedTime": f.get("modifiedTime", "")}
        platforms = row.get("platforms") or None
    s = load_script(d / "script.md")
    meta["platforms"] = platforms_of(platforms or s.get("platforms") or DEFAULT_PLATFORMS[s["format"]])
    if str(s["id"]) != item:
        raise PipelineError("script id does not match the item id")
    write_json(d / "config.json", cfg)
    write_json(d / "fetch.json", meta)
    log(f"{item}: script ok, format={s['format']}, scenes={len(s['scenes'])}")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except PipelineError as e:
        print("fetch failed:", e)
        sys.exit(1)
