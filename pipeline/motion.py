"""motion.py - cutaway style: animated labels, arrows and flow drawn in code (Pillow + FFmpeg, CPU only).

Used by images.py (diagram plates, label check sheet) and assemble.py (scene clips).
Scene keys (all optional, see SCRIPT_FORMAT.md):
  labels: [{text, point: [x, y], cue: "word" | at: seconds, side: left|right}]
  arrows: [{from: [x, y], to: [x, y], cue | at, color: amber|mint|white, bend: -0.5..0.5}]
  flow:   [{path: [[x, y], ...], cue | at, color: amber|mint|white}]
Points are fractions of the frame (0, 0 = top left, 1, 1 = bottom right), measured on the picture
as it first appears. The slow camera move is applied to the points too, so labels stay on target.
Diagram visuals (type: diagram) are drawn here as well: parts are boxes or circles, links are pipes
with moving dots that show which way heat or refrigerant travels.
Nothing from the script is printed.
"""
import math
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont

from pipeline.common import AMBER, FONT_B, FONT_XB, GRID, INK, MINT, SLATE, WHITE, PipelineError

FPS = 30
CAM_ZOOM = 0.04          # gentler than plain scenes so labels stay readable
COLORS = {"amber": AMBER, "mint": MINT, "white": WHITE}
PIPE = (58, 84, 120)
STYLES = ("cutaway", "isometric", "exploded", "closeup", "photo", "macro", "studio")
LIMITS = {"short": dict(labels=4, arrows=3, flow=3), "long_video": dict(labels=6, arrows=4, flow=4)}
MOTION_KEYS = ("labels", "arrows", "flow")


# ---------------------------------------------------------------- geometry helpers

def font(p, s):
    return ImageFont.truetype(str(p), s)


def zone(w, h):
    """Where label boxes may sit: inside the safe area and clear of the burned captions."""
    if h > w:
        return 100, int(h * 0.16), w - 190, 1170
    return 140, 120, w - 140, h - 190


