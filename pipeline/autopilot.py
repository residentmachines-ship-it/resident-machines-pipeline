"""autopilot.py - runs the weekly batch from Drive hand-off files to the publish slots (PHASE1_OPERATIONS).

Runs hourly from autopilot.yml. It is the only writer of the calendar sheet for autopilot work; the
Claude routines only create new files in Drive MediaCEO/<channel>/autopilot/ and never touch the
calendar, the scripts folder or config.yaml.

  autopilot/batches/   <BATCH>__manifest.json   writer routine (batch id, item ids, review applied)
                       <BATCH>__<ITEM>.md       writer routine (one script per item, SCRIPT_FORMAT.md)
                       <BATCH>__compliance.json auditor routine (PASS or FAIL per item, with reasons)
  autopilot/approvals/ <BATCH>__approval.json   written by Claude Duet only after the owner's yes
  autopilot/results/   <BATCH>__intake.json, <BATCH>__approval_result.json   written here, read by the routines

Steps, each one safe to repeat (it checks the calendar before writing):
  1 intake     code checks + originality hard gate + the auditor's PASS -> script to scripts/, row COMPLIANCE_PASS
  2 render     dispatches render.yml for COMPLIANCE_PASS rows when no render run is queued or running
  3 approvals  owner approval file -> APPROVED + gate3_approved_at + next free publish slots
  4 slots      approved Shorts with no slot fill free slots in the next HORIZON_DAYS days
  5 cleanup    preview MP4s and the render cache go to Drive's trash 30 days after PUBLISHED
  6 keepalive  first run each month re-enables the scheduled workflows (GitHub turns them off after
               60 days without repository activity in a public repo)

Never publishes, never posts, never edits config.yaml. Gate 3 stays with the owner unless the owner
sets autopilot.gate3_mode: AUTO in config.yaml themselves. A compliance FAIL can never be overridden.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
import urllib.request
from pathlib import Path

from pipeline import originality, scheduler
from pipeline.common import (CALENDAR_COLUMNS, Calendar, Drive, PipelineError, iso, load_config, log, now_utc,
                             parse_time, paused, platforms_of, validate_script)

ID_RE = re.compile(r"^RM-(S|L)\d{3,4}$")
BATCH_RE = re.compile(r"^B\d{4}-\d{2}-\d{2}[a-z]?$")
FMT_OF = {"S": "short", "L": "long_video"}
DEFAULT_PLATFORMS = {"short": "youtube,facebook,instagram", "long_video": "youtube"}
WPM = 160                # launch long videos ran 161-165 words a minute at speed 1.0
LONG_MIN_WORDS = 1350    # about 8.4 minutes of narration; qc.py still fails anything under 8:00
APPROVAL_MAX_AGE = dt.timedelta(hours=72)
HORIZON_DAYS = 10
CLEANUP_AFTER = dt.timedelta(days=30)
MAX_RENDER_ATTEMPTS = 2
HISTORY_MAX = 80
AUTO_RETRY_STEPS = ("fetch", "tts", "captions", "images", "music", "assemble", "upload", "unknown step")


# ---------------------------------------------------------------- pure checks (unit-tested)

def parse_md(text):
    """(front matter dict, body) of a script file; raises PipelineError."""
    import yaml
    m = re.match(r"^---\s*\n(.*?)\n---\s*(\n|$)", text, re.S)
    if not m:
        raise PipelineError("no YAML front matter")
    try:
        data = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise PipelineError(f"YAML error: {type(e).__name__}")
    return data, text[m.end():]


def narration_words(script):
    return sum(len((sc.get("narration") or "").split()) for sc in script.get("scenes") or [])


def intake_checks(script, body, file_item, cal_ids, compliance):
    """Reasons to reject one item before rendering (empty list = accepted by the code checks)."""
    why = []
    sid = str(script.get("id", ""))
    if sid != file_item:
        why.append("script id does not match its file name")
    if not ID_RE.match(sid):
        why.append("id must look like RM-S012 or RM-L004")
    elif FMT_OF[sid[3]] != script.get("format"):
        why.append("id letter does not match the format")
    if sid in cal_ids:
        why.append("id already in the calendar (new videos need new ids)")
    try:
        validate_script(script)
    except PipelineError as e:
        why.append(f"script check: {e}")
    if script.get("format") == "long_video":
        n = narration_words(script)
        speed = float(script.get("speed") or 1.0)
        if n < LONG_MIN_WORDS * speed:
            why.append(f"long video narration {n} words, about {n / (WPM * speed):.1f} min (need {LONG_MIN_WORDS}+ words, 8 min rule)")
    c = (compliance or {}).get(sid) or {}
    if str(c.get("result", "")).upper() != "PASS":
        why.append("compliance audit: " + (f"FAIL ({str(c.get('reasons', ''))[:200]})"
                                           if str(c.get("result", "")).upper() == "FAIL" else "no PASS recorded"))
    return why


def approval_problems(appr, cfg, now, batch):
    """Reasons an approval file can't be used at all."""
    why = []
    ap = (cfg.get("autopilot") or {})
    if appr.get("batch_id") != batch:
        why.append("batch id in the file does not match its name")
    by = appr.get("approved_by")
    if by == "owner":
        if not appr.get("owner_message_id") or not appr.get("owner_words"):
            why.append("owner approval needs the owner's message id and words")
    elif by == "auto":
        if str(ap.get("gate3_mode", "OWNER")).upper() != "AUTO":
            why.append("automatic approval is off (config.yaml autopilot.gate3_mode is not AUTO)")
    else:
        why.append("approved_by must be owner or auto")
    try:
        at = parse_time(appr.get("approved_at"))
    except Exception:
        at = None
    if not at or at > now + dt.timedelta(minutes=10) or now - at > APPROVAL_MAX_AGE:
        why.append("approved_at missing, in the future, or older than 72 hours")
    return why


