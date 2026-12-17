"""narration.py ITEM - render step 2: the narration for one item, from the right voice.

  calendar voice = owner  -> owner_voice.py with the Drive file ids in voice_file_id (never the AI voice)
  anything else           -> tts.py with Kokoro (launch videos, Shorts, and long videos the owner released
                             to the AI voice)
Test items (TEST-*): OWNER_VOICE_TEST=selftest uses a stand-in recording, OWNER_VOICE_TEST=<path[,path]>
uses local files; without it they use Kokoro.
"""
import os
import subprocess
import sys

from pipeline.common import Calendar, PipelineError, check_id, is_test, item_dir, log


def choose(row, test_value=""):
    """('owner', args) or ('ai', args) for one item."""
    if test_value:
        return "owner", (["--selftest"] if test_value == "selftest" else ["--files", test_value])
    if row and row.get("voice") == "owner":
        ids = [x.strip() for x in (row.get("voice_file_id") or "").split(",") if x.strip()]
        if not ids:
            return "owner", []          # owner_voice.py stops with "no recording is linked" (exit 4)
        return "owner", ["--drive-ids", ",".join(ids)]
    return "ai", ["--engine", "kokoro"]


def main(item):
    check_id(item)
    item_dir(item)
    if is_test(item):
        kind, args = choose(None, os.environ.get("OWNER_VOICE_TEST", ""))
    else:
        kind, args = choose(Calendar().get(item))
    log(f"{item}: narration from the {'owner recording' if kind == 'owner' else 'Kokoro voice'}")
    mod = "pipeline.owner_voice" if kind == "owner" else "pipeline.tts"
    return subprocess.run([sys.executable, "-m", mod, item, *args]).returncode


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1]))
    except PipelineError as e:
        print("narration failed:", e)
        sys.exit(1)