def ease_out(t):
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def ease_back(t):
    t = min(1.0, max(0.0, t))
    c = 1.7
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def wrap(d, text, f, max_w):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if d.textlength(cand, font=f) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def bezier(p0, p1, bend, steps=40):
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2 - dy * bend, (y0 + y1) / 2 + dx * bend
    pts = []
    for i in range(steps + 1):
        t = i / steps
        pts.append(((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1,
                    (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1))
    return pts


def partial(pts, frac):
    """The first `frac` of a polyline, by length."""
    if frac >= 1:
        return pts
    segs = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    goal, out = sum(segs) * max(0.0, frac), [pts[0]]
    for (a, b), L in zip(zip(pts, pts[1:]), segs):
        if goal <= L:
            k = goal / L if L else 0
            out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
            return out
        out.append(b)
        goal -= L
    return out


def point_at(pts, s):
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a, b)
        if s <= L:
            k = s / L if L else 0
            return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
        s -= L
    return pts[-1]


def length(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


# ---------------------------------------------------------------- cues

def norm_words(text):
    return re.findall(r"[a-z0-9']+", str(text).lower().replace("’", "'"))


def cue_in_text(cue, narration):
    c, n = norm_words(cue), norm_words(narration)
    return bool(c) and any(n[i:i + len(c)] == c for i in range(len(n) - len(c) + 1))


def cue_time(cue, words):
    """words: [{text, start}] with start in seconds from the scene start. First match wins."""
    c = norm_words(cue)
    toks = [(norm_words(w["text"]), w["start"]) for w in words]
    toks = [(t[0], s) for t, s in toks if t]
    for i in range(len(toks) - len(c) + 1):
        if [toks[i + k][0] for k in range(len(c))] == c:
            return toks[i][1]
    return None


def schedule(scene, words, dur):
    """Start time (seconds into the scene) for every label, arrow and flow, in script order."""
    out, k = {}, 0
    for key in MOTION_KEYS:
        for j, el in enumerate(scene.get(key) or []):
            t = None
            if el.get("at") is not None:
                t = float(el["at"])
            elif el.get("cue"):
                t = cue_time(el["cue"], words)
            if t is None:
                t = 0.5 + 0.9 * k
            out[(key, j)] = max(0.0, min(t, max(0.0, dur - 0.8)))
            k += 1
    return out


# ---------------------------------------------------------------- validation (called from common.validate_script)

def _pt(v, where):
    if not (isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v)
            and all(0.0 <= float(x) <= 1.0 for x in v)):
        raise PipelineError(f"{where}: points are [x, y] with both between 0 and 1")


def validate_scene(sc, i, fmt):
    lim = LIMITS[fmt]
    v = sc.get("visual") or {}
    narration = sc.get("narration") or ""
    if v.get("type") == "flux" and v.get("style", "cutaway") not in STYLES:
        raise PipelineError(f"scene {i}: visual.style must be one of {', '.join(STYLES)}")
    if v.get("type") == "diagram":
        parts = v.get("parts") or []
        if not 2 <= len(parts) <= 6:
            raise PipelineError(f"scene {i}: a diagram needs 2 to 6 parts")
        names = [str(p.get("name", "")) for p in parts]
        if len(set(names)) != len(names) or any(not n or len(n) > 18 for n in names):
            raise PipelineError(f"scene {i}: diagram part names must be unique and 18 characters or fewer")
        for p in parts:
            _pt(p.get("at"), f"scene {i} diagram part")
            if p.get("shape", "box") not in ("box", "circle"):
                raise PipelineError(f"scene {i}: diagram part shape must be box or circle")
        for ln in v.get("links") or []:
            if ln.get("from") not in names or ln.get("to") not in names:
                raise PipelineError(f"scene {i}: diagram links must name two parts")
            for p in ln.get("via") or []:
                _pt(p, f"scene {i} diagram link")
            if ln.get("color", "mint") not in COLORS:
                raise PipelineError(f"scene {i}: colors are amber, mint or white")
            if ln.get("cue") and not cue_in_text(ln["cue"], narration):
                raise PipelineError(f"scene {i}: a cue word is not in this scene's narration")
    for key in MOTION_KEYS:
        items = sc.get(key) or []
        if not isinstance(items, list):
            raise PipelineError(f"scene {i}: {key} must be a list")
        if len(items) > lim[key]:
            raise PipelineError(f"scene {i}: at most {lim[key]} {key} per scene")
        if items and v.get("type") == "card":
            raise PipelineError(f"scene {i}: labels, arrows and flow go on flux or diagram scenes, not cards")
        for el in items:
            if el.get("cue") and not cue_in_text(el["cue"], narration):
                raise PipelineError(f"scene {i}: a cue word is not in this scene's narration")
            if el.get("at") is not None and not isinstance(el["at"], (int, float)):
                raise PipelineError(f"scene {i}: at is seconds from the start of the scene")
            if key != "labels" and el.get("color", "amber") not in COLORS:
                raise PipelineError(f"scene {i}: colors are amber, mint or white")
        for el in items if key == "labels" else []:
            if not str(el.get("text", "")).strip() or len(str(el["text"])) > 32:
                raise PipelineError(f"scene {i}: label text must be 1 to 32 characters")
            if el.get("point") is not None:
                _pt(el["point"], f"scene {i} label")
            if el.get("side", "auto") not in ("auto", "left", "right"):
                raise PipelineError(f"scene {i}: label side must be left or right")
        for el in items if key == "arrows" else []:
            _pt(el.get("from"), f"scene {i} arrow")
            _pt(el.get("to"), f"scene {i} arrow")
            if not -0.5 <= float(el.get("bend", 0)) <= 0.5:
                raise PipelineError(f"scene {i}: arrow bend must be between -0.5 and 0.5")
        for el in items if key == "flow" else []:
            path = el.get("path") or []
            if len(path) < 2:
                raise PipelineError(f"scene {i}: a flow path needs at least 2 points")
            for p in path:
                _pt(p, f"scene {i} flow")


def has_motion(sc):
    v = sc.get("visual") or {}
    return v.get("type") == "diagram" or any(sc.get(k) for k in MOTION_KEYS)


# ---------------------------------------------------------------- diagram plates

def diagram_geometry(v, w, h):
    small = h > w
    dw, dh = (0.30, 0.075) if small else (0.17, 0.12)
    parts = {}
    for p in v["parts"]:
        cx, cy = p["at"][0] * w, p["at"][1] * h
        pw, ph = (p.get("size") or [dw, dh])
        pw, ph = pw * w, ph * h
        if p.get("shape") == "circle":
            pw = ph = min(pw, ph * 1.5)
        parts[p["name"]] = dict(p, box=(cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2), c=(cx, cy))
    links = []
    for ln in v.get("links") or []:
        pts = [parts[ln["from"]]["c"], *[(x * w, y * h) for x, y in (ln.get("via") or [])], parts[ln["to"]]["c"]]
        links.append(dict(ln, pts=pts))
    return parts, links


def draw_parts(d, w, h, parts):
    fs = 40 if h > w else 34
    for p in parts.values():
        x0, y0, x1, y1 = p["box"]
        edge = AMBER if p.get("hot") else MINT if p.get("cold") else WHITE
        if p.get("shape") == "circle":
            d.ellipse(p["box"], fill=SLATE, outline=edge, width=5)
        else:
            d.rounded_rectangle(p["box"], radius=18, fill=SLATE, outline=edge, width=5)
        f = font(FONT_B, fs)
        lines = wrap(d, p["name"], f, x1 - x0 - 24)
        while len(lines) > 2 and f.size > 22:
            f = font(FONT_B, f.size - 4)
            lines = wrap(d, p["name"], f, x1 - x0 - 24)
        lh = int(f.size * 1.15)
        y = (y0 + y1) / 2 - lh * len(lines[:2]) / 2
        for l in lines[:2]:
            d.text(((x0 + x1) / 2 - d.textlength(l, font=f) / 2, y), l, font=f, fill=WHITE)
            y += lh


def draw_diagram(w, h, v, background):
    """The still plate of a diagram scene: grid background, pipes, parts. Moving dots come later
    and pass under the parts (assemble draws the parts again on top of them)."""
    im = background(w, h)
    d = ImageDraw.Draw(im)
    parts, links = diagram_geometry(v, w, h)
    for ln in links:
        d.line(ln["pts"], fill=PIPE, width=16 if h > w else 14, joint="curve")
    draw_parts(d, w, h, parts)
    xz0, yz0, xz1, yz1 = zone(w, h)
    for p in parts.values():
        x0, y0, x1, y1 = p["box"]
        if x0 < xz0 - 40 or x1 > xz1 + 60 or y0 < yz0 - 60 or y1 > yz1 + 60:
            raise PipelineError("a diagram part sits outside the safe zone; move it inward")
    return im


# ---------------------------------------------------------------- overlay elements

def heading(w, h, text):
    """on_screen text as a fixed box at the top of the safe zone. Returns (RGBA layer, bottom y)."""
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if not text:
        return layer, zone(w, h)[1] - 20
    d = ImageDraw.Draw(layer)
    x0, y0, x1, _ = zone(w, h)
    size = 64 if h > w else 56
    while True:
        f = font(FONT_XB, size)
        lines = wrap(d, text, f, x1 - x0 - 60)
        if len(lines) <= 2 or size <= 32:
            break
        size -= 4
    lh = int(f.size * 1.2)
    bottom = y0 - 20 + lh * len(lines[:2]) + 40
    d.rounded_rectangle([x0 - 10, y0 - 20, x1, bottom], radius=24, fill=INK + (215,))
    y = y0
    for l in lines[:2]:
        d.text((x0 + 20, y), l, font=f, fill=WHITE)
        y += lh
    return layer, bottom


def label_sprite(text, w, h):
    """Label box drawn at 2x and scaled down, so the rounded edges are smooth."""
    small = h > w
    size = (46 if small else 38) * 2
    maxw = (430 if small else 520) * 2
    tmp = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    f = font(FONT_B, size)
    lines = wrap(tmp, text, f, maxw - 80)
    while len(lines) > 2 and size > 56:
        size -= 6
        f = font(FONT_B, size)
        lines = wrap(tmp, text, f, maxw - 80)
    lines = lines[:2]
    tw = max(tmp.textlength(l, font=f) for l in lines)
    lh = int(size * 1.22)
    bw, bh = int(tw + 64 + 22), int(lh * len(lines) + 36)
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=22, fill=INK + (235,), outline=MINT + (255,), width=5)
    d.rounded_rectangle([12, 12, 22, bh - 13], radius=5, fill=MINT + (255,))
    y = 16
    for l in lines:
        d.text((46, y), l, font=f, fill=WHITE + (255,))
        y += lh
    return im.resize((bw // 2, bh // 2), Image.LANCZOS)


def place_labels(labels, sprites, w, h, top):
    """Box positions in frame pixels. Labels with a point sit beside it; others stack in a list."""
    x0, y0, x1, y1 = zone(w, h)
    y0 = max(y0, top + 24)
    boxes = [None] * len(labels)
    sides = {"left": [], "right": []}
    stack_y = y0
    for i, (lb, sp) in enumerate(zip(labels, sprites)):
        bw, bh = sp.size
        if lb.get("point") is None:
            boxes[i] = [x0, stack_y, bw, bh]
            stack_y += bh + 16
            continue
        px, py = lb["point"][0] * w, lb["point"][1] * h
        side = lb.get("side", "auto")
        if side == "auto":
            side = "left" if px < w / 2 else "right"
        bx = x0 if side == "left" else x1 - bw
        by = min(max(py - bh / 2, y0), y1 - bh)
        if bx - 30 < px < bx + bw + 30 and by - 30 < py < by + bh + 30:  # box would cover its own point
            by = py - bh - 90 if py - bh - 90 >= y0 else min(py + 90, y1 - bh)
        boxes[i] = [bx, by, bw, bh]
        sides[side].append(i)
    for side in sides.values():  # push apart boxes on the same side
        side.sort(key=lambda i: boxes[i][1])
        for a, b in zip(side, side[1:]):
            if boxes[b][1] < boxes[a][1] + boxes[a][3] + 16:
                boxes[b][1] = boxes[a][1] + boxes[a][3] + 16
        over = (boxes[side[-1]][1] + boxes[side[-1]][3] - y1) if side else 0
        if over > 0:
            for i in side:
                boxes[i][1] -= over
    return boxes


def arrow_head(d, tip, prev, size, fill):
    ang = math.atan2(tip[1] - prev[1], tip[0] - prev[0])
    pts = [tip]
    for da in (2.6, -2.6):
        pts.append((tip[0] + size * math.cos(ang + da), tip[1] + size * math.sin(ang + da)))
    d.polygon(pts, fill=fill)


# ---------------------------------------------------------------- scene renderer

class Scene:
    def __init__(self, plate, sc, words, dur, w, h, index, move=True):
        self.plate, self.sc, self.w, self.h, self.dur = plate.convert("RGB"), sc, w, h, dur
        self.move = move and (sc.get("visual") or {}).get("type") == "flux"
        self.index = index
        self.times = schedule(sc, words, dur)
        self.static, top = heading(w, h, sc.get("on_screen"))
        self.labels = sc.get("labels") or []
        self.sprites = [label_sprite(l["text"], w, h) for l in self.labels]
        self.boxes = place_labels(self.labels, self.sprites, w, h, top)
        self.flows = [dict(f, pts=[(x * w, y * h) for x, y in f["path"]]) for f in (sc.get("flow") or [])]
        v = sc.get("visual") or {}
        self.parts = None
        if v.get("type") == "diagram":
            parts, links = diagram_geometry(v, w, h)
            self.parts = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw_parts(ImageDraw.Draw(self.parts), w, h, parts)
            for j, ln in enumerate(links):
                t = 0.3 + 0.4 * j
                if ln.get("cue"):
                    ct = cue_time(ln["cue"], words)
                    t = ct if ct is not None else t
                self.flows.append({"pts": ln["pts"], "color": ln.get("color", "mint"), "_t": t, "line": False})
        self.lw = 5 if h > w else 4

    def camera(self, t):
        """Crop rectangle on the plate for time t, and the matching point mapping."""
        if not self.move:
            return (0, 0, self.w, self.h), 1.0
        k = t / max(self.dur, 0.01)
        z = 1 + CAM_ZOOM * k if self.index % 2 == 0 else 1 + CAM_ZOOM * (1 - k)
        cw, ch = self.w / z, self.h / z
        drift = (self.w - cw) / 2 * (0.6 if self.index % 4 < 2 else -0.6)
        cx, cy = self.w / 2 + drift, self.h / 2
        return (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2), z

    def frame(self, t):
        rect, z = self.camera(t)
        if self.move:
            base = self.plate.resize((self.w, self.h), Image.BICUBIC, box=rect)  # sub-pixel crop, smooth move
        else:
            base = self.plate
        def mp(p):  # frame-fraction point on the plate -> pixel in this frame
            return ((p[0] * self.w - rect[0]) * z, (p[1] * self.h - rect[1]) * z)
        def mpx(p):  # plate pixel -> pixel in this frame
            return ((p[0] - rect[0]) * z, (p[1] - rect[1]) * z)
        layer = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        lw = self.lw
        # flow under everything else
        for j, fl in enumerate(self.flows):
            t0 = fl.get("_t", self.times.get(("flow", j), 0.5))
            if t < t0:
                continue
            a = ease_out((t - t0) / 0.4)
            col = COLORS[fl.get("color", "mint")]
            pts = [mpx(p) for p in fl["pts"]]
            if fl.get("line", True):
                d.line(pts, fill=col + (int(80 * a),), width=lw + 2, joint="curve")
            L = length(pts)
            gap, speed, r = (70, 240, 10) if self.h > self.w else (60, 220, 8)
            closed = math.dist(pts[0], pts[-1]) < 2
            off = ((t - t0) * speed) % gap
            s = off
            while s < L:
                x, y = point_at(pts, s)
                edge = 1.0 if closed else min(1.0, s / 40, (L - s) / 40)
                al = int(255 * a * max(0.0, edge))
                d.ellipse([x - r - 3, y - r - 3, x + r + 3, y + r + 3], fill=INK + (al,))
                d.ellipse([x - r, y - r, x + r, y + r], fill=col + (al,))
                s += gap
        if self.parts is not None:  # diagram parts sit above the moving dots
            layer.alpha_composite(self.parts)
        layer.alpha_composite(self.static)
        # arrows
        for j, ar in enumerate(self.sc.get("arrows") or []):
            t0 = self.times[("arrows", j)]
            if t < t0:
                continue
            col = COLORS[ar.get("color", "amber")]
            pts = bezier(mp(ar["from"]), mp(ar["to"]), float(ar.get("bend", 0.15)))
            part = partial(pts, ease_out((t - t0) / 0.6))
            if len(part) >= 2:
                aw = 10 if self.h > self.w else 8
                d.line(part, fill=INK + (230,), width=aw + 8, joint="curve")
                d.line(part, fill=col + (255,), width=aw, joint="curve")
                arrow_head(d, part[-1], part[-2] if math.dist(part[-1], part[-2]) > 1 else part[0], aw * 3.2,
                           col + (255,))
        # labels: dot pops, line draws, box slides in
        for j, (lb, sp, box) in enumerate(zip(self.labels, self.sprites, self.boxes)):
            t0 = self.times[("labels", j)]
            if t < t0:
                continue
            bx, by, bw, bh = box
            pt = mp(lb["point"]) if lb.get("point") is not None else None
            if pt:
                r = 13 if self.h > self.w else 11
                s = ease_back((t - t0) / 0.25)
                ring = ((t - t0) % 1.6) / 1.6
                if t - t0 > 0.3:
                    rr = r + 34 * ring
                    d.ellipse([pt[0] - rr, pt[1] - rr, pt[0] + rr, pt[1] + rr],
                              outline=AMBER + (int(170 * (1 - ring)),), width=3)
                rs = r * s
                d.ellipse([pt[0] - rs - 4, pt[1] - rs - 4, pt[0] + rs + 4, pt[1] + rs + 4], fill=WHITE + (255,))
                d.ellipse([pt[0] - rs, pt[1] - rs, pt[0] + rs, pt[1] + rs], fill=AMBER + (255,))
                anchor = (min(max(pt[0], bx), bx + bw), min(max(pt[1], by + 10), by + bh - 10))
                g = ease_out((t - t0 - 0.1) / 0.3)
                if g > 0:
                    end = (pt[0] + (anchor[0] - pt[0]) * g, pt[1] + (anchor[1] - pt[1]) * g)
                    d.line([pt, end], fill=INK + (220,), width=lw + 6)
                    d.line([pt, end], fill=WHITE + (255,), width=lw)
            k = ease_out((t - t0 - (0.3 if pt else 0.0)) / 0.3)
            if k <= 0:
                continue
            slide = 0
            if pt:
                slide = int((1 - k) * (28 if pt[0] < bx else -28))
            else:
                slide = int((1 - k) * -28)
            spr = sp
            if k < 1:
                spr = sp.copy()
                spr.putalpha(sp.getchannel("A").point(lambda a, k=k: int(a * k)))
            layer.alpha_composite(spr, (int(bx + slide), int(by)))
        out = base.copy() if base is self.plate else base
        box = layer.getbbox()
        if box:  # paste only the part of the overlay that has something in it
            piece = layer.crop(box)
            out.paste(piece, box[:2], piece)
        return out

    def render(self, n, out, log_path, color_args, ffmpeg_extra=()):
        cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{self.w}x{self.h}", "-r", str(FPS), "-i", "-", "-vf", color_args,
               "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-an", *ffmpeg_extra,
               str(out)]
        with open(log_path, "ab") as lf:
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=lf, stderr=lf)
            try:
                for i in range(n):
                    p.stdin.write(self.frame(i / FPS).tobytes())
                p.stdin.close()
            except BrokenPipeError:
                pass
            if p.wait() != 0:
                raise PipelineError("ffmpeg failed while encoding an animated scene")