def item_approval_problem(entry, row, cfg, approved_by):
    """Reason one approved item can't go to APPROVED, or ''."""
    if not row:
        return "not in the calendar"
    if row.get("status") != "RENDERED":
        return f"status is {row.get('status')}, not RENDERED"
    if entry.get("metadata_file_id") != row.get("metadata_file_id") or entry.get("rendered_at") != row.get("rendered_at"):
        return "preview changed after it was shown to the owner"
    if approved_by == "auto":
        fmts = (cfg.get("autopilot") or {}).get("auto_formats") or ["short"]
        if row.get("format") not in fmts:
            return f"automatic approval is not on for {row.get('format')}"
    return ""


def render_candidates(rows, limit):
    """(ids to render, ids to reset from FAILED for one more try). Shorts before longs, oldest batch first."""
    pick, retry = [], []
    for r in sorted(rows, key=lambda r: (r.get("batch_id") or "~", r.get("format") != "short", r["id"])):
        if not r.get("batch_id"):
            continue                                  # launch items and hand-made rows stay manual
        if r.get("status") == "COMPLIANCE_PASS":
            pick.append(r["id"])
        elif r.get("status") == "FAILED" and _retryable(r):
            pick.append(r["id"])
            retry.append(r["id"])
    return pick[:limit], [i for i in retry if i in pick[:limit]]


def _retryable(r):
    m = re.match(r"render failed at (\S+)", r.get("fail_reason") or "")
    try:
        tries = int(r.get("render_attempts") or 0)
    except ValueError:
        tries = MAX_RENDER_ATTEMPTS
    return bool(m) and m.group(1) in AUTO_RETRY_STEPS and tries < MAX_RENDER_ATTEMPTS


def due_for_cleanup(row, now):
    if row.get("status") != "PUBLISHED" or row.get("cleaned_at") or not row.get("preview_folder_id"):
        return False
    try:
        t = parse_time(row.get("published_at"))
    except Exception:
        return False
    return bool(t) and now - t > CLEANUP_AFTER


