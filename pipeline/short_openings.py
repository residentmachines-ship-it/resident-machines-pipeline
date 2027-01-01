"""short_openings.py - intake checks for how an autopilot Short starts and ends (reach fix, Dec 2026).

Why: on Instagram most viewers left within about 5 seconds (skip rate 53 to 94%) and YouTube Shorts were
40 to 75% viewed. So a Short has to show its answer at once and stay short:

  * scene 1 is the answer picture: a flux or diagram scene with narration, never a card, and its
    on-screen text is not just the title (no title card);
  * the first line is 20 words or fewer;
  * narration is 100 words or fewer in total (about 40 seconds with the AI voice; aim for 65 to 90,
    about 30 to 40 seconds with the 3-second source card);
  * optional `related_long: RM-L003` points the last scene to a long video on the same subject. That long
    video must already be live (PUBLISHED with a YouTube id), so a Short never points at nothing;
  * no engagement bait (asking for comments, likes, shares, tags or to "wait for it").

Each problem is a reason to send the Short back to the writer, like every other intake check.

Cartoon mix (config.yaml renderer: mixed and cartoon_scenes: true): Shorts with text slides lost viewers
fastest, so a Short may keep at most 1 narrated card scene without a Remotion kit block (a plain text
slide) and needs at least one cartoon scene. With either switch off this check
does nothing.
"""
import re

FIRST_LINE_MAX = 20
SHORT_MAX_WORDS = 100
BAIT = ("comment below", "drop a comment", "tag a friend", "like this video", "share this video",
        "follow for part", "watch till the end", "watch until the end", "wait for it", "link in bio",
        "smash that")


def _words(text):
    return len((text or "").split())


def _norm(text):
    return re.sub(r"[^a-z0-9 ]", "", " ".join(str(text or "").lower().split()))


def short_problems(script, cal_rows=None):
    """Reasons to send a Short back (empty list = fine). cal_rows: the calendar rows, for related_long."""
    if script.get("format") != "short":
        return []
    why = []
    scenes = script.get("scenes") or []
    first = scenes[0] if scenes else {}
    vtype = (first.get("visual") or {}).get("type")
    line = first.get("narration") or ""
    if vtype not in ("flux", "diagram") or not line.strip():
        why.append("Short must open on the answer picture: scene 1 is a narrated flux or diagram scene, not a card")
    if first.get("on_screen") and _norm(first.get("on_screen")) == _norm(script.get("title")):
        why.append("scene 1 shows the title as text (title card); show the answer instead")
    if _words(line) > FIRST_LINE_MAX:
        why.append(f"first line is {_words(line)} words; keep it to {FIRST_LINE_MAX} or fewer")
    total = sum(_words(sc.get("narration")) for sc in scenes)
    if total > SHORT_MAX_WORDS:
        why.append(f"Short narration is {total} words (about {total / 2.6:.0f} s); keep it to {SHORT_MAX_WORDS} "
                   f"or fewer, aim for 65 to 90 (30 to 40 s)")
    spoken = _norm(" ".join(sc.get("narration") or "" for sc in scenes))
    for b in BAIT:
        if b in spoken:
            why.append(f"engagement bait in the narration (\"{b}\")")
            break
    rel = script.get("related_long")
    if rel:
        row = next((r for r in (cal_rows or []) if r.get("id") == str(rel)), None)
        if not row or row.get("format") != "long_video":
            why.append(f"related_long {rel} is not a long video in the calendar")
        elif row.get("status") != "PUBLISHED" or not row.get("yt_post_id"):
            why.append(f"related_long {rel} is not live yet (status {row.get('status') or '-'})")
    return why


CARTOON = ("toon", "wrongright", "tally", "versus")
MAX_TEXT_SLIDES = 1   # ai-employe's simple-style plan: no text cards in Shorts, at most 1


def cartoon_on(cfg):
    cfg = cfg or {}
    return str(cfg.get("renderer", "classic")).strip().lower() == "mixed" and cfg.get("cartoon_scenes") is True


REAL = ("photo", "photovs")
# code-drawn pictures: fail Balu's realism check (Dec 31): cartoon scenes, drawn inside views and the drawn
# infographic kit scenes. reveal (a photo with highlights) and the realistic kinds stay.
DRAWN = ("toon", "tally", "versus", "inside", "number", "bars", "thermo", "cycle", "steps")
MAX_REAL_PHOTOS = 5   # about 35 min a photo on the free runner; reuse photos with from_scene / apart


def real_on(cfg):
    cfg = cfg or {}
    return str(cfg.get("renderer", "classic")).strip().lower() == "mixed" and cfg.get("realistic_scenes") is True


def is_realistic(script):
    lk = script.get("look")
    return isinstance(lk, dict) and lk.get("mode") == "realistic"


