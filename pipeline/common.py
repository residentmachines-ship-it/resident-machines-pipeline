"""Shared helpers for the Resident Machines pipeline.

Public-repo rules that every module follows:
  * Secrets come only from environment variables set by GitHub Secrets.
  * Logs print item IDs, step names, counts and error classes, never script text,
    prompts, captions or tokens (`log()` is the only printer modules should use).
  * Media lives in ./work/<item>/ and in Google Drive, never in Actions artifacts.
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("WORK_DIR", ROOT / "work"))
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"
EXAMPLES = ROOT / "examples"
UTC = dt.timezone.utc

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

# Brand (config.yaml brand_rules)
INK = (14, 23, 38)
SLATE = (24, 37, 58)
AMBER = (255, 181, 71)
MINT = (47, 191, 143)
WHITE = (245, 247, 250)
GRID = (30, 46, 70)
FONT_XB = FONTS / "Inter-ExtraBold.otf"
FONT_B = FONTS / "Inter-Bold.otf"
FONT_M = FONTS / "Inter-Medium.otf"
SAFETY_LINE = "This explains how it works. For repairs, call a licensed professional."

FORMATS = {
    # w, h, fps, caption words per line, caption max chars
    "short": {"w": 1080, "h": 1920, "fps": 30, "gen_w": 576, "gen_h": 1024},
    "long_video": {"w": 1920, "h": 1080, "fps": 30, "gen_w": 1024, "gen_h": 576},
}

# Calendar columns. guard.py adds any that are missing (only guard writes the header).
CALENDAR_COLUMNS = [
    "id", "format", "topic", "status", "platforms", "slot",
    "gate1_approved_at", "gate2_approved_at", "gate3_approved_at", "last_changed_at",
    "yt_post_id", "fb_post_id", "ig_post_id", "notes",
    "ai_disclosure", "preview_folder_id", "preview_youtube_file_id", "preview_meta_file_id",
    "thumbnail_file_id", "metadata_file_id", "rendered_at", "render_run_id",
    "yt_status", "fb_status", "ig_status", "yt_posted_at", "fb_posted_at", "ig_posted_at",
    "published_at", "fail_reason",
    "batch_id", "render_attempts", "cleaned_at",   # autopilot (PHASE1_OPERATIONS)
    "voice", "voice_file_id", "voice_file_rev", "voice_requested_at",   # owner narration (long videos)
]
PLATFORM_KEYS = {"youtube": "yt", "facebook": "fb", "instagram": "ig"}


class PipelineError(Exception):
    """An expected failure with a short, log-safe reason."""


def log(*parts):
    print(" ".join(str(p) for p in parts), flush=True)


def now_utc():
    return dt.datetime.now(UTC).replace(microsecond=0)


def iso(t):
    return t.astimezone(UTC).isoformat().replace("+00:00", "Z")


def parse_time(v):
    if not v:
        return None
    v = v.strip().replace("Z", "+00:00")
    t = dt.datetime.fromisoformat(v)
    if t.tzinfo is None:
        raise PipelineError("time without a timezone offset in calendar")
    return t


def check_id(item):
    if not ID_RE.match(item or ""):
        raise PipelineError("invalid item id")
    return item


def is_test(item):
    return item.startswith("TEST-")


def item_dir(item):
    d = WORK / check_id(item)
    d.mkdir(parents=True, exist_ok=True)
    return d


def read_json(p):
    return json.loads(Path(p).read_text())


def write_json(p, data):
    Path(p).write_text(json.dumps(data, indent=2, ensure_ascii=False))


def sha256_file(p, chunk=1 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def platforms_of(row_or_str):
    if isinstance(row_or_str, (list, tuple)):
        s = ",".join(str(x) for x in row_or_str)
    elif isinstance(row_or_str, str):
        s = row_or_str
    else:
        s = row_or_str.get("platforms", "")
    out = []
    for p in s.split(","):
        p = p.strip().lower()
        if not p:
            continue
        base = p.split("_")[0]
        if base not in PLATFORM_KEYS:
            raise PipelineError(f"unknown platform {p}")
        if base not in out:
            out.append(base)
    return out


# ---------------------------------------------------------------- script files

def load_script(path):
    """Parse a script file: Markdown with YAML front matter (see SCRIPT_FORMAT.md)."""
    import yaml
    text = Path(path).read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*(\n|$)", text, re.S)
    if not m:
        raise PipelineError("script file has no YAML front matter")
    data = yaml.safe_load(m.group(1)) or {}
    validate_script(data)
    return data


def validate_script(s):
    need = ["id", "format", "title", "description", "scenes", "sources"]
    missing = [k for k in need if not s.get(k)]
    if missing:
        raise PipelineError("script missing fields: " + ",".join(missing))
    check_id(str(s["id"]))
    if s["format"] not in FORMATS:
        raise PipelineError("script format must be short or long_video")
    if len(s["title"]) > 100:
        raise PipelineError("title over 100 characters (YouTube limit)")
    if "safety_line" in s and s["safety_line"] is not True:
        raise PipelineError("safety_line is required on every video: use safety_line: true or leave it out")
    for i, sc in enumerate(s["scenes"]):
        v = sc.get("visual") or {}
        if v.get("type") not in ("flux", "card", "diagram"):
            raise PipelineError(f"scene {i+1}: visual.type must be flux, card or diagram")
        if v["type"] == "flux" and not v.get("prompt"):
            raise PipelineError(f"scene {i+1}: flux visual needs a prompt")
        if v["type"] == "card" and not (v.get("title") or v.get("big")):
            raise PipelineError(f"scene {i+1}: card visual needs a title or big text")
        from pipeline import motion  # cutaway style: labels, arrows, flow, diagrams
        motion.validate_scene(sc, i + 1, s["format"])
        if sc.get("remotion") is not None:  # optional Remotion kit scene (renderer: mixed)
            from pipeline import remotion_scenes
            try:
                remotion_scenes.validate_block(sc, i + 1, s["format"])
            except PipelineError as e:
                # never reject a video for its optional Remotion block: drop the block, keep the classic visual
                sc.pop("remotion", None)
                s.setdefault("_remotion_dropped", []).append(str(e))
                log(f"remotion block dropped, classic visual kept: {e}")
    if s.get("cartoon") is not None or s.get("look") is not None:  # optional per-video look (cartoon or realistic)
        from pipeline import remotion_scenes
        for e in remotion_scenes.validate_style(s):
            s.setdefault("_remotion_dropped", []).append(e)
            log(f"cartoon style value dropped, picked from the id instead: {e}")
    if not any((sc.get("narration") or "").strip() for sc in s["scenes"]):
        raise PipelineError("script has no narration")


def load_item_script(item):
    return load_script(item_dir(item) / "script.md")


# ---------------------------------------------------------------- google

def google_creds():
    from google.oauth2.credentials import Credentials
    try:
        return Credentials(
            None,
            refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
            client_id=os.environ["GOOGLE_CLIENT_ID"],
            client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
            token_uri="https://oauth2.googleapis.com/token",
        )
    except KeyError as e:
        raise PipelineError(f"missing secret {e.args[0]}") from None


def _retry(fn, tries=4):
    """Retry a Google API read/write on 429/5xx. Never used for platform publishing."""
    from googleapiclient.errors import HttpError
    for n in range(tries):
        try:
            return fn()
        except HttpError as e:
            code = getattr(e.resp, "status", 0)
            if code in (429, 500, 502, 503, 504) and n < tries - 1:
                time.sleep(5 * (n + 1))
                continue
            raise PipelineError(f"Google API error {code}: {_google_reason(e)}") from None


def _google_reason(e):
    """Google's short reason text (e.g. 'exceeds grid limits'), so a failed run says what went wrong."""
    try:
        msg = json.loads(e.content.decode("utf-8")).get("error", {}).get("message", "")
    except Exception:
        msg = ""
    return " ".join(str(msg).split())[:160] or "no reason given"