def hole_fill(cfg, rows, now):
    """{id: slot} for approved Shorts with no slot, into free Short slots in the next HORIZON_DAYS days."""
    spares = sorted(r["id"] for r in rows if r.get("format") == "short" and r.get("status") == "APPROVED"
                    and not r.get("slot") and r.get("batch_id"))
    if not spares:
        return {}
    busy = scheduler.taken(rows, "short", parse_time)
    free = [t for t in scheduler.slot_times(cfg, "short", now + scheduler.MIN_LEAD, days=HORIZON_DAYS)
            if t.astimezone(dt.timezone.utc) not in busy]
    return {i: t.isoformat() for i, t in zip(spares, free)}


# ---------------------------------------------------------------- Drive + GitHub plumbing

class Inbox:
    def __init__(self, drive, cfg):
        self.drive = drive
        self.root = drive.ensure_folder(drive.channel_folder(cfg), "autopilot")
        self.f = {n: drive.ensure_folder(self.root, n) for n in ("batches", "approvals", "results", "reviews")}

    def files(self, folder):
        return {f["name"]: f for f in self.drive.children(self.f[folder])}

    def text(self, f):
        return self.drive.read_bytes(f["id"]).decode("utf-8")

    def write_result(self, name, data):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / name
            p.write_text(json.dumps(data, indent=2, ensure_ascii=False))
            old = self.drive.child(self.f["results"], name)
            if old:
                self.drive.trash(old["id"])
            self.drive.upload(p, self.f["results"], mime="application/json")


def gh(method, path, body=None):
    token, repo = os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GITHUB_REPOSITORY", "")
    if not token or not repo:
        raise PipelineError("GITHUB_TOKEN or GITHUB_REPOSITORY missing")
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return json.loads(raw) if raw else {}


def render_busy():
    for st in ("queued", "in_progress", "waiting", "pending", "requested"):
        if gh("GET", f"/actions/workflows/render.yml/runs?status={st}&per_page=1").get("total_count"):
            return True
    return False


# ---------------------------------------------------------------- steps

def step_intake(cal, drive, inbox, cfg, dry):
    files = inbox.files("batches")
    results = inbox.files("results")
    batches = sorted({n.split("__")[0] for n in files if "__" in n})
    scripts_folder = drive.child(drive.channel_folder(cfg), "scripts", folders_only=True)
    if not scripts_folder:
        raise PipelineError("scripts folder not found")
    history = None
    for b in batches:
        if not BATCH_RE.match(b) or f"{b}__intake.json" in results:
            continue
        if f"{b}__manifest.json" not in files or f"{b}__compliance.json" not in files:
            log(f"{b}: waiting for manifest and compliance audit")
            continue
        manifest = json.loads(inbox.text(files[f"{b}__manifest.json"]))
        comp = json.loads(inbox.text(files[f"{b}__compliance.json"])).get("items") or {}
        if history is None:
            history = load_history(drive, scripts_folder["id"])
        ids = [str(i) for i in manifest.get("items") or []]
        parsed, result = [], {"batch_id": b, "checked_at": iso(now_utc()), "accepted": [], "rejected": {}, "batch": []}
        for i in ids:
            f = files.get(f"{b}__{i}.md")
            if not f:
                result["rejected"][i] = ["script file missing"]
                continue
            text = inbox.text(f)
            try:
                s, body = parse_md(text)
            except PipelineError as e:
                result["rejected"][i] = [str(e)]
                continue
            why = intake_checks(s, body, i, {r["id"] for r in cal.rows}, comp)
            if why:
                result["rejected"][i] = why
            else:
                parsed.append((s, body, text))
        per, batch_why = originality.check_batch([(s, body) for s, body, _ in parsed], history)
        result["batch"] = batch_why
        for s, body, text in parsed:
            sid = str(s["id"])
            if per.get(sid) or batch_why:
                result["rejected"][sid] = per.get(sid) or ["batch not varied enough: " + "; ".join(batch_why)]
                continue
            result["accepted"].append(sid)
            if dry:
                continue
            if drive.child(scripts_folder["id"], f"{sid}.md"):
                result["accepted"].remove(sid)
                result["rejected"][sid] = ["a script with this id is already in scripts/"]
                continue
            with tempfile.TemporaryDirectory() as t:
                p = Path(t) / f"{sid}.md"
                p.write_text(text, encoding="utf-8")
                drive.upload(p, scripts_folder["id"], mime="text/markdown")
            now = iso(now_utc())
            cal.append_rows([{
                "id": sid, "format": s["format"], "topic": str(s.get("title"))[:100], "status": "COMPLIANCE_PASS",
                "platforms": ",".join(platforms_of(s.get("platforms") or DEFAULT_PLATFORMS[s["format"]])),
                "gate1_approved_at": now, "gate2_approved_at": now, "last_changed_at": now,
                "ai_disclosure": "yes", "batch_id": b, "render_attempts": "0",
                "notes": f"autopilot {b}: code checks, originality gate and compliance audit passed",
            }])
            history.append(s)
            cal.log("autopilot", sid, "COMPLIANCE_PASS", f"batch {b}")
        log(f"{b}: {len(result['accepted'])} accepted, {len(result['rejected'])} sent back")
        if not dry:
            inbox.write_result(f"{b}__intake.json", result)


