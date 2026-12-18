"""playlists.py [--action create|sync|both] [--dry-run] - YouTube playlists, one per series (owner request, 18 Dec 2026).

create: makes each playlist in playlists.yaml that the channel doesn't have yet (public, found again by its
        exact title, so running it twice never makes a duplicate). Existing playlists are never changed.
sync:   adds every PUBLIC video from the calendar (yt_post_id set, slot passed) that is in none of these
        playlists to the playlist that fits it: the script's `playlist:` field from metadata.json, else
        the keyword with the most hits in its YouTube title and tags. Private or scheduled videos wait for
        a later run, so viewers never see a hidden entry. A video already in any of these playlists is left
        alone, so a video moved by hand stays put. Nothing is ever removed or deleted.

YouTube token: YT_PLAYLIST_REFRESH_TOKEN if set, else YT_REFRESH_TOKEN. Editing playlists needs the
youtube.force-ssl (or youtube) scope; the upload token made at setup only has youtube.upload, youtube.readonly
and yt-analytics.readonly, so the script checks the scope first and says which secret to add.
Quota: playlists.list and playlistItems.list cost 1 unit a page, playlists.insert and playlistItems.insert
50 units each; at most MAX_ADDS adds per run. --dry-run reads everything and writes nothing.
Logs show IDs, keys and counts only.
"""
import argparse
import os
import re
import sys
from pathlib import Path

from pipeline.common import PipelineError, is_test, load_config, log, now_utc, parse_time, paused

REPO = Path(__file__).resolve().parent.parent
DEFS_FILE = REPO / "playlists.yaml"
EDIT_SCOPES = {"https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/youtube.force-ssl",
               "https://www.googleapis.com/auth/youtubepartner"}
MAX_ADDS = 20   # 20 x 50 = 1,000 quota units at most per run


# ---------------------------------------------------------------- definitions and matching

def load_defs(path=DEFS_FILE):
    import yaml
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    defs = data.get("playlists") or {}
    if not defs:
        raise PipelineError("playlists.yaml has no playlists")
    titles = set()
    for key, d in defs.items():
        if not re.fullmatch(r"[a-z0-9-]+", str(key)):
            raise PipelineError(f"playlist key {key!r}: use a-z, 0-9 and - only")
        t, desc = str(d.get("title") or "").strip(), str(d.get("description") or "").strip()
        if not t or len(t) > 150:
            raise PipelineError(f"playlist {key}: title must be 1 to 150 characters")
        if any(c in t + desc for c in "<>"):
            raise PipelineError(f"playlist {key}: title and description cannot contain < or >")
        if len(desc) > 5000:
            raise PipelineError(f"playlist {key}: description over 5000 characters")
        if t in titles:
            raise PipelineError(f"playlist {key}: title used twice")
        titles.add(t)
        if not d.get("keywords"):
            raise PipelineError(f"playlist {key}: needs keywords")
    return defs


def _hits(text, keywords):
    return {k for k in keywords
            if re.search(r"(?<![a-z0-9])" + re.escape(str(k).lower()) + r"(?![a-z0-9])", text)}


def classify(title, tags, defs):
    """Key of the playlist whose keywords match the title and tags most; ties go to the one matching the
    title; a tie that remains, or no match at all, gives None."""
    title_l = str(title or "").lower()
    text = " ".join([title_l] + [str(t).lower() for t in (tags or [])])
    scores = []
    for key, d in defs.items():
        h = _hits(text, d["keywords"])
        if h:
            scores.append((len(h), len(_hits(title_l, d["keywords"])), key))
    if not scores:
        return None
    scores.sort(reverse=True)
    if len(scores) > 1 and scores[0][:2] == scores[1][:2]:
        return None
    return scores[0][2]


def choose(meta_key, title, tags, defs):
    """(key, how). The script's own field wins when it names a known playlist."""
    if meta_key:
        if meta_key in defs:
            return meta_key, "script"
        log(f"unknown playlist key in script: {meta_key!r}; matching by keywords instead")
    k = classify(title, tags, defs)
    return k, ("keywords" if k else "none")


