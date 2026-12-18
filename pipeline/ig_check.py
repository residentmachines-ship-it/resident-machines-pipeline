"""ig_check.py ITEM_ID - tells why Instagram refuses an item's Reel, WITHOUT posting anything.

Run by hand through the ig-check workflow. For the item's approved Meta video it tries both ways in:
  1. resumable upload (what publish.py tries first), and
  2. video_url from a temporary public GitHub release asset (publish.py's fallback),
and for each prints Meta's own answer: the upload error, or the container's processing status.
It never calls media_publish, so nothing appears on Instagram; an unpublished container expires by
itself within 24 hours. It never writes to the calendar. Temporary releases are removed by
cleanup_release_assets.py in the same workflow.
"""
import sys

from pipeline import meta_api, publish
from pipeline.common import Calendar, Drive, PipelineError, check_id, load_config, log, paused


def _status(cid):
    try:
        meta_api.wait(lambda: meta_api.get(cid, fields="status_code").get("status_code"),
                      done=lambda s: s == "FINISHED", failed=lambda s: s in ("ERROR", "EXPIRED"), limit=600,
                      why=lambda: meta_api.get(cid, fields="status").get("status", ""))
        return "FINISHED (Instagram would accept this video)"
    except PipelineError as e:
        return str(e)


def main(item):
    item = check_id(item)
    drive = Drive()
    cfg = load_config(drive)
    if paused(cfg):
        raise SystemExit("pipeline paused: nothing checked")
    row = Calendar().get(item)
    if not row:
        raise SystemExit(f"{item}: not in the calendar")
    meta, files = publish.fetch_files(drive, row, item)
    m, ig_user = meta["meta"], cfg["channel"]["instagram_user_id"]
    ok = False
    for name, make in (("resumable upload", lambda: publish.ig_container_resumable(ig_user, m, files["meta"])),
                       ("release video_url", lambda: publish.ig_container_from_release(ig_user, m, files["meta"], item))):
        try:
            cid = make()
        except PipelineError as e:
            log(f"{item}: {name}: REFUSED: {e}")
            continue
        result = _status(cid)
        ok = ok or result.startswith("FINISHED")
        log(f"{item}: {name}: {result}")
    log(f"{item}: nothing was published")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m pipeline.ig_check ITEM_ID")
    sys.exit(main(sys.argv[1]))