class Drive:
    FOLDER = "application/vnd.google-apps.folder"

    def __init__(self, creds=None):
        from googleapiclient.discovery import build
        self.svc = build("drive", "v3", credentials=creds or google_creds(), cache_discovery=False)

    def children(self, parent, name=None, folders_only=False):
        q = [f"'{parent}' in parents", "trashed = false"]
        if name is not None:
            q.append("name = '" + name.replace("\\", "\\\\").replace("'", "\\'") + "'")
        if folders_only:
            q.append(f"mimeType = '{self.FOLDER}'")
        out, token = [], None
        while True:
            r = _retry(lambda: self.svc.files().list(
                q=" and ".join(q), pageSize=200, pageToken=token,
                fields="nextPageToken, files(id, name, mimeType, size, modifiedTime, md5Checksum)").execute())
            out += r.get("files", [])
            token = r.get("nextPageToken")
            if not token:
                return out

    def child(self, parent, name, folders_only=False):
        found = self.children(parent, name, folders_only)
        if len(found) > 1:
            raise PipelineError(f"two Drive items share one name in a folder ({len(found)} found)")
        return found[0] if found else None

    def ensure_folder(self, parent, name):
        f = self.child(parent, name, folders_only=True)
        if f:
            return f["id"]
        body = {"name": name, "mimeType": self.FOLDER, "parents": [parent]}
        return _retry(lambda: self.svc.files().create(body=body, fields="id").execute())["id"]

    def meta(self, file_id):
        return _retry(lambda: self.svc.files().get(
            fileId=file_id, fields="id, name, size, modifiedTime, md5Checksum, parents").execute())

    def download(self, file_id, dest):
        import io
        from googleapiclient.http import MediaIoBaseDownload
        dest = Path(dest)
        with io.FileIO(dest, "wb") as fh:
            req = self.svc.files().get_media(fileId=file_id)
            dl = MediaIoBaseDownload(fh, req, chunksize=32 * 1024 * 1024)
            done = False
            while not done:
                _, done = _retry(dl.next_chunk)
        return dest

    def read_bytes(self, file_id):
        return _retry(lambda: self.svc.files().get_media(fileId=file_id).execute())

    def upload(self, path, parent, name=None, mime=None, as_doc=False):
        """as_doc: store a plain-text file as a Google Doc (easy to read on a phone)."""
        from googleapiclient.http import MediaFileUpload
        media = MediaFileUpload(str(path), mimetype="text/plain" if as_doc else mime, resumable=True,
                                chunksize=16 * 1024 * 1024)
        body = {"name": name or Path(path).name, "parents": [parent]}
        if as_doc:
            body["mimeType"] = "application/vnd.google-apps.document"
        req = self.svc.files().create(body=body, media_body=media, fields="id")
        resp = None
        while resp is None:
            _, resp = _retry(req.next_chunk)
        return resp["id"]

    def trash(self, file_id):
        _retry(lambda: self.svc.files().update(fileId=file_id, body={"trashed": True}).execute())

    # channel layout: DRIVE_ROOT_ID = MediaCEO/
    def channel_folder(self, cfg):
        root = os.environ.get("DRIVE_ROOT_ID") or ""
        if not root:
            raise PipelineError("Actions variable DRIVE_ROOT_ID is empty")
        name = cfg["channel"]["name"]
        f = self.child(root, name, folders_only=True)
        if not f:
            raise PipelineError("channel folder not found under DRIVE_ROOT_ID")
        return f["id"]

    def music_folder(self):
        root = os.environ.get("DRIVE_ROOT_ID") or ""
        shared = self.child(root, "shared", folders_only=True)
        if not shared:
            return None
        f = self.child(shared["id"], "music_cleared", folders_only=True)
        return f["id"] if f else None


