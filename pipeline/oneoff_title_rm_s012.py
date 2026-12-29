"""One-off (29 Dec 2026, owner approved): change the YouTube title of RM-S012 and nothing else.

Reads the live snippet, stops unless the video is on this channel and still has the old title, then sends
videos.update(part=snippet) with every writable snippet field copied back unchanged except the title.
The status part (privacy, made for kids, AI label) is not sent, so it is not touched. Reads the video
back and fails unless the title is the new one and every other field matches what was read first.
Logs the titles (public text) and a hash of the description only.
"""
import hashlib
import sys

from pipeline.playlists import YouTube, _http_reason

VIDEO_ID = "1xjmzL-jN5M"
CHANNEL_ID = "UCtQ_Gee7ePjQkYhYlQONlAw"
OLD_TITLE = "Your home is using power right now, with everything off"
NEW_TITLE = "Is your home using power with everything switched off?"
WRITABLE = ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")
PARTS = "snippet,status,contentDetails"


def read(svc):
    items = svc.videos().list(part=PARTS, id=VIDEO_ID).execute().get("items", [])
    if not items:
        raise SystemExit(f"video {VIDEO_ID} not found")
    return items[0]


def h(s):
    return hashlib.sha256((s or "").encode()).hexdigest()[:16]


def main():
    yt = YouTube.connect()
    before = read(yt.svc)
    sn = before["snippet"]
    if sn.get("channelId") != CHANNEL_ID:
        raise SystemExit("video is not on the Resident Machines channel; nothing changed")
    print("before title:", sn.get("title"))
    print("before description sha:", h(sn.get("description")), "tags:", len(sn.get("tags", [])),
          "category:", sn.get("categoryId"))
    if sn.get("title") == NEW_TITLE:
        print("title already the new one; nothing changed")
    elif sn.get("title") != OLD_TITLE:
        raise SystemExit("live title is not the expected old title; nothing changed")
    else:
        body = {k: sn[k] for k in WRITABLE if k in sn}
        body["title"] = NEW_TITLE
        yt.svc.videos().update(part="snippet", body={"id": VIDEO_ID, "snippet": body}).execute()
        print("update sent")
    after = read(yt.svc)
    asn = after["snippet"]
    print("after title:", asn.get("title"))
    print("after description sha:", h(asn.get("description")), "tags:", len(asn.get("tags", [])),
          "category:", asn.get("categoryId"))
    problems = []
    if asn.get("title") != NEW_TITLE:
        problems.append("title")
    for k in WRITABLE[1:]:
        if asn.get(k) != sn.get(k):
            problems.append(k)
    if after.get("status") != before.get("status"):
        problems.append("status")
    print("status:", {k: after["status"].get(k) for k in ("privacyStatus", "madeForKids",
                                                          "selfDeclaredMadeForKids", "containsSyntheticMedia")})
    if problems:
        raise SystemExit("read-back mismatch: " + ", ".join(problems))
    print("OK: title changed, everything else unchanged")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        if type(e).__name__ != "HttpError":
            raise
        print("stopped: YouTube error", _http_reason(e))
        sys.exit(1)
