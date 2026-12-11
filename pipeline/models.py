"""models.py - download the FLUX.1-schnell files listed in models.lock and check them.

  python -m pipeline.models            download all image-model files to $FLUX_MODELS_DIR
Prints only file names, sizes and sha256 values. If models.lock has a sha256 for a file
and the download differs, it stops. HF_TOKEN (optional GitHub Secret) is used only if set.
"""
import json
import os
import sys
from pathlib import Path

from pipeline.common import ROOT, PipelineError, log, sha256_file

LOCK = ROOT / "models.lock"
MODELS_DIR = Path(os.environ.get("FLUX_MODELS_DIR", Path.home() / "flux-models"))


def lock():
    return json.loads(LOCK.read_text())


def paths():
    files = lock()["files"]
    return {k: MODELS_DIR / v["file"] for k, v in files.items()}


def ensure():
    from huggingface_hub import hf_hub_download
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    token = os.environ.get("HF_TOKEN") or None
    out = {}
    for key, f in lock()["files"].items():
        dest = MODELS_DIR / f["file"]
        if not dest.exists():
            log(f"models: downloading {f['file']}")
            try:
                p = hf_hub_download(repo_id=f["repo"], filename=f["file"], revision=f.get("revision") or "main",
                                    local_dir=str(MODELS_DIR), token=token)
            except Exception as e:
                raise PipelineError(f"download of {f['file']} failed ({type(e).__name__}); "
                                    "if it says gated or 401, see LAUNCH_GUIDE step on HF_TOKEN") from None
            if Path(p) != dest:
                Path(p).rename(dest)
        digest = sha256_file(dest)
        if f.get("sha256") and f["sha256"] != digest:
            raise PipelineError(f"{f['file']} does not match the sha256 in models.lock")
        if not f.get("sha256"):
            log(f"models: pin {key} sha256 {digest}")
        log(f"models: ok {f['file']} {dest.stat().st_size / 1e9:.2f} GB")
        out[key] = dest
    return out


if __name__ == "__main__":
    try:
        ensure()
    except PipelineError as e:
        print("models failed:", e)
        sys.exit(1)