def load_config(drive=None):
    import yaml
    fid = (os.environ.get("CONFIG_FILE_ID") or "").strip()
    if not fid or "/" in fid:
        raise PipelineError("Actions variable CONFIG_FILE_ID must hold only the file ID")
    drive = drive or Drive()
    cfg = yaml.safe_load(drive.read_bytes(fid))
    if not isinstance(cfg, dict) or "channel" not in cfg:
        raise PipelineError("config.yaml could not be read")
    return cfg


def paused(cfg):
    return os.environ.get("PIPELINE_STATUS_VAR") == "PAUSED" or cfg.get("pipeline_status") != "RUNNING"


def col_letter(n):  # 0-based -> A, B, ... AA
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


class Calendar:
    TAB = "calendar"
    LOG_TAB = "run_log"

    def __init__(self, creds=None):
        from googleapiclient.discovery import build
        self.svc = build("sheets", "v4", credentials=creds or google_creds(), cache_discovery=False)
        self.sid = os.environ.get("CALENDAR_SHEET_ID") or ""
        if not self.sid:
            raise PipelineError("Actions variable CALENDAR_SHEET_ID is empty")
        self.reload()

    def reload(self):
        rows = _retry(lambda: self.svc.spreadsheets().values().get(
            spreadsheetId=self.sid, range=f"{self.TAB}!A1:AZ").execute()).get("values", [])
        if not rows:
            raise PipelineError("calendar tab is empty (no header row)")
        self.head = [h.strip() for h in rows[0]]
        self.rows = []
        for i, r in enumerate(rows[1:], start=2):
            d = dict(zip(self.head, [c.strip() for c in r] + [""] * (len(self.head) - len(r))))
            if d.get("id"):
                d["_row"] = i
                self.rows.append(d)
        ids = [r["id"] for r in self.rows]
        if len(ids) != len(set(ids)):
            raise PipelineError("calendar has duplicate ids")
        return self

    def ensure_columns(self, names=CALENDAR_COLUMNS):
        missing = [n for n in names if n not in self.head]
        if not missing:
            return []
        start = len(self.head)
        self._grow_columns(start + len(missing))
        rng = f"{self.TAB}!{col_letter(start)}1:{col_letter(start + len(missing) - 1)}1"
        _retry(lambda: self.svc.spreadsheets().values().update(
            spreadsheetId=self.sid, range=rng, valueInputOption="RAW",
            body={"values": [missing]}).execute())
        self.reload()
        return missing

    def _grow_columns(self, need):
        """A sheet only accepts values inside its grid, so add columns first when the tab is too narrow."""
        meta = _retry(lambda: self.svc.spreadsheets().get(
            spreadsheetId=self.sid, fields="sheets.properties(sheetId,title,gridProperties.columnCount)").execute())
        for sh in meta.get("sheets", []):
            pr = sh["properties"]
            if pr["title"] == self.TAB:
                have = pr.get("gridProperties", {}).get("columnCount", 0)
                if have < need:
                    _retry(lambda: self.svc.spreadsheets().batchUpdate(spreadsheetId=self.sid, body={"requests": [
                        {"appendDimension": {"sheetId": pr["sheetId"], "dimension": "COLUMNS",
                                             "length": need - have}}]}).execute())
                return
        raise PipelineError("calendar tab not found")

    def get(self, item):
        for r in self.rows:
            if r["id"] == item:
                return r
        return None

    def update(self, item, values):
        row = self.get(item)
        if not row:
            raise PipelineError("item not in calendar")
        data = []
        for k, v in values.items():
            if k not in self.head:
                raise PipelineError(f"calendar column {k} missing (run guard first)")
            data.append({"range": f"{self.TAB}!{col_letter(self.head.index(k))}{row['_row']}",
                         "values": [[v]]})
        _retry(lambda: self.svc.spreadsheets().values().batchUpdate(
            spreadsheetId=self.sid, body={"valueInputOption": "RAW", "data": data}).execute())
        row.update(values)

    def append_rows(self, rows):
        """Append whole rows (dicts by column name) under the last row. Ids must be new."""
        have = {r["id"] for r in self.rows}
        for r in rows:
            if r["id"] in have:
                raise PipelineError("id already in calendar")
            unknown = [k for k in r if k not in self.head]
            if unknown:
                raise PipelineError("calendar columns missing: " + ",".join(unknown))
        values = [[str(r.get(h, "")) for h in self.head] for r in rows]
        _retry(lambda: self.svc.spreadsheets().values().append(
            spreadsheetId=self.sid, range=f"{self.TAB}!A1", valueInputOption="RAW",
            insertDataOption="INSERT_ROWS", body={"values": values}).execute())
        self.reload()

    def last_log_time(self, workflow, result):
        """Time of the newest run_log line for this workflow and result, or None (also when the tab is missing)."""
        try:
            rows = _retry(lambda: self.svc.spreadsheets().values().get(
                spreadsheetId=self.sid, range=f"{self.LOG_TAB}!A2:E").execute()).get("values", [])
        except Exception as e:  # a missing tab or a read error just means "no line found"
            log("run_log read failed:", type(e).__name__)
            return None
        best = None
        for r in rows:
            if len(r) >= 5 and r[1].strip() == workflow and r[4].strip() == result:
                try:
                    t = parse_time(r[0])
                except Exception:
                    continue
                if best is None or t > best:
                    best = t
        return best

    def log(self, workflow, item, result, detail=""):
        """Append one line to the run_log tab (created if missing). Never put script text here."""
        try:
            meta = _retry(lambda: self.svc.spreadsheets().get(spreadsheetId=self.sid).execute())
            tabs = [s["properties"]["title"] for s in meta.get("sheets", [])]
            if self.LOG_TAB not in tabs:
                _retry(lambda: self.svc.spreadsheets().batchUpdate(spreadsheetId=self.sid, body={
                    "requests": [{"addSheet": {"properties": {"title": self.LOG_TAB}}}]}).execute())
                _retry(lambda: self.svc.spreadsheets().values().update(
                    spreadsheetId=self.sid, range=f"{self.LOG_TAB}!A1", valueInputOption="RAW",
                    body={"values": [["time_utc", "workflow", "run_id", "item", "result", "detail"]]}).execute())
            _retry(lambda: self.svc.spreadsheets().values().append(
                spreadsheetId=self.sid, range=f"{self.LOG_TAB}!A1", valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body={"values": [[iso(now_utc()), workflow, os.environ.get("GITHUB_RUN_ID", ""),
                                  item, result, detail[:300]]]}).execute())
        except Exception as e:  # logging must never break the pipeline
            log("run_log append failed:", type(e).__name__)


