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


def ai_disclosure(script, row=None):
    """containsSyntheticMedia / is_ai_generated. Calendar column wins over the script; one must be set."""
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


def build(script, music, platforms, row=None, cfg=None):
    desc = script["description"].strip()
    srcs = [str(s).strip() for s in script["sources"] if str(s).strip()]
    parts = [desc, "Sources:\n" + "\n".join(f"- {s}" for s in srcs)]
    if script.get("safety_line"):
        parts.append(SAFETY_LINE)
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
    meta_parts = [script.get("meta_caption") or f"{script['title']}\n\n{first_para}"]
    if script.get("safety_line"):
        meta_parts.append(SAFETY_LINE)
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