# ---------------------------------------------------------------- review sheet

def label_check(plates, w, h, path):
    """One tile per animated scene: the picture with a 10% grid, numbered edges and every point.
    Reviewers read the right [x, y] off this sheet when a label points at the wrong part."""
    tiles = []
    for idx, plate, sc in plates:
        im = plate.convert("RGB").copy()
        d = ImageDraw.Draw(im, "RGBA")
        f = font(FONT_B, 30 if h > w else 26)
        for k in range(1, 10):
            x, y = w * k / 10, h * k / 10
            d.line([(x, 0), (x, h)], fill=(255, 255, 255, 90), width=2)
            d.line([(0, y), (w, y)], fill=(255, 255, 255, 90), width=2)
            d.text((x + 4, 4), f".{k}", font=f, fill=AMBER)
            d.text((4, y + 2), f".{k}", font=f, fill=AMBER)
        for n, lb in enumerate(sc.get("labels") or [], 1):
            if lb.get("point") is not None:
                px, py = lb["point"][0] * w, lb["point"][1] * h
                d.ellipse([px - 14, py - 14, px + 14, py + 14], fill=AMBER, outline=INK, width=4)
                d.text((px + 20, py - 18), f"L{n}", font=f, fill=WHITE, stroke_width=3, stroke_fill=INK)
        for n, ar in enumerate(sc.get("arrows") or [], 1):
            p0 = (ar["from"][0] * w, ar["from"][1] * h)
            p1 = (ar["to"][0] * w, ar["to"][1] * h)
            d.line([p0, p1], fill=MINT, width=6)
            d.text((p1[0] + 16, p1[1]), f"A{n}", font=f, fill=WHITE, stroke_width=3, stroke_fill=INK)
        d.rectangle([0, 0, w - 1, h - 1], outline=GRID, width=4)
        tag = f"Scene {idx}"
        tf = font(FONT_XB, 56 if h > w else 48)
        d.rounded_rectangle([20, h - 110, 40 + d.textlength(tag, font=tf), h - 30], radius=16, fill=INK + (230,))
        d.text((30, h - 104), tag, font=tf, fill=WHITE)
        tiles.append(im.resize((w // 2, h // 2), Image.LANCZOS))
    if not tiles:
        return False
    cols = min(3 if h > w else 2, len(tiles))
    rows = math.ceil(len(tiles) / cols)
    tw, th = tiles[0].size
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 16, rows * th + (rows + 1) * 16), INK)
    for i, t in enumerate(tiles):
        sheet.paste(t, (16 + (i % cols) * (tw + 16), 16 + (i // cols) * (th + 16)))
    sheet.save(path, quality=88)
    return True