def quiet_libraries():
    """Stop third-party loggers (Kokoro/loguru) from printing script text into public logs."""
    try:
        from loguru import logger
        logger.remove()
        logger.add(sys.stderr, level="ERROR", format="{level}: {name}")
    except ImportError:
        pass
    import logging
    logging.basicConfig(level=logging.ERROR)
    import warnings
    warnings.filterwarnings("ignore")


def run(cmd, log_path=None, secret_words=()):
    """Run a subprocess with its output kept out of the public log.

    On failure prints only the exit code and up to 15 tail lines that contain
    none of `secret_words` (prompts, script text)."""
    import subprocess
    lp = Path(log_path) if log_path else None
    with (open(lp, "ab") if lp else open(os.devnull, "wb")) as out:
        p = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT)
    if p.returncode != 0:
        log(f"command {Path(cmd[0]).name} failed, exit {p.returncode}")
        if lp and lp.exists():
            lines = lp.read_text(errors="replace").splitlines()[-40:]
            words = [w for w in secret_words if w and len(w) > 3]
            safe = [l for l in lines if not any(w[:40] in l for w in words) and "prompt" not in l.lower()]
            for l in safe[-15:]:
                log("  |", l[:200])
        raise PipelineError(f"{Path(cmd[0]).name} exit {p.returncode}")
    return p


