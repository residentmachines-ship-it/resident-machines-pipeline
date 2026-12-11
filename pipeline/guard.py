"""guard.py - kill switch, approval and never-post-twice checks shared by both workflows.

render:  keeps only requested ids whose calendar status is COMPLIANCE_PASS.
         --test lets ids starting TEST- through when a matching examples/<id>.md exists;
         test items never touch the calendar and can never be published.
publish: lists APPROVED rows that are due (see due_for_publish).

Also the only writer of the calendar header: adds any missing pipeline columns.
Prints only item IDs and counts, never script text or tokens.
"""
import argparse
import datetime as dt
import json
import os
import sys

from pipeline.common import (CALENDAR_COLUMNS, EXAMPLES, PLATFORM_KEYS, Calendar, Drive,
                             PipelineError, UTC, check_id, google_creds, is_test, load_config,
                             log, parse_time, paused, platforms_of)

WINDOW = dt.timedelta(hours=24)   # schedule every slot in the next 24 hours
IG_LATE_GRACE = dt.timedelta(minutes=30)
BLOCKING = {"UPLOADING", "FAILED"}  # a platform in either state needs a human, never an automatic retry


def platform_done_or_blocked(row, p):
    k = PLATFORM_KEYS[p]
    return bool(row.get(f"{k}_post_id")) or row.get(f"{k}_status", "") in BLOCKING | {"SCHEDULED", "PUBLISHED"}


def approval_ok(row):
    """APPROVED, with a Gate 3 time later than the row's last change."""
    if row.get("status") != "APPROVED":
        return False
    try:
        approved, changed = parse_time(row.get("gate3_approved_at")), parse_time(row.get("last_changed_at"))
    except (ValueError, PipelineError):
        return False
    if not approved or (changed and changed > approved):
        return False  # anything changed after Gate 3 drops back to Gate 3 (manual Section 4)
    return True


def due_for_publish(row, now):
    """True for an approved row with a slot in the publish window and a platform still to do."""
    if not approval_ok(row):
        return False
    try:
        slot = parse_time(row.get("slot"))
        wanted = platforms_of(row)
    except (ValueError, PipelineError):
        return False
    if not slot:
        return False
    slot = slot.astimezone(UTC)
    if not (now - IG_LATE_GRACE <= slot < now + WINDOW):
        return False
    return any(not platform_done_or_blocked(row, p) for p in wanted)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["render", "publish"])
    ap.add_argument("--items", default=os.environ.get("ITEM_IDS", ""))
    ap.add_argument("--test", action="store_true", default=os.environ.get("TEST_MODE") == "true")
    ap.add_argument("--github-output", required=True)
    a = ap.parse_args()
    out = open(a.github_output, "a")
    try:
        creds = google_creds()
        cfg = load_config(Drive(creds))
        if paused(cfg):
            log("pipeline_status is not RUNNING; stopping.")
            out.write("items=[]\ncount=0\nrows=[]\n")
            sys.exit(0 if a.mode == "publish" else 1)
        cal = Calendar(creds)
        added = cal.ensure_columns(CALENDAR_COLUMNS)
        if added:
            log(f"calendar: added {len(added)} pipeline columns")
        if a.mode == "render":
            asked = []
            for i in a.items.split(","):
                i = i.strip()
                if i:
                    asked.append(check_id(i))
            ok = []
            for i in asked:
                if is_test(i):
                    if a.test and (EXAMPLES / f"{i}.md").exists():
                        ok.append(i)
                    continue
                r = cal.get(i)
                if r and r.get("status") == "COMPLIANCE_PASS":
                    ok.append(i)
            skipped = [i for i in asked if i not in ok]
            if skipped:
                log("skipped (not COMPLIANCE_PASS, or test id without test mode):", ",".join(skipped))
            log(f"render items: {len(ok)}")
            out.write(f"items={json.dumps(ok)}\n")
        else:
            now = dt.datetime.now(UTC)
            due = [r["id"] for r in cal.rows if due_for_publish(r, now)]
            log(f"due rows: {len(due)}")
            out.write(f"count={len(due)}\nrows={json.dumps(due)}\n")
    except PipelineError as e:
        log("guard stopped:", e)
        out.write("items=[]\ncount=0\nrows=[]\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
