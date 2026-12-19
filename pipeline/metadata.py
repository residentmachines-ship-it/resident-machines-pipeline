"""Builds the exact text each platform gets, once, at render time.

The result is saved as metadata.json next to the preview in Drive, so Gate 3 approves the same
title, description and captions that publish.py later sends.
"""
import re

from pipeline.common import SAFETY_LINE, PipelineError

YT_CATEGORY_HOWTO = "27"   # Education (config.yaml youtube_category)


def _bool(v, default=None):
    if isinstance(v, bool):
        return v
    if v is None or v == "":
        return default
    return str(v).strip().lower() in ("yes", "true", "1", "y")


# Owner decision, 19 Dec 2026: the AI label goes on every video on every platform. The pictures are made
# with FLUX and Shorts use an AI voice. YouTube (blog, 27 May 2026) and Instagram (2 Dec 2026) say the label
# itself does not change recommendations; Instagram limits reach for realistic AI posts WITHOUT it.
AI_LABEL_ALWAYS = True


def ai_disclosure(script, row=None):
    """containsSyntheticMedia / is_ai_generated. Always True while AI_LABEL_ALWAYS is set; otherwise the
    calendar column wins over the script and one must be set."""
    if AI_LABEL_ALWAYS:
        return True
    v = _bool((row or {}).get("ai_disclosure"), None)
    if v is None:
        v = _bool(script.get("ai_disclosure"), None)
    if v is None:
        raise PipelineError("ai_disclosure not set (script front matter or calendar column)")
    return v


def hashtags(tags, n=4):
    out = []
    for t in tags or []:
        h = re.sub(r"[^A-Za-z0-9]", "", str(t).title())
        if h and len(out) < n:
            out.append("#" + h)
    return out


def _clock(sec):
    sec = int(sec)
    h, m, s = sec // 3600, sec // 60 % 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def chapters(script, segs, total):
    """YouTube chapter lines from scenes that carry `chapter: "Title"` (long videos only).

    YouTube shows chapters only when the first is 0:00, there are at least three, and each is
    10 seconds or longer. If the script's chapters break any of those rules, none are added
    (a warning is returned instead), so a bad chapter list never blocks a render.
    """
    if script.get("format") != "long_video":
        return [], None
    starts = {seg["index"]: seg["start"] for seg in segs if seg["kind"] == "scene"}
    marks = []
    for i, sc in enumerate(script["scenes"], start=1):
        name = str(sc.get("chapter") or "").strip()
        if name:
            marks.append((0.0 if not marks else float(starts.get(i, 0.0)), name))
    if not marks:
        return [], None
    if len(marks) < 3:
        return [], "fewer than 3 chapters; none added"
    ends = [m[0] for m in marks[1:]] + [float(total)]
    if any(e - m[0] < 10 for m, e in zip(marks, ends)):
        return [], "a chapter is shorter than 10 seconds; none added"
    if any(c in name for _, name in marks for c in "<>"):
        return [], "chapter names cannot contain < or >"
    return [f"{_clock(t)} {name}" for t, name in marks], None


def has_safety_line(meta):
    """True when both the YouTube description and the Facebook/Instagram caption carry SAFETY_LINE."""
    return (SAFETY_LINE in str(((meta or {}).get("youtube") or {}).get("description") or "")
            and SAFETY_LINE in str(((meta or {}).get("meta") or {}).get("caption") or ""))


def build(script, music, platforms, row=None, cfg=None, chapter_lines=None):
    if "safety_line" in script and script["safety_line"] is not True:
        raise PipelineError("safety_line is required on every video")
    desc = script["description"].strip()
    if chapter_lines:
        desc = desc + "\n\nChapters:\n" + "\n".join(chapter_lines)
    srcs = [str(s).strip() for s in script["sources"] if str(s).strip()]
    parts = [desc, "Sources:\n" + "\n".join(f"- {s}" for s in srcs), SAFETY_LINE]   # required on every video
    for m in {id(x): x for x in (music.get("youtube"), music.get("meta")) if x}.values():
        if m.get("attribution"):
            parts.append("Music: " + m["attribution"])
    yt_desc = "\n\n".join(parts)
    if len(yt_desc) > 4900:
        raise PipelineError("YouTube description too long")
    if "<" in yt_desc or ">" in yt_desc:
        raise PipelineError("YouTube descriptions cannot contain < or >")
    tags = [str(t)[:30] for t in (script.get("tags") or [])]
    while len(",".join(tags)) > 450:
        tags.pop()
    first_para = desc.split("\n\n")[0].strip()
    meta_parts = [script.get("meta_caption") or f"{script['title']}\n\n{first_para}", SAFETY_LINE]
    if music.get("meta") and music["meta"].get("attribution"):
        meta_parts.append("Music: " + music["meta"]["attribution"])
    tags_line = " ".join(hashtags(tags))
    if tags_line:
        meta_parts.append(tags_line)
    caption = "\n\n".join(meta_parts)
    if len(caption) > 2100:
        raise PipelineError("Facebook/Instagram caption too long")
    synthetic = ai_disclosure(script, row)
    return {
        "id": str(script["id"]),
        "format": script["format"],
        "platforms": platforms,
        "playlist": str(script.get("playlist") or "").strip(),   # optional key from playlists.yaml
        "youtube": {
            "title": script["title"],
            "description": yt_desc,
            "tags": tags,
            "categoryId": str(((cfg or {}).get("channel") or {}).get("youtube_category_id", YT_CATEGORY_HOWTO)),
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": synthetic,
        },
        "meta": {"title": script["title"][:255], "caption": caption, "is_ai_generated": synthetic},
        "music": {k: (v or {}).get("title") and f"{v.get('artist', '')} - {v.get('title', '')}"
                  for k, v in (("youtube", music.get("youtube")), ("meta", music.get("meta")))},
    }
