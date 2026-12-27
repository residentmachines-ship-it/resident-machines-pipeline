"""fb_check.py [--write] [--items RM-S001,RM-S002] - reads whether each Facebook Reel is really live.

Facebook only tells the pipeline that it accepted an upload. Whether the Reel went live is a separate
question, so this asks Facebook for each video's own state (Graph API video fields `status`, `published`
and `permalink_url`) and maps it to one word:

  PUBLISHED   Facebook says the Reel is published (live on the Page)
  SCHEDULED   Facebook still holds it for a later time
  PROCESSING  uploaded, Facebook is still processing it
  NOT_LIVE    processing is done but Facebook does not say it is published
  ERROR       Facebook reports an upload or processing error
  UNKNOWN     Facebook would not answer for this video (the answer is printed)

Read only on Facebook: it never posts, publishes, edits or deletes anything there.
Without --write (the default for manual runs) it only prints a table in the Actions log.
With --write (the daily scheduled run) it also writes fb_status in the calendar and one run_log line
for every Reel whose state changed. publish.py uses confirm() right after posting a Reel.
"""
import argparse
import os
import sys
import time

from pipeline import meta_api
from pipeline.common import Calendar, Drive, PipelineError, check_id, load_config, log, paused

FIELDS = "status,published,permalink_url"
OPEN = {"", "POSTED", "SCHEDULED", "PROCESSING", "NOT_LIVE", "UNKNOWN"}   # states worth asking about again


def classify(v):
    """One word for a Graph API video object (dict). Pure, unit-tested."""
    st = v.get("status") or {}
    vs = str(st.get("video_status", "")).lower()
    phases = [st.get(k) or {} for k in ("uploading_phase", "processing_phase", "publishing_phase")]
    if vs == "error" or any(str(ph.get("status", "")).lower() == "error" for ph in phases):
        return "ERROR"
    pub = st.get("publishing_phase") or {}
    ps = str(pub.get("publish_status", "")).lower()
    if v.get("published") is True or ps == "published":
        return "PUBLISHED"
    if ps == "scheduled":
        return "SCHEDULED"
    if vs in ("processing", "upload_complete", "uploading") or \
            str((st.get("processing_phase") or {}).get("status", "")).lower() in ("in_progress", "not_started"):
        return "PROCESSING"
    return "NOT_LIVE"


def describe(v):
    """Short, log-safe summary of what Facebook said (no tokens, no captions)."""
    st = v.get("status") or {}
    pub = st.get("publishing_phase") or {}
    parts = [f"video_status={st.get('video_status', '?')}",
             f"publish_status={pub.get('publish_status', '?')}",
             f"published={v.get('published', '?')}"]
    if pub.get("publish_time"):
        parts.append(f"publish_time={pub['publish_time']}")
    parts.append("permalink=yes" if v.get("permalink_url") else "permalink=no")
    return " ".join(parts)


def read(vid):
    """(state, summary) for one video id; never raises."""
    try:
        try:
            v = meta_api.get(str(vid), fields=FIELDS)
        except meta_api.GraphError as e:
            if e.code != 100:          # 100 = a field not offered for this object: ask for status alone
                raise
            v = meta_api.get(str(vid), fields="status")
        return classify(v), describe(v)
    except PipelineError as e:
        return "UNKNOWN", str(e)[:180]


def confirm(vid, tries=10, every=30, sleep=time.sleep):
    """Right after posting: ask until Facebook says PUBLISHED or ERROR, or about 5 minutes pass."""
    state, seen = "UNKNOWN", ""
    for n in range(tries):
        state, seen = read(vid)
        if state in ("PUBLISHED", "ERROR"):
            break
        if n + 1 < tries:
            sleep(every)
    return state, seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", default=os.environ.get("FB_CHECK_WRITE") == "true")
    ap.add_argument("--items", default=os.environ.get("ITEM_IDS", ""))
    ap.add_argument("--all", action="store_true", help="also re-check Reels already marked PUBLISHED")
    a = ap.parse_args()
    drive = Drive()
    if paused(load_config(drive)):
        log("pipeline paused: nothing checked")
        return 0
    cal = Calendar()
    wanted = {check_id(i.strip()) for i in a.items.split(",") if i.strip()}
    rows = [r for r in cal.rows if r.get("fb_post_id")
            and (not wanted or r["id"] in wanted)
            and (a.all or wanted or r.get("fb_status", "") in OPEN)]
    log(f"fb_check: {len(rows)} Reel(s), {'writing changes' if a.write else 'report only, nothing written'}")
    counts = {}
    for r in rows:
        state, seen = read(r["fb_post_id"])
        counts[state] = counts.get(state, 0) + 1
        log(f"{r['id']}: calendar {r.get('fb_status') or '-'}, Facebook {state} ({seen})")
        if a.write and state != "UNKNOWN" and state != r.get("fb_status"):
            cal.update(r["id"], {"fb_status": state})
            cal.log("fb_check", r["id"], f"FACEBOOK_{state}", seen)
    log("fb_check summary: " + (", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "nothing to check"))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PipelineError as e:
        print("fb_check stopped:", e)
        sys.exit(1)
