"""long_openings.py - intake checks for how an autopilot long video starts (reach fix, Dec 2026).

Why: the fridge long video kept only 29% of viewers past its first 10%. Viewers who come from a Short
expect the answer that Short promised, at once. So a long video is sent back unless:

  * scene 1 is a narrated flux or diagram scene (a picture of the answer), never a card;
  * the first line is 28 words or fewer, about 10 seconds read aloud, so the payoff comes first;
  * the first two scenes have no slow intro: no greeting, no "in this video", no "before we start",
    no glossary, no ask to subscribe;
  * the 2-second brand sting is off (`sting_after_scene: 0`) or comes after scene 3 or later, so it
    never cuts in right after the opening;
  * nothing anywhere asks for comments, likes, shares or tags (engagement bait).

The 8-minute rule is unchanged: autopilot.py still needs 1,350+ words and qc.py fails anything under 8:00.
"""
import re

FIRST_LINE_MAX = 28
SLOW_INTRO = ("welcome", "in this video", "in todays video", "today were going to", "today well",
              "before we start", "before we begin", "before we get into", "lets dive", "lets get started",
              "hey everyone", "hi everyone", "hello everyone", "subscribe", "a few words well use",
              "first some words")
BAIT = ("comment below", "drop a comment", "tag a friend", "like this video", "share this video",
        "watch till the end", "watch until the end", "wait for it", "smash that")


def _norm(text):
    return re.sub(r"[^a-z0-9 ]", "", " ".join(str(text or "").lower().replace("’", "'").split()).replace("'", ""))


def long_problems(script):
    """Reasons to send a long video back (empty list = fine)."""
    if script.get("format") != "long_video":
        return []
    why = []
    scenes = script.get("scenes") or []
    first = scenes[0] if scenes else {}
    line = first.get("narration") or ""
    if (first.get("visual") or {}).get("type") not in ("flux", "diagram") or not line.strip():
        why.append("long video must open on the answer: scene 1 is a narrated flux or diagram scene, not a card")
    n = len(line.split())
    if n > FIRST_LINE_MAX:
        why.append(f"first scene is {n} words; keep it to {FIRST_LINE_MAX} or fewer (about 10 seconds) and give the answer")
    opening = _norm(" ".join(sc.get("narration") or "" for sc in scenes[:2]))
    for p in SLOW_INTRO:
        if p in opening:
            why.append(f"slow intro in the first two scenes (\"{p}\"); start with the answer")
            break
    sting = script.get("sting_after_scene")
    try:
        sting = None if sting is None else int(sting)
    except (TypeError, ValueError):
        sting = None
    if sting is None or (sting != 0 and sting < 3):
        why.append("set sting_after_scene: 0 (no sting) or 3 or later, so the sting never follows the opening")
    spoken = _norm(" ".join(sc.get("narration") or "" for sc in scenes))
    for b in BAIT:
        if b in spoken:
            why.append(f"engagement bait in the narration (\"{b}\")")
            break
    return why
