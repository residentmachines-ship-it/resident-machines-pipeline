"""Long videos under 8 minutes fail QC; TEST- items only get a warning (owner's rule, 13 Dec 2026)."""
from pathlib import Path

from pipeline import qc


def fake_probe(dur):
    return lambda path: {
        "streams": [
            {"codec_type": "video", "codec_name": "h264", "pix_fmt": "yuv420p",
             "width": 1920, "height": 1080, "r_frame_rate": "30/1"},
            {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2},
        ],
        "format": {"duration": str(dur), "size": "1000000"},
    }


def run(monkeypatch, dur, is_test=False):
    monkeypatch.setattr(qc, "probe", fake_probe(dur))
    monkeypatch.setattr(qc, "loudness", lambda path: (-14.0, -1.5))
    monkeypatch.setattr(qc.cover, "first_frame_luma", lambda path: 46.0)
    return qc.check_file(Path("youtube.mp4"), "long_video", "youtube", True, is_test=is_test)


def test_long_under_8_min_fails(monkeypatch):
    r = run(monkeypatch, 479)
    assert any("minimum is 8 minutes" in e for e in r["errors"])


def test_long_8_min_or_more_passes(monkeypatch):
    assert run(monkeypatch, 480)["errors"] == []
    assert run(monkeypatch, 584)["errors"] == []  # RM-L002 is 9:44


def test_test_item_only_warns(monkeypatch):
    r = run(monkeypatch, 120, is_test=True)
    assert r["errors"] == [] and any("8 minutes" in w for w in r["warnings"])
