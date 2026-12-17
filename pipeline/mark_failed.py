"""mark_failed.py render ITEM | publish  - runs only when an earlier step failed.

render:  a real item still at COMPLIANCE_PASS becomes FAILED with the failed step and run ID.
         Exception: if images.py paused at its time limit (work/ITEM/.partial), the row stays
         COMPLIANCE_PASS and fail_reason says how many pictures are saved; render again to carry on.
         Exception: if the owner's recording can't be used (work/ITEM/.voice_problem), the row goes back to
         WAITING_VOICE with the reason, so the next upload in the item's voice folder is picked up.
         Test items are only logged.
publish: any platform left at UPLOADING becomes FAILED. A FAILED platform is never retried
         automatically: a human checks the platform first, so nothing is ever posted twice.
Writes one line per item to the run_log tab.
"""
import os
import sys

from pipeline.common import (PLATFORM_KEYS, WORK, Calendar, PipelineError, check_id, is_test, iso, log,
                             now_utc, read_json)


def last_step(item):
    p = WORK / item / ".last_step"
    return p.read_text().strip()[:40] if p.exists() else "unknown step"


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("render", "publish"):
        raise PipelineError("usage: mark_failed.py render ITEM | publish")
    mode = sys.argv[1]
    run = os.environ.get("GITHUB_RUN_ID", "")
    if mode == "render":
        item = check_id(sys.argv[2] if len(sys.argv) > 2 else os.environ.get("ITEM", ""))
        step = last_step(item)
        partial = WORK / item / ".partial"
        if partial.exists():
            p = read_json(partial)
            note = f"pictures {int(p.get('done', 0))} of {int(p.get('total', 0))} saved; run render again for this id"
            log(f"{item}: paused at the time limit, {note}")
            if not is_test(item):
                cal = Calendar()
                row = cal.get(item)
                if row and row.get("status") == "COMPLIANCE_PASS":
                    cal.update(item, {"fail_reason": f"{note} (run {run})", "last_changed_at": iso(now_utc())})
                cal.log("render", item, "PAUSED", note)
            return
        voice = WORK / item / ".voice_problem"
        if voice.exists():
            why = " ".join(voice.read_text().split())[:300]
            log(f"{item}: the recording needs a new take")
            if not is_test(item):
                cal = Calendar()
                row = cal.get(item)
                if row and row.get("status") == "COMPLIANCE_PASS":
                    cal.update(item, {"status": "WAITING_VOICE", "fail_reason": f"voice: {why} (run {run})",
                                      "last_changed_at": iso(now_utc())})
                cal.log("render", item, "VOICE_REDO", "recording not usable")
            return
        if is_test(item):
            log(f"{item}: test render failed at {step}")
            return
        cal = Calendar()
        row = cal.get(item)
        if row and row.get("status") == "COMPLIANCE_PASS":
            cal.update(item, {"status": "FAILED", "fail_reason": f"render failed at {step} (run {run})",
                              "last_changed_at": iso(now_utc())})
            cal.log("render", item, "FAILED", step)
            log(f"{item}: marked FAILED at {step}")
        else:
            log(f"{item}: render failed at {step}; calendar row not at COMPLIANCE_PASS, left as is")
        return
    cal = Calendar()
    n = 0
    for row in cal.rows:
        stuck = [p for p, k in PLATFORM_KEYS.items() if row.get(f"{k}_status") == "UPLOADING"]
        if not stuck:
            continue
        vals = {f"{PLATFORM_KEYS[p]}_status": "FAILED" for p in stuck}
        vals["fail_reason"] = f"publish stopped during {','.join(stuck)} upload (run {run}); check the platform before any retry"
        vals["status"] = "FAILED"
        vals["last_changed_at"] = iso(now_utc())
        cal.update(row["id"], vals)
        cal.log("publish", row["id"], "FAILED", ",".join(stuck))
        n += 1
    log(f"publish: {n} item(s) marked FAILED")


if __name__ == "__main__":
    try:
        main()
    except PipelineError as e:
        print("mark_failed:", e)
        sys.exit(1)
