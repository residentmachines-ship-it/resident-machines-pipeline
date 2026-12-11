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
    def __init__(self, status, code=None, subcode=None, kind=None):
        self.status, self.code, self.subcode, self.kind = status, code, subcode, kind
        super().__init__(f"Graph API error http={status} code={code} subcode={subcode} type={kind}")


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
        e = (j or {}).get("error", {}) if isinstance(j, dict) else {}
        raise GraphError(r.status_code, e.get("code"), e.get("error_subcode"), e.get("type"))
    return j


def get(path, **params):
    return _do("GET", f"{GRAPH}/{path}", params=params)


def post(path, **data):
    return _do("POST", f"{GRAPH}/{path}", data=data)


def upload_binary(url, path):
    """rupload.facebook.com upload, used by Reels on Facebook and Instagram resumable uploads."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        return _do("POST", url, data=f, timeout=1800,
                   headers={"offset": "0", "file_size": str(size), "Content-Type": "application/octet-stream"})


def wait(check, done, failed, every=15, limit=900):
    t = time.time()
    while time.time() - t < limit:
        v = check()
        if done(v):
            return v
        if failed(v):
            raise PipelineError("platform processing failed")
        time.sleep(every)
    raise PipelineError("platform processing timed out")