def load_history(drive, scripts_id):
    out = []
    files = sorted(drive.children(scripts_id), key=lambda f: f.get("modifiedTime", ""), reverse=True)
    for f in files[:HISTORY_MAX]:
        if not f["name"].endswith(".md"):
            continue
        try:
            s, _ = parse_md(drive.read_bytes(f["id"]).decode("utf-8"))
            out.append(s)
        except Exception:
            continue
    return out


def step_render(cal, cfg, dry):
    limit = int((cfg.get("autopilot") or {}).get("max_render_per_run", 9))
    pick, retry = render_candidates(cal.rows, limit)
    if not pick:
        return
    if render_busy():
        log(f"render busy; {len(pick)} item(s) wait for the next hour")
        return
    if dry:
        log("would render: " + ",".join(pick))
        return
    for i in retry:
        r = cal.get(i)
        cal.update(i, {"status": "COMPLIANCE_PASS", "render_attempts": str(int(r.get("render_attempts") or 0) + 1),
                       "fail_reason": "", "last_changed_at": iso(now_utc())})
        cal.log("autopilot", i, "RETRY", "one automatic render retry")
    gh("POST", "/actions/workflows/render.yml/dispatches",
       {"ref": os.environ.get("GITHUB_REF_NAME", "main"), "inputs": {"item_ids": ",".join(pick), "test_mode": False}})
    log("render dispatched: " + ",".join(pick))


def step_approvals(cal, inbox, cfg, dry):
    files, results = inbox.files("approvals"), inbox.files("results")
    now = now_utc()
    for name in sorted(files):
        if not name.endswith("__approval.json"):
            continue
        b = name.split("__")[0]
        if f"{b}__approval_result.json" in results:
            continue
        try:
            appr = json.loads(inbox.text(files[name]))
        except Exception:
            appr = {}
        res = {"batch_id": b, "checked_at": iso(now), "approved": {}, "not_approved": {}, "held": appr.get("hold") or []}
        bad = approval_problems(appr, cfg, now, b)
        if bad:
            res["not_approved"]["*"] = bad
        else:
            cal.reload()
            ok = []
            for e in appr.get("items") or []:
                why = item_approval_problem(e, cal.get(str(e.get("id"))), cfg, appr["approved_by"])
                if why:
                    res["not_approved"][str(e.get("id"))] = why
                else:
                    ok.append(cal.get(str(e["id"])))
            # long videos and the batch's first Shorts take the next free slots; the rest wait as spares
            horizon = now + dt.timedelta(days=HORIZON_DAYS)
            slots = scheduler.assign(cfg, cal.rows, [(r["id"], r["format"]) for r in ok], now, parse_time) if ok else {}
            stamp = iso(now_utc())
            for r in ok:
                slot = slots.get(r["id"], "")
                if r["format"] == "short" and slot and parse_time(slot) > horizon:
                    slot = ""
                res["approved"][r["id"]] = slot or "spare (fills a free Short slot later)"
                if dry:
                    continue
                cal.update(r["id"], {"status": "APPROVED", "gate3_approved_at": stamp, "slot": slot,
                                     "notes": (r.get("notes", "") + f"; gate3 {appr['approved_by']} {b}")[:300]})
                cal.log("autopilot", r["id"], "APPROVED", f"{appr['approved_by']} {b}")
        log(f"{b}: {len(res['approved'])} approved, {len(res['not_approved'])} not")
        if not dry:
            inbox.write_result(f"{b}__approval_result.json", res)


