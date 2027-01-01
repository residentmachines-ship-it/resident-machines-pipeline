"""remotion_scenes.py ITEM [--want --github-output FILE] - Remotion kit scenes for `renderer: mixed`.

A scene may carry a `remotion:` block next to its normal `visual:` (see SCRIPT_FORMAT.md). With
config.yaml `renderer: mixed`, this step renders those scenes with the Remotion kit in remotion/
and assemble.py uses the clips in place of the classic picture. Everything else (voice, captions,
music, loudness, uploads) stays as it is. With `renderer: classic` (the default), with a long video
(phase 1 is Shorts only), or when anything here fails, the scene is drawn the classic way from its
`visual:` block, so a Remotion problem can never stop a render.

Test runs can force mixed for TEST- items only (env REMOTION_TEST=true from render.yml's test input).

Cartoon mix (toon, wrongright, tally): flat machines with faces, wrong way then right way, numbers as
countable objects. They also need config.yaml `cartoon_scenes: true` (default off); with it off those
blocks are skipped and the scene uses its classic `visual:`.

Writes work/ITEM/remotion/remotion.json: {"scenes": {"<index>": "clips/scene_NN.mp4"}} for the
scenes that rendered with exactly the right number of frames. Prints ids, counts and timings only.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import zlib

from pipeline import motion
from pipeline.common import (FONTS, FORMATS, ROOT, PipelineError, is_test, item_dir, load_item_script, log, read_json,
                             timeline, write_json)

FPS = 30
CARTOON = ("toon", "wrongright", "tally", "versus")   # cartoon mix: only with config.yaml cartoon_scenes: true
REAL = ("photo", "photovs", "inside")                  # realistic look: only with config.yaml realistic_scenes: true
REAL_VARIANT = {"tally": "rtally", "wrongright": "rwrongright"}   # drawn realistic in a realistic video
GRADES = ("daylight", "warm", "cool", "golden", "crisp")
FOCUS = ("ring", "spotlight", "bracket")
CAMERAS = ("push_in", "pan", "tilt", "pull_out", "turn")
GLOWS = ("heat", "current", "water", "light")
SUBJECTS = ("wire", "fuse", "pipe")
INSIDE_EVENTS = ("flow", "heat", "melt", "cloudy", "sense")
KIT = ("number", "bars", "thermo", "cycle", "steps", "reveal") + CARTOON + REAL
# Must match remotion/src/kit/toon/parts.tsx (tests/test_cartoon.py checks both lists).
MACHINES = ("dishwasher", "fridge", "washer", "water_heater", "ac_unit", "toilet", "bulb", "panel", "fuse_box", "box")
MOODS = ("calm", "happy", "worried", "tired", "confused", "proud")   # mild only: no shocked or scared faces
EFFECTS = ("heat", "cold", "water", "bubbles", "air", "steam", "glow", "sparkle", "current", "rings")
ICONS = ("drop", "jug", "bolt", "flame", "snow", "clock", "plate", "shirt", "bulb", "leaf", "house")
# The per-video look (no-template rule): a script-level `cartoon:` block picks these; anything left out is
# picked from the id. Names must match remotion/src/kit/toon/parts.tsx (tests/test_cartoon.py checks).
PALETTES = ("sunny", "citrus", "ocean", "sorbet", "meadow")   # 3 bright colours each; navy stays for the end card
OPENINGS = ("question", "wrong_way_first", "surprising_number", "close_up", "versus")
POINTERS = ("arrow", "wand", "ring")
FACES = ("round", "dots", "wide")
TRANSITIONS = ("pop", "slide", "wipe")
STYLE_KEYS = {"palette": PALETTES, "opening": OPENINGS, "pointer": POINTERS, "face": FACES, "transition": TRANSITIONS}
REAL_KEYS = {"grade": GRADES, "opening": OPENINGS, "focus": FOCUS, "camera": CAMERAS, "transition": TRANSITIONS}
PARTS = {                         # where a pointer can tap or the camera can zoom (parts.tsx PARTS)
    "dishwasher": ("buttons", "display", "handle", "door"),
    "fridge": ("freezer", "door", "handle"),
    "washer": ("door", "knob", "panel"),
    "water_heater": ("hot_pipe", "cold_pipe", "tank", "burner"),
    "ac_unit": ("fan", "grille", "top"),
    "toilet": ("tank", "lever", "bowl", "base"),
    "bulb": ("glass", "base"),
    "panel": ("breakers", "switch", "door"),
    "fuse_box": ("fuses", "door"),
    "box": ("top", "front"),
}
BEAT_GAP = 1.8                    # longest quiet stretch in a cartoon scene before a beat is added (seconds)
REMOTION_DIR = ROOT / "remotion"
MAX_TEXT = 40


# ---------------------------------------------------------------- script checks (called by validate_script)

def _need(cond, idx, msg):
    if not cond:
        raise PipelineError(f"scene {idx}: remotion: {msg}")


def _timed(el, idx, narration, what):
    """An element is timed by `cue` (words spoken in this scene), `start` (seconds) or neither (in order).
    (`start`, not `at`: in the kit `at` is a part's position, as in diagram scenes.)"""
    if el.get("cue") is not None:
        _need(motion.cue_in_text(el["cue"], narration), idx, f"{what} cue is not spoken in this scene")
    if el.get("start") is not None:
        _need(isinstance(el["start"], (int, float)) and el["start"] >= 0, idx, f"{what} start must be seconds")


def _text(v, idx, what, n=MAX_TEXT):
    _need(isinstance(v, str) and 0 < len(v) <= n, idx, f"{what} must be text of {n} characters or fewer")


def _pt(p, idx, what, lo=0.0, hi=1.0):
    _need(isinstance(p, (list, tuple)) and len(p) == 2 and all(isinstance(c, (int, float)) and lo <= c <= hi for c in p),
          idx, f"{what} must be [x, y] fractions between {lo} and {hi}")


def validate_block(sc, idx, fmt):
    r = sc.get("remotion")
    _need(isinstance(r, dict), idx, "must be a mapping")
    kind = r.get("scene")
    _need(kind in KIT, idx, "scene must be one of " + ", ".join(KIT))
    _need(r.get("layout") in (None, "A", "B"), idx, "layout must be A or B")
    narr = sc.get("narration") or ""
    if r.get("title") is not None:
        _text(r["title"], idx, "title", 48)
    if r.get("title_cue") is not None:
        _need(motion.cue_in_text(r["title_cue"], narr), idx, "title_cue is not spoken in this scene")
    if kind in CARTOON + REAL:
        if r.get("bg") is not None:
            _need(r["bg"] in (1, 2, 3), idx, "bg must be 1, 2 or 3 (a colour of the video's palette)")
        words = r.get("words") or []
        _need(len(words) <= 6, idx, "words takes 6 entries or fewer")
        for w in words:
            _text(w.get("text"), idx, "words text", 18)
            _need(len(str(w["text"]).split()) <= 3, idx, "words text is 1 to 3 words")
            _timed(w, idx, narr, "words")
    if kind == "number":
        _text(str(r.get("value", "")), idx, "value", 14)
        c = r.get("count")
        if c is not None:
            _need(isinstance(c, dict) and all(isinstance(c.get(k), (int, float)) for k in ("from", "to")), idx,
                  "count needs numbers from and to")
        if r.get("note") is not None:
            _text(r["note"], idx, "note")
        _timed(r, idx, narr, "value")
    elif kind == "bars":
        bars = r.get("bars") or []
        _need(2 <= len(bars) <= 4, idx, "bars needs 2 to 4 bars")
        for b in bars:
            _text(b.get("label"), idx, "bar label", 24)
            _need(isinstance(b.get("value"), (int, float)) and b["value"] >= 0, idx, "bar value must be a number 0 or more")
            _timed(b, idx, narr, "bar")
    elif kind == "thermo":
        items = r.get("items") or []
        _need(1 <= len(items) <= 3, idx, "thermo needs 1 to 3 items")
        _need(all(isinstance(r.get(k), (int, float)) for k in ("min", "max")) and r["min"] < r["max"], idx,
              "thermo needs numbers min < max")
        for it in items:
            _text(it.get("label"), idx, "item label", 24)
            _need(isinstance(it.get("temp"), (int, float)) and r["min"] <= it["temp"] <= r["max"], idx,
                  "item temp must be a number between min and max")
            _timed(it, idx, narr, "item")
    elif kind == "cycle":
        parts, links = r.get("parts") or [], r.get("links") or []
        _need(2 <= len(parts) <= 6, idx, "cycle needs 2 to 6 parts")
        names = set()
        for p in parts:
            _text(p.get("name"), idx, "part name", 18)
            _pt(p.get("at"), idx, "part at", 0.12, 0.88)
            _need(p["at"][1] <= 0.58 if fmt == "short" else True, idx, "part sits too low (captions)")
            names.add(p["name"])
            _timed(p, idx, narr, "part")
        _need(1 <= len(links) <= 8, idx, "cycle needs 1 to 8 links")
        for ln in links:
            _need(ln.get("from") in names and ln.get("to") in names, idx, "link from/to must name parts")
            for v in ln.get("via") or []:
                _pt(v, idx, "link via", 0.05, 0.95)
            _timed(ln, idx, narr, "link")
    elif kind == "steps":
        steps = r.get("steps") or []
        _need(2 <= len(steps) <= 5, idx, "steps needs 2 to 5 steps")
        for st in steps:
            _text(st.get("text"), idx, "step text", 44)
            _timed(st, idx, narr, "step")
    elif kind == "toon":
        _need(r.get("machine") in MACHINES, idx, "machine must be one of " + ", ".join(MACHINES))
        moods = r.get("moods") or []
        _need(1 <= len(moods) <= 4, idx, "toon needs 1 to 4 moods")
        for m in moods:
            _need(isinstance(m, dict) and m.get("mood") in MOODS, idx, "mood must be one of " + ", ".join(MOODS))
            _timed(m, idx, narr, "mood")
        say = r.get("say") or []
        _need(len(say) <= 3, idx, "toon takes 3 speech bubbles or fewer")
        for b in say:
            _text(b.get("text"), idx, "say text", 32)
            _timed(b, idx, narr, "say")
        for key, most in (("points", 4), ("zoom", 2)):
            lst = r.get(key) or []
            _need(len(lst) <= most, idx, f"toon takes {most} {key} or fewer")
            for q in lst:
                _need(isinstance(q, dict) and q.get("part") in PARTS.get(r.get("machine"), ()), idx,
                      f"{key} part must be one of " + ", ".join(PARTS.get(r.get("machine"), ())))
                _timed(q, idx, narr, key)
        fx = r.get("effects") or []
        _need(len(fx) <= 3, idx, "toon takes 3 effects or fewer")
        for e in fx:
            _need(isinstance(e, dict) and e.get("kind") in EFFECTS, idx, "effect kind must be one of " + ", ".join(EFFECTS))
            _timed(e, idx, narr, "effect")
    elif kind == "wrongright":
        _need(r.get("machine", "box") in MACHINES, idx, "machine must be one of " + ", ".join(MACHINES))
        if r.get("from_scene") is not None:
            _need(isinstance(r["from_scene"], int) and r["from_scene"] >= 1, idx, "from_scene is the number of a flux scene")
        if isinstance(r.get("wrong"), dict) and r["wrong"].get("point") is not None:
            _pt(r["wrong"]["point"], idx, "cross point (put it on the mistake itself)", 0.15, 0.85)
        for side in ("wrong", "right"):
            el = r.get(side)
            _need(isinstance(el, dict), idx, f"wrongright needs {side}: {{text, cue}}")
            _text(el.get("text"), idx, f"{side} text", 40)
            _timed(el, idx, narr, side)
        w, g = r["wrong"].get("cue"), r["right"].get("cue")
        if w is not None and g is not None:
            _need(motion_pos(g, narr) > motion_pos(w, narr), idx, "the right way must be spoken after the wrong way")
    elif kind == "photo":
        _from_or_flux(sc, r, idx)
        _photo_extras(r, idx, narr)
    elif kind == "photovs":
        _from_or_flux(sc, r, idx)
        _need(isinstance(r.get("right_scene"), int) and r["right_scene"] >= 1, idx, "photovs needs right_scene: the scene whose picture is the right side")
        for side in ("left", "right"):
            sd = r.get(side)
            _need(isinstance(sd, dict), idx, f"photovs needs {side}: {{label}}")
            _text(sd.get("label"), idx, f"{side} label", 14)
            _timed(sd, idx, narr, side)
            for ln in sd.get("lines") or []:
                _text(ln.get("text"), idx, "photovs line", 24)
                _timed(ln, idx, narr, "photovs line")
        if r.get("vs_cue") is not None:
            _need(motion.cue_in_text(r["vs_cue"], narr), idx, "vs_cue is not spoken in this scene")
    elif kind == "inside":
        _need(r.get("subject") in SUBJECTS, idx, "inside subject must be one of " + ", ".join(SUBJECTS))
        evs = r.get("events") or []
        _need(1 <= len(evs) <= 4, idx, "inside needs 1 to 4 events")
        for e in evs:
            _need(isinstance(e, dict) and e.get("kind") in INSIDE_EVENTS, idx, "event kind must be one of " + ", ".join(INSIDE_EVENTS))
            _timed(e, idx, narr, "event")
        if r.get("backdrop") is not None:
            _need(isinstance(r["backdrop"], int) and r["backdrop"] >= 1, idx, "backdrop is the number of a flux scene")
    elif kind == "versus":
        for side in ("left", "right"):
            sd = r.get(side)
            _need(isinstance(sd, dict), idx, f"versus needs {side}: {{machine, label}}")
            _need(sd.get("machine") in MACHINES, idx, "machine must be one of " + ", ".join(MACHINES))
            _text(sd.get("label"), idx, f"{side} label", 14)
            _timed(sd, idx, narr, side)
            lines = sd.get("lines") or []
            _need(len(lines) <= 3, idx, f"versus {side} takes 3 lines or fewer")
            for ln in lines:
                _text(ln.get("text"), idx, "versus line", 24)
                _timed(ln, idx, narr, "versus line")
            for m in sd.get("moods") or []:
                _need(isinstance(m, dict) and m.get("mood") in MOODS, idx, "mood must be one of " + ", ".join(MOODS))
                _timed(m, idx, narr, "mood")
        if r.get("vs_cue") is not None:
            _need(motion.cue_in_text(r["vs_cue"], narr), idx, "vs_cue is not spoken in this scene")
    elif kind == "tally":
        groups = r.get("groups") or []
        _need(1 <= len(groups) <= 2, idx, "tally needs 1 or 2 groups")
        for g in groups:
            v = g.get("value")
            _need(isinstance(v, (int, float)) and not isinstance(v, bool) and 0.5 <= v <= 30 and float(v * 2).is_integer(),
                  idx, "tally value must be 0.5 to 30 in steps of 0.5 (use each: for bigger numbers)")
            if g.get("display") is not None:
                _text(str(g["display"]), idx, "group display", 8)
            _need(g.get("icon") in ICONS, idx, "icon must be one of " + ", ".join(ICONS))
            _text(g.get("label"), idx, "group label", 28)
            _timed(g, idx, narr, "group")
        if r.get("each") is not None:
            _text(r["each"], idx, "each", 36)
    elif kind == "reveal":
        _need((sc.get("visual") or {}).get("type") == "flux", idx, "reveal works on a flux scene (it reveals its picture)")
        hs = r.get("highlights") or []
        _need(1 <= len(hs) <= 3, idx, "reveal needs 1 to 3 highlights")
        for h in hs:
            _text(h.get("text"), idx, "highlight text", 28)
            _pt(h.get("point"), idx, "highlight point", 0.1, 0.9)
            _timed(h, idx, narr, "highlight")


def motion_pos(cue, narration):
    """Word position where a cue is first spoken (-1 if it isn't)."""
    c, n = motion.norm_words(cue), motion.norm_words(narration)
    return next((i for i in range(len(n) - len(c) + 1) if c and n[i:i + len(c)] == c), -1)


# ---------------------------------------------------------------- mode

def mode(cfg, item):
    if os.environ.get("REMOTION_TEST", "").lower() == "true" and is_test(item):
        return "mixed"
    m = str((cfg or {}).get("renderer", "classic")).strip().lower()
    return m if m in ("classic", "mixed") else "classic"


def cartoon(cfg, item):
    """Cartoon mix scenes (toon, wrongright, tally): config.yaml cartoon_scenes: true, off by default.
    Test runs turn them on for TEST- items only, with the same remotion_test switch as the rest of the kit."""
    if os.environ.get("REMOTION_TEST", "").lower() == "true" and is_test(item):
        return True
    return (cfg or {}).get("cartoon_scenes") is True


def realistic(cfg, item):
    """Realistic look scenes (photo, photovs, inside, and tally/wrongright drawn realistic): config.yaml
    realistic_scenes: true, off by default. Test runs turn them on for TEST- items, as for the cartoon mix."""
    if os.environ.get("REMOTION_TEST", "").lower() == "true" and is_test(item):
        return True
    return (cfg or {}).get("realistic_scenes") is True


def usable(sc, cfg, item, s=None):
    r = sc.get("remotion")
    if not r:
        return False
    kind = r.get("scene")
    if kind in REAL:
        return realistic(cfg, item)
    if kind in REAL_VARIANT and s is not None and realistic_look(s):
        return realistic(cfg, item)
    return kind not in CARTOON or cartoon(cfg, item)


def wanted(s, cfg, item):
    if mode(cfg, item) != "mixed":
        return False
    if s["format"] != "short":
        return False  # phase 1: Shorts only; long videos stay classic
    return any(usable(sc, cfg, item, s) for sc in s["scenes"])


# ---------------------------------------------------------------- props

def pick_layout(item, index, block):
    if block.get("layout") in ("A", "B"):
        return block["layout"]
    return "A" if zlib.crc32(f"{item}:{index}".encode()) % 2 == 0 else "B"


def _when(el, words, k, count, dur, start=0.3):
    if el.get("cue") is not None:
        t = motion.cue_time(el["cue"], words)
        if t is not None:
            return round(max(0.0, t), 3)
    if el.get("start") is not None:
        return float(el["start"])
    span = dur * 0.6
    return round(start + (span * k / max(1, count - 1) if count > 1 else 0.0), 3)


CAPTION_BAND = (0.6, 0.73)   # where the word-box subtitles sit, as a fraction of the height


def clear_of_captions(pt):
    """A chip in the subtitle band is hidden by the subtitles (seen on TEST-SHORT-007): lift it above."""
    x, y = pt
    return [x, round(CAPTION_BAND[0] - 0.05, 3)] if CAPTION_BAND[0] <= y <= CAPTION_BAND[1] else [x, y]


def scene_props(item, s, sc, index, words, dur, frames, image=None):
    """Remotion props for one scene. words: [{text, start}] with start in seconds from the scene start."""
    r = sc["remotion"]
    kind = r["scene"]
    W, H = FORMATS[s["format"]]["w"], FORMATS[s["format"]]["h"]
    spec = {}
    if r.get("title"):
        spec["title"] = r["title"]
        t = motion.cue_time(r["title_cue"], words) if r.get("title_cue") else None
        spec["title_t"] = round(t, 3) if t is not None else 0.1

    def timed(lst):
        return [dict({k: v for k, v in el.items() if k not in ("cue", "start")}, t=_when(el, words, k, len(lst), dur))
                for k, el in enumerate(lst)]

    if kind == "number":
        spec.update(value=str(r["value"]), t=_when(r, words, 0, 1, dur))
        for k in ("count", "note", "color"):
            if r.get(k) is not None:
                spec[k] = r[k]
        if r.get("note") is not None:
            spec["note_t"] = round(spec["t"] + 1.2, 3)
    elif kind == "bars":
        spec.update(bars=timed(r["bars"]))
        for k in ("unit", "max"):
            if r.get(k) is not None:
                spec[k] = r[k]
    elif kind == "thermo":
        spec.update(items=timed(r["items"]), min=r["min"], max=r["max"])
        if r.get("unit"):
            spec["unit"] = r["unit"]
    elif kind == "cycle":
        spec.update(parts=timed(r["parts"]), links=timed(r["links"]))
    elif kind == "steps":
        spec.update(steps=timed(r["steps"]))
    elif kind == "toon":
        moods = timed(r["moods"])
        if r["moods"][0].get("cue") is None and r["moods"][0].get("start") is None:
            moods[0]["t"] = 0.0  # the first mood is the face from the start
        spec.update(machine=r["machine"], moods=moods)
        if r.get("say"):
            spec["say"] = timed(r["say"])
        if r.get("effects"):
            spec["effects"] = timed(r["effects"])
        if r.get("spin") is not None:
            spec["spin"] = bool(r["spin"])
        for key in ("points", "zoom"):
            if r.get(key):
                spec[key] = timed(r[key])
    elif kind == "wrongright":
        w, g = timed([r["wrong"], r["right"]])
        if g["t"] < w["t"] + 0.8:
            g["t"] = round(min(dur - 0.5, w["t"] + 0.8), 3)  # the right way always comes after the wrong way
        spec.update(machine=r.get("machine", "box"), wrong=w, right=g)
    elif kind == "versus":
        sides = timed([r["left"], r["right"]])
        for sd, src in zip(sides, (r["left"], r["right"])):
            if src.get("lines"):
                sd["lines"] = timed(src["lines"])
            if src.get("moods"):
                sd["moods"] = timed(src["moods"])
                if src["moods"][0].get("cue") is None and src["moods"][0].get("start") is None:
                    sd["moods"][0]["t"] = 0.0
        t_vs = motion.cue_time(r["vs_cue"], words) if r.get("vs_cue") else None
        spec.update(left=sides[0], right=sides[1],
                    vs_t=round(t_vs, 3) if t_vs is not None else round(min(sides[1]["t"], 0.6), 3))
    elif kind == "tally":
        spec.update(groups=timed(r["groups"]))
        if r.get("each"):
            spec["each"] = r["each"]
    elif kind == "reveal":
        spec.update(image=image, highlights=timed(r["highlights"]))
    elif kind == "photo":
        spec.update(image=image, dur=round(dur, 3))
        for key in ("focus", "glow", "chips"):
            if r.get(key):
                spec[key] = timed(r[key])
        if r.get("apart"):
            ap = timed([r["apart"]])[0]
            spec["apart"] = {"image": f"plate_{int(r['apart']['from_scene']):02d}.png", "t": ap["t"]}
            if r["apart"].get("secs"):
                spec["apart"]["secs"] = float(r["apart"]["secs"])
        for c in spec.get("chips") or []:
            if not c.get("pin"):   # a pinned chip keeps its dot on the part; the label is lifted in Chip
                c["point"] = clear_of_captions(c["point"])
        if r.get("move"):
            spec["move"] = r["move"]
    elif kind == "photovs":
        sides = timed([r["left"], r["right"]])
        for sd, src in zip(sides, (r["left"], r["right"])):
            if src.get("lines"):
                sd["lines"] = timed(src["lines"])
        sides[0]["image"], sides[1]["image"] = image, f"plate_{int(r['right_scene']):02d}.png"
        t_vs = motion.cue_time(r["vs_cue"], words) if r.get("vs_cue") else None
        spec.update(left=sides[0], right=sides[1], dur=round(dur, 3),
                    vs_t=round(t_vs, 3) if t_vs is not None else round(min(sides[1]["t"], 0.6), 3))
    elif kind == "inside":
        spec.update(subject=r["subject"], events=timed(r["events"]), dur=round(dur, 3))
    out_kind = kind
    if kind in REAL_VARIANT and realistic_look(s):
        out_kind = REAL_VARIANT[kind]
        spec["dur"] = round(dur, 3)
        if kind == "wrongright":
            spec.pop("machine", None)
            if image:
                spec["image"] = image
    if kind in ("inside", "tally") and r.get("backdrop"):
        spec["backdrop"] = f"plate_{int(r['backdrop']):02d}.png"
    if kind in CARTOON + REAL:
        cartoon_extras(item, s, r, index, spec, timed, dur)
    return {"kind": out_kind, "layout": pick_layout(item, index, r), "width": W, "height": H, "frames": int(frames),
            "seed": f"{item}:{index}", "pillar": s.get("pillar") or "", "spec": spec}


def _from_or_flux(sc, r, idx):
    """A photo scene shows its own FLUX picture, or (from_scene: N) the picture of an earlier flux scene, so
    one picture (about 35 minutes on the free runner) can serve several scenes."""
    if r.get("from_scene") is not None:
        _need(isinstance(r["from_scene"], int) and r["from_scene"] >= 1, idx, "from_scene is the number of a flux scene")
    else:
        _need((sc.get("visual") or {}).get("type") == "flux", idx, "a photo scene needs a flux picture or from_scene")


def _photo_extras(r, idx, narr):
    for f in r.get("focus") or []:
        _pt(f.get("point"), idx, "focus point", 0.08, 0.92)
        if f.get("size") is not None:
            _need(isinstance(f["size"], (int, float)) and 0.05 <= f["size"] <= 0.3, idx, "focus size is 0.05 to 0.3 of the width")
        _timed(f, idx, narr, "focus")
    _need(len(r.get("focus") or []) <= 3, idx, "photo takes 3 focus marks or fewer")
    glows = r.get("glow") or []
    _need(len(glows) <= 2, idx, "photo takes 2 glows or fewer")
    for g in glows:
        _need(g.get("kind") in GLOWS, idx, "glow kind must be one of " + ", ".join(GLOWS))
        path = g.get("path") or []
        _need(1 <= len(path) <= 6, idx, "glow path is 1 to 6 points")
        for pt in path:
            _pt(pt, idx, "glow point", 0.05, 0.95)
        _timed(g, idx, narr, "glow")
    if r.get("move") is not None:
        _need(r["move"] in CAMERAS, idx, "move must be one of " + ", ".join(CAMERAS))
    if r.get("apart") is not None:   # pull-apart depth view: scene N's outside photo opens onto this photo
        ap = r["apart"]
        _need(isinstance(ap, dict) and isinstance(ap.get("from_scene"), int) and ap["from_scene"] >= 1, idx,
              "apart needs from_scene: the scene whose outside photo opens")
        if ap.get("secs") is not None:
            _need(isinstance(ap["secs"], (int, float)) and 0.6 <= ap["secs"] <= 3, idx, "apart secs is 0.6 to 3")
        _timed(ap, idx, narr, "apart")
    chips = r.get("chips") or []
    _need(len(chips) <= 3, idx, "photo takes 3 chips or fewer")
    for c in chips:
        _text(c.get("text"), idx, "chip text", 18)
        _pt(c.get("point"), idx, "chip point", 0.08, 0.92)
        _need(c.get("side") in (None, "left", "right"), idx, "chip side is left or right")
        _need(c.get("pin") in (None, True, False), idx, "chip pin is true or false")
        _timed(c, idx, narr, "chip")


def look_block(s):
    """The script's look block: `look:` (realistic or cartoon) or the older `cartoon:`."""
    for key in ("look", "cartoon"):
        if isinstance(s.get(key), dict):
            return s[key]
    return {}


def realistic_look(s):
    return look_block(s).get("mode") == "realistic"


def validate_style(s):
    """The script-level `cartoon:` block. Bad values are dropped (never a reason to reject the script)."""
    key = "look" if s.get("look") is not None else "cartoon"
    c = s.get(key)
    if c is None:
        return []
    if not isinstance(c, dict):
        s.pop(key)
        return [f"{key}: must be a mapping"]
    keys = REAL_KEYS if c.get("mode") == "realistic" else STYLE_KEYS
    bad = []
    for k in list(c):
        if k == "mode":
            if c[k] not in ("realistic", "cartoon"):
                bad.append(f"{key}: mode {c[k]!r} unknown")
                c.pop(k)
            continue
        if k not in keys or c[k] not in keys[k]:
            bad.append(f"{key}: {k} {c[k]!r} unknown")
            c.pop(k)
    return bad


def style_for(item, s):
    """The video's look: what the script says, else picked from the id (each choice from its own hash)."""
    c = look_block(s)
    out = {}
    for k, opts in (REAL_KEYS if c.get("mode") == "realistic" else STYLE_KEYS).items():
        v = c.get(k)
        out[k] = v if v in opts else opts[zlib.crc32(f"{item}:{k}".encode()) % len(opts)]
    return out


def pick_slot(item, index, block):
    """One palette colour per scene: given (bg: 1-3), or rotated so neighbouring scenes always differ."""
    if block.get("bg") in (1, 2, 3):
        return block["bg"] - 1
    return (zlib.crc32(item.encode()) + index) % 3


def event_times(spec):
    out = []
    for key in ("words", "moods", "say", "effects", "points", "zoom", "focus", "glow", "events", "chips"):
        out += [e["t"] for e in spec.get(key) or [] if isinstance(e, dict) and "t" in e]
    for key in ("wrong", "right", "left"):
        if isinstance(spec.get(key), dict):
            out.append(spec[key]["t"])
            out += [e["t"] for e in spec[key].get("lines") or []]
    if "vs_t" in spec:
        out.append(spec["vs_t"])
    for g in spec.get("groups") or []:
        n = max(1, int(-(-g["value"] // 1)))
        spread = min(2.2, 0.1 * n + 0.4)
        out += [g["t"] + spread * k / n for k in range(n)]   # each object popping in counts
    return sorted(out)


def beats(times, dur, gap=BEAT_GAP):
    """Small punch-ins so nothing sits still for more than about 1.8 seconds."""
    pts = [0.0] + [t for t in times if 0 <= t <= dur] + [dur]
    out = []
    for a, b in zip(pts, pts[1:]):
        t = a + gap
        while t < b - 0.6:
            out.append(round(t, 3))
            t += gap
    return out


def cartoon_extras(item, s, r, index, spec, timed, dur):
    st = style_for(item, s)
    if realistic_look(s):
        spec["style"] = {"mode": "real", "grade": st["grade"], "focus": st["focus"], "camera": st["camera"],
                         "transition": st["transition"]}
    else:
        spec["style"] = {"palette": st["palette"], "slot": pick_slot(item, index, r), "transition": st["transition"],
                         "pointer": st["pointer"], "face": st["face"]}
    if r.get("words"):
        words = timed(r["words"])
        if r["words"][0].get("cue") is None and r["words"][0].get("start") is None:
            words[0]["t"] = 0.0
        spec["words"] = words
        spec.pop("title", None)   # the big words take the title's place
    spec["beats"] = beats(event_times(spec), dur)


def plan(item, s, tts, d, cfg=None):
    """One job entry per Remotion scene: (index, frames, props, plate source or None)."""
    segs, _ = timeline(s, tts)
    out = []
    for g in segs:
        if g["kind"] != "scene":
            continue
        sc = s["scenes"][g["index"] - 1]
        if not sc.get("remotion"):
            continue
        if not usable(sc, cfg, item, s):
            log(f"{item}: scene {g['index']}: cartoon or realistic scenes are off, classic picture used")
            continue
        f0, f1 = round(g["start"] * FPS), round((g["start"] + g["duration"]) * FPS)
        words = [dict(w, start=w["start"] - g["start"]) for w in g["words"]]
        r = sc["remotion"]
        kind = r["scene"]
        need = []          # scene numbers whose picture this scene shows
        own = int(r.get("from_scene") or g["index"])
        if kind == "reveal":
            need.append(g["index"])
        if kind in ("photo", "photovs") or (kind == "wrongright" and realistic_look(s)):
            need.append(own)
        if kind == "photovs":
            need.append(int(r["right_scene"]))
        if kind == "photo" and isinstance(r.get("apart"), dict):
            need.append(int(r["apart"]["from_scene"]))
        if kind in ("inside", "tally") and r.get("backdrop"):
            need.append(int(r["backdrop"]))
        plates, missing = [], False
        for n in need:
            src = picture_of(d, n)
            if src is None:
                missing = True
                break
            plates.append((src, f"plate_{n:02d}.png"))
        if missing:
            log(f"{item}: scene {g['index']}: a picture it needs is missing, classic picture used")
            continue
        image = f"plate_{own:02d}.png" if own in need and kind != "reveal" else (
            f"plate_{g['index']:02d}.png" if kind == "reveal" else None)
        props = scene_props(item, s, sc, g["index"], words, g["duration"], f1 - f0, image)
        out.append((g["index"], f1 - f0, props, plates[0][0] if kind == "reveal" else (plates or None)))
    return out


def picture_of(d, n):
    for name in (f"scene_{n:02d}_plate.png", f"scene_{n:02d}.png"):
        if (d / "images" / name).exists():
            return d / "images" / name
    return None


# ---------------------------------------------------------------- render

def frame_count(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                        "stream=nb_read_frames", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        return int(p.stdout.strip())
    except ValueError:
        return -1


def normalise(src, dst, frames, log_path):
    """Same encoding as assemble.segment_video, so the concat step treats it like any other segment."""
    with open(log_path, "a") as lf:
        subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", "-i", str(src), "-vf",
                        "fps=30,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-frames:v", str(frames),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-colorspace", "bt709",
                        "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "15360", "-an",
                        str(dst)], stdout=lf, stderr=lf, check=True)


def render(item):
    d = item_dir(item)
    s = load_item_script(item)
    cfg = read_json(d / "config.json") if (d / "config.json").exists() else {}
    rd = d / "remotion"
    if rd.exists():
        shutil.rmtree(rd)
    rd.mkdir()
    write_json(rd / "remotion.json", {"scenes": {}})
    if not wanted(s, cfg, item):
        log(f"{item}: remotion: not used (renderer {mode(cfg, item)}, format {s['format']})")
        return
    if not (REMOTION_DIR / "node_modules").exists():
        raise PipelineError("remotion packages are not installed; classic pictures used")
    jobs = plan(item, s, read_json(d / "tts.json"), d, cfg)
    if not jobs:
        log(f"{item}: remotion: no scenes to render")
        return
    from pipeline.images import background
    pub = rd / "public"
    pub.mkdir()
    for f in FONTS.glob("Inter-*.otf"):
        shutil.copy(f, pub / f.name)
    fmt = FORMATS[s["format"]]
    background(fmt["w"], fmt["h"]).save(pub / "bg.png")
    raw, clips = rd / "raw", rd / "clips"
    raw.mkdir()
    clips.mkdir()
    entries = []
    for index, frames, props, plate in jobs:
        if isinstance(plate, list):
            for src, name in plate:
                shutil.copy(src, pub / name)
        elif plate is not None:
            shutil.copy(plate, pub / props["spec"]["image"])
        entries.append({"out": str(raw / f"scene_{index:02d}.mp4"), "props": props})
    write_json(rd / "job.json", {"public_dir": str(pub), "scenes": entries})
    t0 = time.time()
    p = subprocess.run(["node", str(REMOTION_DIR / "render.mjs"), str(rd / "job.json"), str(rd / "results.json")],
                       cwd=REMOTION_DIR, capture_output=True, text=True, timeout=3600)
    for line in p.stdout.splitlines():
        if line.startswith("remotion:"):
            log(f"{item}: {line}")
    if p.returncode != 0:
        (rd / "node.log").write_text(p.stdout[-4000:] + "\n" + p.stderr[-4000:])
        raise PipelineError(f"remotion render exited {p.returncode}; classic pictures used")
    done = {}
    for index, frames, props, _ in jobs:
        src = raw / f"scene_{index:02d}.mp4"
        if not src.exists():
            continue
        dst = clips / f"scene_{index:02d}.mp4"
        normalise(src, dst, frames, rd / "ffmpeg.log")
        n = frame_count(dst)
        if n == frames:
            done[str(index)] = f"clips/{dst.name}"
        else:
            log(f"{item}: remotion: scene {index} has {n} frames, needs {frames}; classic picture used")
    write_json(rd / "remotion.json", {"scenes": done, "seconds": round(time.time() - t0, 1),
                                      "layouts": {str(i): pr["kind"] + "/" + pr["layout"] for i, _, pr, _ in jobs}})
    log(f"{item}: remotion: {len(done)} of {len(jobs)} scenes ready in {time.time() - t0:.1f} s")


def clip_for(d, index):
    """The Remotion clip for a scene, or None (classic picture)."""
    f = d / "remotion" / "remotion.json"
    if not f.exists():
        return None
    rel = read_json(f).get("scenes", {}).get(str(index))
    p = d / "remotion" / rel if rel else None
    return p if p and p.exists() else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("item")
    ap.add_argument("--want", action="store_true", help="only say whether this item needs Remotion")
    ap.add_argument("--github-output", default="")
    a = ap.parse_args()
    if a.want:
        d = item_dir(a.item)
        s = load_item_script(a.item)
        cfg = read_json(d / "config.json") if (d / "config.json").exists() else {}
        w = wanted(s, cfg, a.item)
        log(f"{a.item}: remotion wanted={str(w).lower()} (renderer {mode(cfg, a.item)}, "
            f"cartoon {'on' if cartoon(cfg, a.item) else 'off'})")
        if a.github_output:
            with open(a.github_output, "a") as fh:
                fh.write(f"want={str(w).lower()}\n")
        return
    try:
        render(a.item)
    except (PipelineError, subprocess.SubprocessError, OSError) as e:
        d = item_dir(a.item)
        (d / "remotion").mkdir(exist_ok=True)
        write_json(d / "remotion" / "remotion.json", {"scenes": {}, "error": str(e)[:200]})
        print("remotion scenes skipped:", e)
        sys.exit(0)  # never stops the render: every scene falls back to its classic picture


if __name__ == "__main__":
    main()
