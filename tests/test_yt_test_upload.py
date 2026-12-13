import hashlib
import json

import pytest

from pipeline import yt_test_upload as tu
from pipeline.common import PipelineError

CFG = {"channel": {"name": "Resident Machines"}, "pipeline_status": "RUNNING"}
VIDEO = b"fake mp4 bytes"


def meta(item="TEST-SHORT-002", synthetic=True):
    return {"id": item, "format": "short",
            "youtube": {"title": "Why your fridge hums", "description": "d", "tags": ["fridge"], "categoryId": "27",
                        "defaultLanguage": "en", "defaultAudioLanguage": "en", "selfDeclaredMadeForKids": False,
                        "containsSyntheticMedia": synthetic},
            "files": {"youtube": {"name": "youtube.mp4", "sha256": hashlib.sha256(VIDEO).hexdigest()}},
            "qc": {"files": [{"duration": 45.0}]}}


class FakeDrive:
    def __init__(self, files=None, m=None, cfg=CFG):
        self.cfg = cfg
        self.m = m or meta()
        self.files = files if files is not None else {"youtube.mp4": {"id": "v1", "name": "youtube.mp4"},
                                                      "metadata.json": {"id": "m1", "name": "metadata.json"}}
        self.uploaded = []

    def channel_folder(self, cfg):
        return "chan"

    def child(self, parent, name, folders_only=False):
        return {"id": f"{parent}/{name}"}

    def children(self, folder):
        return list(self.files.values())

    def read_bytes(self, fid):
        if fid == "m1":
            return json.dumps(self.m).encode()
        raise AssertionError(fid)

    def download(self, fid, dest):
        dest.write_bytes(VIDEO)
        return dest

    def upload(self, path, parent, mime=None):
        self.uploaded.append((path.name, parent, json.loads(path.read_text())))
        return "rec1"


class FakeSvc:
    def __init__(self, item):
        self.item = item

    def videos(self):
        return self

    def list(self, part, id):
        self.listed = (part, id)
        return self

    def execute(self):
        return {"items": [self.item]} if self.item else {"items": []}


def good_readback(body):
    return {"snippet": {"categoryId": "27", "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "madeForKids": False}}


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    monkeypatch.setattr(tu, "WORK", tmp_path)
    monkeypatch.setattr(tu, "load_config", lambda drive=None: drive.cfg)
    monkeypatch.delenv("PIPELINE_STATUS_VAR", raising=False)
    sent = {}

    def fake_upload(svc, body, path):
        sent["body"] = body
        return {"id": "VID123", "status": {"containsSyntheticMedia": body["status"]["containsSyntheticMedia"]}}
    monkeypatch.setattr(tu, "upload", fake_upload)
    return sent


def test_happy_path_private_no_publish_time(env):
    d = FakeDrive()
    svc = FakeSvc(good_readback(None))
    assert tu.main(["TEST-SHORT-002"], drive=d, svc=svc) == 0
    b = env["body"]
    assert b["status"]["privacyStatus"] == "private"
    assert "publishAt" not in b["status"]
    assert b["status"]["selfDeclaredMadeForKids"] is False
    assert b["status"]["containsSyntheticMedia"] is True
    assert b["snippet"]["categoryId"] == "27" and b["snippet"]["defaultLanguage"] == "en"
    assert b["snippet"]["title"].startswith("TEST - ")
    assert d.uploaded[0][0] == "test_upload.json" and d.uploaded[0][2]["video_id"] == "VID123"
    assert svc.listed == ("snippet,status", "VID123")


def test_only_test_items(env):
    with pytest.raises(PipelineError, match="only TEST-"):
        tu.main(["RM-0001"], drive=FakeDrive(), svc=FakeSvc(None))
    assert "body" not in env


def test_paused(env, monkeypatch):
    monkeypatch.setenv("PIPELINE_STATUS_VAR", "PAUSED")
    with pytest.raises(PipelineError, match="paused"):
        tu.main(["TEST-SHORT-002"], drive=FakeDrive(), svc=FakeSvc(None))
    assert "body" not in env


def test_refuses_second_upload(env):
    d = FakeDrive()
    d.files["test_upload.json"] = {"id": "r", "name": "test_upload.json"}
    with pytest.raises(PipelineError, match="already test-uploaded"):
        tu.main(["TEST-SHORT-002"], drive=d, svc=FakeSvc(None))
    assert "body" not in env


def test_changed_video_refused(env):
    m = meta()
    m["files"]["youtube"]["sha256"] = "0" * 64
    with pytest.raises(PipelineError, match="does not match"):
        tu.main(["TEST-SHORT-002"], drive=FakeDrive(m=m), svc=FakeSvc(None))
    assert "body" not in env


def test_wrong_metadata_item(env):
    with pytest.raises(PipelineError, match="another item"):
        tu.main(["TEST-SHORT-002"], drive=FakeDrive(m=meta("TEST-SHORT-001")), svc=FakeSvc(None))


def test_missing_preview(env):
    with pytest.raises(PipelineError, match="missing"):
        tu.main(["TEST-SHORT-002"], drive=FakeDrive(files={}), svc=FakeSvc(None))


def test_readback_mismatch_fails_after_upload(env):
    rb = good_readback(None)
    rb["status"]["privacyStatus"] = "public"
    d = FakeDrive()
    with pytest.raises(PipelineError, match="differ"):
        tu.main(["TEST-SHORT-002"], drive=d, svc=FakeSvc(rb))
    assert d.uploaded  # marker still written, so no second copy goes up


def test_real_insert_request_shape():
    """Builds the real videos.insert request from the library's bundled API description (no network)."""
    from googleapiclient.discovery import build
    svc = build("youtube", "v3", developerKey="offline", static_discovery=True)
    body = tu.build_body(meta(), "TEST-SHORT-002")
    req = svc.videos().insert(part="snippet,status", body=body, notifySubscribers=False)
    assert "notifySubscribers=false" in req.uri
    sent = json.loads(req.body)
    assert sent["status"] == {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                              "containsSyntheticMedia": True, "embeddable": True, "license": "youtube"}
