"""Small Graph API client for Facebook Pages and Instagram (no SDK).

The token is sent in the Authorization header, never in a URL, and errors are reduced to the
Graph error code and type, so nothing secret can reach the public log.
"""
import os
import time

import requests

from pipeline.common import PipelineError

VERSION = os.environ.get("GRAPH_API_VERSION", "v26.0")
GRAPH = f"https://graph.facebook.com/{VERSION}"


class GraphError(PipelineError):
    def __init__(self, status, code=None, subcode=None, kind=None, detail=""):
        self.status, self.code, self.subcode, self.kind, self.detail = status, code, subcode, kind, detail
        msg = f"Graph API error http={status} code={code} subcode={subcode} type={kind}"
        super().__init__(f"{msg} detail={detail}" if detail else msg)


def _clean(text, limit=160):
    """Meta's own error text, made safe for a public log: token removed, one line, short."""
    t = " ".join(str(text or "").split())
    tok = os.environ.get("META_PAGE_TOKEN", "")
    if tok:
        t = t.replace(tok, "***")
    return t[:limit]


def _error_of(j):
    """Graph errors are {"error": {...}}; the rupload upload server answers {"debug_info": {...}} instead."""
    if not isinstance(j, dict):
        return {}, ""
    if isinstance(j.get("error"), dict):
        e = j["error"]
        return e, _clean(e.get("error_user_msg") or e.get("message"))
    d = j.get("debug_info")
    if isinstance(d, dict):
        return {"type": d.get("type")}, _clean(d.get("message"))
    return {}, ""


def token():
    t = os.environ.get("META_PAGE_TOKEN", "")
    if not t:
        raise PipelineError("missing secret META_PAGE_TOKEN")
    return t


def _do(method, url, **kw):
    headers = kw.pop("headers", {})
    headers.setdefault("Authorization", f"OAuth {token()}")
    try:
        r = requests.request(method, url, headers=headers, timeout=kw.pop("timeout", 120), **kw)
    except requests.RequestException as e:
        raise PipelineError(f"network error {type(e).__name__}") from None
    try:
        j = r.json()
    except ValueError:
        j = {}
    if r.status_code >= 400 or (isinstance(j, dict) and "error" in j):
        e, detail = _error_of(j)
        if not detail and not e:
            detail = _clean(r.text, 120)
        raise GraphError(r.status_code, e.get("code"), e.get("error_subcode"), e.get("type"), detail)
    return j


def get(path, **params):
    return _do("GET", f"{GRAPH}/{path}", params=params)


def post(path, **data):
    return _do("POST", f"{GRAPH}/{path}", data=data)


def post_file(path, field, file_path, **data):
    """Multipart POST with one file (for example a video thumbnail)."""
    with open(file_path, "rb") as f:
        return _do("POST", f"{GRAPH}/{path}", data=data, files={field: (os.path.basename(str(file_path)), f, "image/jpeg")})


def upload_binary(url, path):
    """rupload.facebook.com upload, used by Reels on Facebook and Instagram resumable uploads."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        return _do("POST", url, data=f, timeout=1800,
                   headers={"offset": "0", "file_size": str(size), "Content-Type": "application/octet-stream"})


def wait(check, done, failed, every=15, limit=900, why=None):
    t = time.time()
    while time.time() - t < limit:
        v = check()
        if done(v):
            return v
        if failed(v):
            extra = ""
            if why:
                try:
                    extra = f": {_clean(why(), 160)}"
                except PipelineError:
                    pass
            raise PipelineError(f"platform processing failed{extra}")
        time.sleep(every)
    raise PipelineError("platform processing timed out")
