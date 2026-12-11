"""guard.py - DRAFT. Kill switch, approval and never-post-twice checks shared by both workflows.

Reads config.yaml (Drive file CONFIG_FILE_ID) and the calendar sheet (CALENDAR_SHEET_ID).
Google access uses an OAuth refresh token from GitHub Secrets (drive.file + spreadsheets scopes).
Prints only item IDs and counts, never script text or tokens.
"""
import argparse, json, os, sys, datetime as dt

UTC = dt.timezone.utc
WINDOW = dt.timedelta(hours=24)  # schedule every slot in the next 24 hours
PLATFORM_COLS = {"youtube": "yt_post_id", "facebook": "fb_post_id", "instagram": "ig_post_id"}
STOP_LINES = {"yt_uploads": 80, "fb_reels_24h": 24, "ig_posts_24h": 80}  # manual 10.3


def google_creds():
    from google.oauth2.credentials import Credentials
    return Credentials(None, refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
                       client_id=os.environ["GOOGLE_CLIENT_ID"],
                       client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
                       token_uri="https://oauth2.googleapis.com/token")


def load_config(creds):
    import yaml
    from googleapiclient.discovery import build
    data = build("drive", "v3", credentials=creds).files().get_media(fileId=os.environ["CONFIG_FILE_ID"]).execute()
    return yaml.safe_load(data)


def load_calendar(creds):
    from googleapiclient.discovery import build
    rows = build("sheets", "v4", credentials=creds).spreadsheets().values().get(
        spreadsheetId=os.environ["CALENDAR_SHEET_ID"], range="calendar!A1:Z").execute().get("values", [])
    head, body = rows[0], rows[1:]
    return [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in body]


def parse_time(v):
    return dt.datetime.fromisoformat(v) if v else None


def paused(cfg):
    return os.environ.get("PIPELINE_STATUS_VAR") == "PAUSED" or cfg.get("pipeline_status") != "RUNNING"


def due_for_publish(row, now):
    """True only for an APPROVED row, approved after its last change, slot in the next 24 h, not fully posted."""
    if row.get("status") != "APPROVED":
        return False
    approved, changed = parse_time(row.get("gate3_approved_at")), parse_time(row.get("last_changed_at"))
    if not approved or (changed and changed > approved):
        return False  # anything changed after Gate 3 drops back to Gate 3 (manual Section 4)
    slot = parse_time(row.get("slot"))
    if not slot or not (now <= slot.astimezone(UTC) < now + WINDOW):
        return False
    wanted = [p.strip() for p in row.get("platforms", "").split(",") if p.strip()]
    return any(not row.get(PLATFORM_COLS[p.split("_")[0]], "") for p in wanted)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["render", "publish"])
    ap.add_argument("--items", default="")
    ap.add_argument("--github-output", required=True)
    a = ap.parse_args()
    creds = google_creds()
    cfg = load_config(creds)
    out = open(a.github_output, "a")
    if paused(cfg):
        print("pipeline_status is not RUNNING; stopping.")
        out.write("items=[]\ncount=0\nrows=[]\n")
        sys.exit(0 if a.mode == "publish" else 1)
    cal = load_calendar(creds)
    if a.mode == "render":
        asked = {i.strip() for i in a.items.split(",") if i.strip()}
        ok = [r["id"] for r in cal if r["id"] in asked and r.get("status") == "COMPLIANCE_PASS"]
        skipped = sorted(asked - set(ok))
        if skipped:
            print("not COMPLIANCE_PASS, skipped:", ",".join(skipped))
        out.write(f"items={json.dumps(ok)}\n")
    else:
        now = dt.datetime.now(UTC)
        due = [r["id"] for r in cal if due_for_publish(r, now)]
        print(f"due rows: {len(due)}")
        out.write(f"count={len(due)}\nrows={json.dumps(due)}\n")


if __name__ == "__main__":
    main()
