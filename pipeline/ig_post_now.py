"""ig_post_now.py ITEM_ID - posts ONE item's approved Reel to Instagram right away. Run by hand only.

For an item whose Instagram upload failed and whose slot has passed (publish.py never retries and
never posts outside the slot window). It posts only what was approved at Gate 3:
  * kill switch checked first;
  * the row needs a Gate 3 time, Instagram in its platforms, no Instagram post ID, and an Instagram
    status that is empty or FAILED;
  * the approved script, metadata and preview files must not have changed since Gate 3;
  * the approved caption must carry the safety line.
It marks ig_status UPLOADING before the upload and writes the post ID the moment Instagram returns it.
It never touches YouTube or Facebook.
"""
import sys

from pipeline import publish
from pipeline.common import (PLATFORM_KEYS, Calendar, Drive, PipelineError, check_id, iso, log, now_utc,
                             platforms_of)


def main(item):
    item = check_id(item)
    if item.startswith("TEST-"):
        raise SystemExit("test items are never published")
    drive = Drive()
    cfg = publish.kill_switch(drive)
    cal = Calendar()
    row = cal.get(item)
    if not row:
        raise SystemExit(f"{item}: not in the calendar")
    if "instagram" not in platforms_of(row):
        raise SystemExit(f"{item}: Instagram is not one of its platforms")
    if not row.get("gate3_approved_at"):
        raise SystemExit(f"{item}: never approved at Gate 3")
    if row.get("status") in ("REJECTED", "HOLD", "HELD", "RETIRED"):
        raise SystemExit(f"{item}: status is {row['status']}")
    if row.get("ig_post_id") or row.get("ig_status", "") not in ("", "FAILED"):
        raise SystemExit(f"{item}: Instagram already has a post or an upload under way; nothing done")
    meta, files = publish.fetch_files(drive, row, item)
    publish.unchanged_since_approval(drive, row, meta, files)
    publish.kill_switch(drive)
    cal.update(item, {"ig_status": "UPLOADING"})
    try:
        mid = publish.post_instagram(meta, files, now_utc(), cfg["channel"]["instagram_user_id"], item, dry=False)
    except (PipelineError, publish.Skip) as e:
        cal.update(item, {"ig_status": "FAILED", "fail_reason": f"instagram: {str(e)[:180]}",
                          "last_changed_at": iso(now_utc())})
        cal.log("ig_post_now", item, "INSTAGRAM_FAILED", str(e))
        log(f"{item}: instagram FAILED: {e}")
        return 1
    cal.update(item, {"ig_post_id": mid, "ig_status": "PUBLISHED", "ig_posted_at": iso(now_utc()),
                      "fail_reason": ""})
    cal.log("ig_post_now", item, "INSTAGRAM_OK", "published by hand")
    row = cal.reload().get(item)
    if row and all(row.get(f"{PLATFORM_KEYS[p]}_post_id") for p in platforms_of(row)):
        cal.update(item, {"status": "PUBLISHED", "published_at": iso(now_utc())})
    log(f"{item}: instagram published")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m pipeline.ig_post_now ITEM_ID")
    sys.exit(main(sys.argv[1]))