def live_rows(rows, now):
    """Calendar rows with a YouTube post whose slot has passed. TEST- never."""
    out = []
    for r in rows:
        item = r.get("id", "")
        if not item or is_test(item) or not r.get("yt_post_id"):
            continue
        try:
            slot = parse_time(r.get("slot"))
        except (ValueError, PipelineError):
            continue
        if slot and slot <= now:
            out.append(r)
    return out


# ---------------------------------------------------------------- YouTube

def creds():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    name = "YT_PLAYLIST_REFRESH_TOKEN" if os.environ.get("YT_PLAYLIST_REFRESH_TOKEN") else "YT_REFRESH_TOKEN"
    try:
        c = Credentials(None, refresh_token=os.environ[name], client_id=os.environ["YT_CLIENT_ID"],
                        client_secret=os.environ["YT_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token")
    except KeyError as e:
        raise PipelineError(f"missing secret {e.args[0]}") from None
    c.refresh(Request())
    return c, name


def token_scopes(c):
    import requests
    r = requests.get("https://oauth2.googleapis.com/tokeninfo", params={"access_token": c.token}, timeout=30)
    if r.status_code != 200:
        raise PipelineError(f"could not read the token's scopes ({r.status_code})")
    return set((r.json().get("scope") or "").split())


class NoScope(PipelineError):
    pass


class YouTube:
    def __init__(self, svc):
        self.svc = svc

    @classmethod
    def connect(cls):
        from googleapiclient.discovery import build
        c, name = creds()
        if not token_scopes(c) & EDIT_SCOPES:
            raise NoScope(f"{name} can upload but cannot edit playlists. Add a YT_PLAYLIST_REFRESH_TOKEN secret "
                          "made with the scope https://www.googleapis.com/auth/youtube.force-ssl (see README).")
        log(f"YouTube token: {name}, playlist scope present")
        return cls(build("youtube", "v3", credentials=c, cache_discovery=False))

    def _pages(self, make):
        token = None
        while True:
            resp = make(token).execute()
            yield from resp.get("items", [])
            token = resp.get("nextPageToken")
            if not token:
                return

    def my_playlists(self):
        return {p["snippet"]["title"]: p["id"] for p in self._pages(
            lambda t: self.svc.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=t))}

    def video_ids_in(self, playlist_id):
        return {i["contentDetails"]["videoId"] for i in self._pages(
            lambda t: self.svc.playlistItems().list(part="contentDetails", playlistId=playlist_id,
                                                    maxResults=50, pageToken=t))}

    def videos(self, ids):
        out = {}
        ids = list(ids)
        for i in range(0, len(ids), 50):
            resp = self.svc.videos().list(part="snippet,status", id=",".join(ids[i:i + 50]),
                                          maxResults=50).execute()
            for v in resp.get("items", []):
                out[v["id"]] = {"privacy": v["status"].get("privacyStatus"), "title": v["snippet"].get("title", ""),
                                "tags": v["snippet"].get("tags", [])}
        return out

    def create(self, d):
        body = {"snippet": {"title": d["title"].strip(), "description": str(d.get("description") or "").strip(),
                            "defaultLanguage": "en"},
                "status": {"privacyStatus": "public"}}
        return self.svc.playlists().insert(part="snippet,status", body=body).execute()["id"]

    def add(self, playlist_id, video_id):
        body = {"snippet": {"playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}
        return self.svc.playlistItems().insert(part="snippet", body=body).execute()["id"]


def _http_reason(e):
    try:
        import json
        return json.loads(e.content)["error"]["errors"][0]["reason"]
    except Exception:
        return str(getattr(e.resp, "status", "?"))


# ---------------------------------------------------------------- actions

def create_missing(yt, defs, dry):
    """Returns {key: playlist id} for every playlist on the channel after this run (dry: existing only)."""
    have = yt.my_playlists()
    pids = {}
    for key, d in defs.items():
        t = d["title"].strip()
        if t in have:
            pids[key] = have[t]
            log(f"{key}: already on the channel ({have[t]})")
        elif dry:
            log(f"{key}: DRY RUN would create the playlist")
        else:
            pids[key] = yt.create(d)
            log(f"{key}: created playlist {pids[key]}")
    return pids


def sync(yt, defs, rows, now, dry, metadata_key=lambda row: "", max_adds=MAX_ADDS, pids=None):
    """Returns (added, failed). pids: {key: playlist id} from create_missing, else looked up by title."""
    try:
        from googleapiclient.errors import HttpError
    except ImportError:   # offline tests
        HttpError = type("HttpError", (Exception,), {})
    if pids is None:
        have = yt.my_playlists()
        pids = {k: have[d["title"].strip()] for k, d in defs.items() if d["title"].strip() in have}
    missing = [k for k in defs if k not in pids]
    if missing:
        log("playlists not created yet: " + ", ".join(missing))
    if not pids:
        return 0, 0
    in_any = set()
    for pid in pids.values():
        in_any |= yt.video_ids_in(pid)
    todo = [r for r in live_rows(rows, now) if r["yt_post_id"] not in in_any]
    if not todo:
        log("every public video is already in a playlist")
        return 0, 0
    info = yt.videos([r["yt_post_id"] for r in todo])
    added = failed = 0
    for r in todo:
        item, vid = r["id"], r["yt_post_id"]
        v = info.get(vid)
        if not v:
            log(f"{item}: video not found on YouTube; skipped")
            continue
        if v["privacy"] != "public":
            log(f"{item}: not public yet; a later run adds it")
            continue
        key, how = choose(metadata_key(r), v["title"], v["tags"], defs)
        if not key:
            log(f"{item}: no playlist fits (add `playlist:` to its script); skipped")
            continue
        if key not in pids:
            log(f"{item}: playlist {key} not created yet; skipped")
            continue
        if added >= max_adds:
            log(f"{item}: {max_adds} adds this run already; a later run adds it")
            continue
        if dry:
            log(f"{item}: DRY RUN would add to {key} (by {how})")
            continue
        try:
            yt.add(pids[key], vid)
            added += 1
            log(f"{item}: added to {key} (by {how})")
        except HttpError as e:
            failed += 1
            reason = _http_reason(e)
            log(f"{item}: could not add to {key} ({reason})")
            if reason in ("quotaExceeded", "dailyLimitExceeded"):
                log("YouTube quota used up for today; stopping")
                break
    return added, failed


def metadata_reader(drive):
    import json

    def read(row):
        fid = row.get("metadata_file_id")
        if not fid:
            return ""
        try:
            return str(json.loads(drive.read_bytes(fid)).get("playlist") or "").strip()
        except Exception as e:   # the keyword match still works without it
            log(f"{row.get('id')}: metadata.json not read ({type(e).__name__})")
            return ""
    return read


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--action", choices=["create", "sync", "both"], default=os.environ.get("ACTION", "sync"))
    ap.add_argument("--dry-run", action="store_true", default=os.environ.get("DRY_RUN", "true") != "false")
    a = ap.parse_args()
    scheduled = os.environ.get("GITHUB_EVENT_NAME") == "schedule"
    defs = load_defs()
    from pipeline.common import Calendar, Drive
    drive = Drive()
    if paused(load_config(drive)):
        log("pipeline paused: nothing done")
        return 0
    try:
        yt = YouTube.connect()
    except PipelineError as e:
        log(str(e))
        return 0 if scheduled else 1   # a daily run before setup stays green; a run by hand shows the problem
    log(f"playlists: {a.action}, {'DRY RUN, nothing will change' if a.dry_run else 'LIVE'}")
    pids = None
    if a.action in ("create", "both"):
        pids = create_missing(yt, defs, a.dry_run)
    failed = 0
    if a.action in ("sync", "both"):
        _, failed = sync(yt, defs, Calendar().rows, now_utc(), a.dry_run, metadata_reader(drive), pids=pids)
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PipelineError as e:
        print("playlists stopped:", e)
        sys.exit(1)
    except Exception as e:  # googleapiclient HttpError and the like: reason only, never a body
        if type(e).__name__ != "HttpError":
            raise
        print("playlists stopped: YouTube error", _http_reason(e))
        sys.exit(1)