# ---------------------------------------------------------------- timeline

LEAD_IN = 0.15
SCENE_GAP = 0.35
MIN_SCENE = 2.0
STING_LEN = 2.0


def timeline(script, tts):
    """Every on-screen segment in order, with start times in seconds.

    Segment kinds: scene (script scene), sting (2-second brand sting, long videos),
    sources (source card at the end, always with the safety line).
    """
    fmt = script["format"]
    sting_after = int(script.get("sting_after_scene", 1 if fmt == "long_video" else 0))
    segs, t = [], 0.0
    by_index = {s["index"]: s for s in tts["scenes"]}
    for i, sc in enumerate(script["scenes"], start=1):
        rec = by_index.get(i, {"duration": 0.0, "wav": None, "words": []})
        lead = LEAD_IN if i == 1 else 0.0
        if rec["duration"] > 0:
            dur = max(MIN_SCENE, lead + rec["duration"] + SCENE_GAP)
        else:
            dur = float(sc.get("hold", 3.0))
        segs.append({"kind": "scene", "index": i, "start": round(t, 3), "duration": round(dur, 3),
                     "voice_at": round(t + lead, 3) if rec["wav"] else None, "wav": rec["wav"],
                     "words": [dict(w, start=w["start"] + t + lead, end=w["end"] + t + lead) for w in rec["words"]]})
        t += dur
        if i == sting_after:
            segs.append({"kind": "sting", "index": None, "start": round(t, 3), "duration": STING_LEN,
                         "voice_at": None, "wav": None, "words": []})
            t += STING_LEN
    src_len = float(script.get("sources_card_seconds", 3.0 if fmt == "short" else 6.0))
    segs.append({"kind": "sources", "index": None, "start": round(t, 3), "duration": src_len,
                 "voice_at": None, "wav": None, "words": []})
    t += src_len
    return segs, round(t, 3)


def segment_image(d, seg):
    if seg["kind"] == "scene":
        return d / "images" / f"scene_{seg['index']:02d}.png"
    return d / "images" / f"{seg['kind']}.png"