def step_slots(cal, cfg, dry):
    fill = hole_fill(cfg, cal.rows, now_utc())
    for i, slot in fill.items():
        log(f"{i}: spare Short takes slot {slot}")
        if not dry:
            cal.update(i, {"slot": slot})       # a slot is not a content change: last_changed_at stays
            cal.log("autopilot", i, "SLOT", slot)


def step_cleanup(cal, drive, cfg, dry):
    now = now_utc()
    cache = drive.child(drive.channel_folder(cfg), "render_cache", folders_only=True)
    for r in cal.rows:
        if not due_for_cleanup(r, now):
            continue
        ids = [r.get("preview_youtube_file_id"), r.get("preview_meta_file_id")]
        if dry:
            log(f"{r['id']}: would trash preview videos and render cache")
            continue
        for fid in filter(None, ids):
            try:
                drive.trash(fid)
            except Exception as e:
                log(f"{r['id']}: trash failed ({type(e).__name__})")
        if cache:
            c = drive.child(cache["id"], r["id"], folders_only=True)
            if c:
                drive.trash(c["id"])
        cal.update(r["id"], {"cleaned_at": iso(now)})
        cal.log("autopilot", r["id"], "CLEANED", "preview videos and render cache to Drive trash")


def step_keepalive(dry):
    if now_utc().day != 1 or now_utc().hour > 1:
        return
    for w in gh("GET", "/actions/workflows?per_page=100").get("workflows") or []:
        if w.get("state") in ("active", "disabled_inactivity"):
            log(f"keepalive: {w.get('name')}")
            if not dry:
                gh("PUT", f"/actions/workflows/{w['id']}/enable")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    drive = Drive()
    cfg = load_config(drive)
    if paused(cfg):
        log("pipeline paused: autopilot does nothing")
        return
    auto = cfg.get("autopilot") or {}
    if cfg.get("phase") != "PHASE1_OPERATIONS" or not auto.get("enabled"):
        log("autopilot is off (needs phase PHASE1_OPERATIONS and autopilot.enabled: true in config.yaml)")
        step_keepalive(a.dry_run)
        return
    cal = Calendar()
    if not a.dry_run:
        cal.ensure_columns(CALENDAR_COLUMNS)
    inbox = Inbox(drive, cfg)
    if now_utc().hour == 0 and not a.dry_run:
        cal.log("autopilot", "-", "HEARTBEAT", "daily")   # the daily check routine warns if this goes quiet
    for name, fn in (("intake", lambda: step_intake(cal, drive, inbox, cfg, a.dry_run)),
                     ("approvals", lambda: step_approvals(cal, inbox, cfg, a.dry_run)),
                     ("slots", lambda: step_slots(cal, cfg, a.dry_run)),
                     ("render", lambda: step_render(cal, cfg, a.dry_run)),
                     ("cleanup", lambda: step_cleanup(cal, drive, cfg, a.dry_run)),
                     ("keepalive", lambda: step_keepalive(a.dry_run))):
        try:
            cal.reload()
            fn()
        except Exception as e:    # one broken step must not stop the others
            log(f"autopilot {name} failed: {type(e).__name__}: {str(e)[:200]}")
            cal.log("autopilot", "-", "ERROR", f"{name}: {type(e).__name__}")


if __name__ == "__main__":
    try:
        main()
    except PipelineError as e:
        print("autopilot failed:", e)
        sys.exit(1)