def realism_problems(script, cfg):
    """Realistic look: every picture is a photo; only chips, glow, big words and subtitles go on top."""
    if script.get("format") != "short" or not real_on(cfg) or not is_realistic(script):
        return []
    why = []
    scenes = script.get("scenes") or []
    slides = [i for i, sc in enumerate(scenes, 1) if (sc.get("visual") or {}).get("type") == "card"
              and (sc.get("narration") or "").strip() and not isinstance(sc.get("remotion"), dict)]
    if len(slides) > MAX_TEXT_SLIDES:
        why.append(f"{len(slides)} text slides (scenes {', '.join(map(str, slides))}); keep {MAX_TEXT_SLIDES} at most")
    kinds = []
    for i, sc in enumerate(scenes, 1):
        r = sc.get("remotion") if isinstance(sc.get("remotion"), dict) else {}
        k = r.get("scene")
        kinds.append(k)
        if k in DRAWN:
            why.append(f"scene {i}: {k} is a drawn picture; the realistic look takes photo scenes only")
        elif (sc.get("visual") or {}).get("type") == "diagram" and k not in REAL:
            why.append(f"scene {i}: a diagram is a drawn picture; use a photo scene")
    if not any(k in REAL for k in kinds):
        why.append("realistic look: the Short needs photo scenes")
    photos = {(sc.get("visual") or {}).get("prompt") for sc in scenes if (sc.get("visual") or {}).get("type") == "flux"}
    if len(photos) > MAX_REAL_PHOTOS:
        why.append(f"{len(photos)} different photos; keep {MAX_REAL_PHOTOS} at most and show one again with from_scene "
                   f"(each photo takes about 35 minutes to draw)")
    return why


def text_slide_problems(script, cfg):
    """Cartoon mix: no plain text slides in a Short (empty list = fine, or the cartoon mix is off)."""
    if is_realistic(script):
        return realism_problems(script, cfg)
    if script.get("format") != "short" or not cartoon_on(cfg):
        return []
    why = []
    scenes = script.get("scenes") or []
    slides = [i for i, sc in enumerate(scenes, 1) if (sc.get("visual") or {}).get("type") == "card"
              and (sc.get("narration") or "").strip() and not isinstance(sc.get("remotion"), dict)]
    if len(slides) > MAX_TEXT_SLIDES:
        why.append(f"{len(slides)} text slides (scenes {', '.join(map(str, slides))}); keep {MAX_TEXT_SLIDES} at most and "
                   f"draw the rest as cartoon scenes (toon, wrongright or tally)")
    kinds = [(sc.get("remotion") or {}).get("scene") for sc in scenes if isinstance(sc.get("remotion"), dict)]
    if not any(k in CARTOON for k in kinds):
        why.append("cartoon mix is on: the Short needs at least one cartoon scene (toon, wrongright or tally)")
    return why


OPENINGS = ("question", "wrong_way_first", "surprising_number", "close_up", "versus")


def opening_of(script):
    """What scene 1 actually opens with, as the cartoon `opening` names it (None if it fits none)."""
    scenes = script.get("scenes") or []
    if not scenes:
        return None
    first = scenes[0]
    r = first.get("remotion") if isinstance(first.get("remotion"), dict) else {}
    kind = r.get("scene")
    line = (first.get("narration") or "").strip()
    found = []
    if kind == "wrongright":
        found.append("wrong_way_first")
    if kind in ("tally", "number"):
        found.append("surprising_number")
    if kind == "toon" and r.get("zoom"):
        found.append("close_up")
    if kind in ("versus", "photovs"):
        found.append("versus")
    if kind == "photo" and r.get("move") in ("push_in", "turn"):
        found.append("close_up")
    if kind == "photo" and any(re.search(r"\d", str(w.get("text"))) for w in r.get("words") or []):
        found.append("surprising_number")
    sentence = re.split(r"(?<=[.!?])\s", line, maxsplit=1)[0] if line else ""
    if sentence.endswith("?"):
        found.append("question")
    return found


def style_problems(script, cfg):
    """Cartoon mix on: the Short names its look, and its opening is what scene 1 really does."""
    if script.get("format") != "short":
        return []
    if real_on(cfg) and not cartoon_on(cfg) and not is_realistic(script):
        return ["realistic look is on: set look: {mode: realistic, grade, opening} (no-template rule)"]
    real = is_realistic(script)
    if not (real_on(cfg) if real else cartoon_on(cfg)):
        return []
    name, key = ("look", "grade") if real else ("cartoon", "palette")
    c = script.get(name) if isinstance(script.get(name), dict) else {}
    why = []
    for k in (key, "opening"):
        if not c.get(k):
            why.append(f"{'realistic look' if real else 'cartoon mix'} is on: set {name}: {k} (no-template rule)")
    op = c.get("opening")
    if op and op not in opening_of(script):
        why.append(f"{name} opening is {op}, but scene 1 does not open that way")
    uses_vs = any(isinstance(sc.get("remotion"), dict) and sc["remotion"].get("scene") in ("versus", "photovs")
                  for sc in script.get("scenes") or [])
    if uses_vs and script.get("hook_type") != "comparison":
        why.append("vs scenes are for comparison topics only (hook_type: comparison)")
    return why
