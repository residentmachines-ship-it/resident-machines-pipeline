"""images.py ITEM [--engine flux|placeholder]

Makes one full-size PNG per on-screen segment (see common.timeline):
  work/ITEM/images/scene_NN.png, sting.png, sources.png   (1080x1920 or 1920x1080)
  work/ITEM/thumbnail.jpg                                   (long videos, 1280x720)

Scene visuals (SCRIPT_FORMAT.md):
  flux  FLUX.1-schnell (Apache 2.0), quantised, run by stable-diffusion.cpp on CPU.
        The model is loaded once in sd-server; sd-cli is the fallback.
        visual.style picks the look (cutaway, isometric, exploded, closeup); see PROMPTS_CUTAWAY.md.
  card     brand card drawn with Pillow (title, up to 4 lines, or a big number).
  diagram  schematic drawn in code (parts and pipes), exact by construction (motion.py).
`on_screen` text is drawn on top with Pillow, inside the safe zone.
Scenes with labels, arrows, flow or a diagram also get images/scene_NN_plate.png (the picture
without on_screen text): assemble.py animates the overlays on it. work/ITEM/label_check.jpg shows
those pictures with a 10% grid so Gate 3 can check where every label points.
--engine placeholder draws a labelled grey frame instead of calling FLUX (local tests only).
Each finished FLUX picture is also kept in Drive, MediaCEO/<channel>/render_cache/<ITEM>/, which only
the channel account can see. A later run downloads them instead of drawing them again.
Time limit: when JOB_STARTED is set (render.yml), no new picture is started once the next one would
end past PICTURE_STOP_MIN minutes after the job began (default 250, leaving time to finish the video
inside the 330-minute job limit). The step then stops with exit code 3: the pictures made so far are
safe in Drive, the calendar row stays COMPLIANCE_PASS, and running render again for the id carries on.
Prompts are never printed; sd.cpp output goes to work/ITEM/sdcpp.log.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from pipeline import motion
from pipeline.common import (AMBER, ASSETS, FONT_B, FONT_M, FONT_XB, FORMATS, GRID, INK, MINT, SAFETY_LINE,
                             SLATE, WHITE, Drive, PipelineError, is_test, item_dir, load_item_script, log,
                             read_json, run, segment_image, timeline, write_json)

PAUSED_EXIT = 3  # retry.sh does not retry this code; mark_failed.py keeps the row at COMPLIANCE_PASS


class PicturesPaused(Exception):
    pass


class PictureStore:
    """Finished FLUX pictures kept in the channel's own Drive so a long render can stop and carry on."""

    def __init__(self, item, cfg):
        self.drive, self.folder, self.have = None, None, {}
        if is_test(item) or os.environ.get("LOCAL_CONFIG") or not os.environ.get("DRIVE_ROOT_ID"):
            return
        try:
            drive = Drive()
            base = drive.ensure_folder(drive.channel_folder(cfg), "render_cache")
            self.folder = drive.ensure_folder(base, item)
            self.have = {f["name"]: f["id"] for f in drive.children(self.folder)}
            self.drive = drive
            log(f"{item}: {len(self.have)} picture(s) already in the Drive render cache")
        except Exception as e:  # the cache only saves time; the render goes on without it
            log("render cache not available:", type(e).__name__)
            self.folder = None

    def fetch(self, raw):
        fid = self.have.get(raw.name)
        if not (self.folder and fid):
            return False
        part = raw.with_suffix(".part")
        try:
            self.drive.download(fid, part)
            Image.open(part).verify()
            part.rename(raw)
            return True
        except Exception as e:
            log("render cache download failed:", type(e).__name__)
            part.unlink(missing_ok=True)
            return False

    def keep(self, raw):
        if not self.folder or raw.name in self.have:
            return
        for attempt in range(1, 4):
            try:
                self.have[raw.name] = self.drive.upload(raw, self.folder, mime="image/png")
                return
            except Exception as e:
                # a picture takes ~30 min, so the Drive connection is often stale by the time it is
                # saved (BrokenPipeError, SSLError): open a fresh connection and try again
                log(f"render cache upload failed ({type(e).__name__}), attempt {attempt}")
                time.sleep(5 * attempt)
                try:
                    self.drive = Drive()
                except Exception:
                    pass


def time_for_another(last_secs, now=None):
    """True if one more picture still ends before PICTURE_STOP_MIN minutes after JOB_STARTED."""
    start = os.environ.get("JOB_STARTED", "").strip()
    if not start:
        return True
    stop = float(os.environ.get("PICTURE_STOP_MIN", "250")) * 60
    guess = last_secs * 1.15 if last_secs else 30 * 60
    return (now or time.time()) - float(start) + guess < stop

# Prompt templates (PROMPTS_CUTAWAY.md). The script's prompt is the subject; the template adds the look.
# Every template asks for one object, centred, with empty space around it, so labels have room.
_TAIL = ("one object centered with clear empty space around it, plain deep navy blueprint background "
         "with a faint grid, warm amber and mint accent glow, crisp simple shapes, unlabeled, "
         "no text, no letters, no numbers, no logos, no people, no hands, no faces")
_PHOTO_TAIL = ("photorealistic, real materials and textures, natural colours, soft natural light, shallow depth of "
               "field, sharp focus on the subject, one object centered with space around it, "
               "no text, no letters, no numbers, no logos, no brand names, no people, no hands, no faces")
STYLES = {
    # realistic look (Balu, Dec 31): real photos of outside views and real parts, never people
    "photo": "realistic photo of {subject}, clean tidy home, " + _PHOTO_TAIL,
    "macro": "realistic macro photo of {subject}, close-up filling the frame, " + _PHOTO_TAIL,
    "studio": ("studio product photo of {subject}, standing alone on a seamless studio backdrop lit with {light} "
               "light, soft reflections on metal and glass, realistic materials, " + _PHOTO_TAIL),
    "cutaway": ("technical cutaway illustration of {subject}, cross-section with the casing cut open to show "
                "the parts inside, clean white line art with soft flat shading, three-quarter view, " + _TAIL),
    "isometric": ("isometric 3D illustration of {subject}, matte clay-like flat shading, simple geometric "
                  "forms, part of the casing removed to show the inside, " + _TAIL),
    "exploded": ("exploded view technical illustration of {subject}, parts separated along one axis and "
                 "evenly spaced, clean white line art with soft flat shading, " + _TAIL),
    "closeup": ("close-up cutaway illustration of {subject}, one part filling the middle of the frame, "
                "clean white line art with soft flat shading, shallow depth, " + _TAIL),
}


def flux_prompt(v):
    subject = re.sub(r"^\s*(a\s+)?(technical\s+)?cutaway( illustration)?\s+(of|showing)\s+", "",
                     v["prompt"].strip(), flags=re.I).rstrip(" .,")
    return STYLES[v.get("style", "cutaway")].format(subject=subject, light=str(v.get("light") or "soft warm white"))
PORT = 7861
SD_BIN = Path(os.environ.get("SD_BIN_DIR", Path.home() / "sdcpp-bin"))


def font(p, s):
    return ImageFont.truetype(str(p), s)


# ---------------------------------------------------------------- Pillow drawing

def background(w, h, grid=True):
    im = Image.new("RGB", (w, h), INK)
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        k = max(0.0, 1 - abs(t - 0.4) * 1.4)
        d.line([(0, y), (w, y)], fill=tuple(int(INK[i] + (SLATE[i] - INK[i]) * k) for i in range(3)))
    if grid:
        st = max(40, w // 24)
        for x in range(0, w, st):
            d.line([(x, 0), (x, h)], fill=GRID)
        for y in range(0, h, st):
            d.line([(0, y), (w, y)], fill=GRID)
    return im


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


def fit_text(d, text, path, size, max_w, max_lines):
    while size > 24:
        f = font(path, size)
        lines = wrap(d, text, f, max_w)
        if len(lines) <= max_lines and all(d.textlength(l, font=f) <= max_w for l in lines):
            return f, lines
        size -= 4
    f = font(path, 24)
    return f, wrap(d, text, f, max_w)[:max_lines]


def tag(d, x, y, text, size):
    f = font(FONT_B, size)
    tw = d.textlength(text, font=f)
    pad = size * 0.45
    d.rounded_rectangle([x, y, x + tw + 2 * pad, y + size * 1.6], radius=size * 0.8, fill=MINT)
    d.text((x + pad, y + size * 0.28), text, font=f, fill=INK)
    return y + size * 1.6


def layout_box(w, h):
    """Safe area for text: 9:16 keeps clear of the top bar, bottom third and right buttons."""
    if h > w:
        return 100, int(h * 0.16), w - 190, int(h * 0.64)
    return 140, 120, w - 140, h - 170


class Overflow(Exception):
    pass


def draw_card(w, h, v, pillar):
    """Shrinks the text step by step until it fits the safe zone."""
    for k in (1.0, 0.9, 0.8, 0.7, 0.62):
        try:
            return _card(w, h, v, pillar, k)
        except Overflow:
            continue
    raise PipelineError("card text does not fit inside the safe zone; shorten it")


def _card(w, h, v, pillar, k):
    im = background(w, h)
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = layout_box(w, h)
    mw = x1 - x0
    y = y0
    if pillar:
        y = tag(d, x0, y, pillar, 34 if h > w else 30) + 50
    if v.get("big"):
        f, lines = fit_text(d, v["big"], FONT_XB, int((260 if h > w else 220) * k), mw, 2)
        for l in lines:
            d.text((x0, y), l, font=f, fill=AMBER)
            y += int(f.size * 1.1)
        y += 20
    if v.get("title"):
        f, lines = fit_text(d, v["title"], FONT_XB, int((92 if h > w else 84) * k), mw, 4)
        for l in lines:
            d.text((x0, y), l, font=f, fill=WHITE)
            y += int(f.size * 1.15)
        y += 30
    lf = font(FONT_M, int((54 if h > w else 46) * k))
    for line in (v.get("lines") or [])[:4]:
        wl = wrap(d, line, lf, mw - 60)
        if y + len(wl) * lf.size * 1.3 > y1:
            raise Overflow()
        d.ellipse([x0, y + lf.size * 0.35, x0 + 22, y + lf.size * 0.35 + 22], fill=AMBER)
        for l in wl:
            d.text((x0 + 50, y), l, font=lf, fill=WHITE)
            y += int(lf.size * 1.3)
        y += 18
    if y > y1:
        raise Overflow()
    return im


def draw_label(im, text):
    w, h = im.size
    d = ImageDraw.Draw(im, "RGBA")
    x0, y0, x1, _ = layout_box(w, h)
    f, lines = fit_text(d, text, FONT_XB, 70 if h > w else 60, x1 - x0 - 60, 2)
    lh = int(f.size * 1.2)
    box_h = lh * len(lines) + 40
    d.rounded_rectangle([x0 - 10, y0 - 20, x1, y0 - 20 + box_h], radius=24, fill=INK + (215,))
    y = y0
    for l in lines:
        d.text((x0 + 20, y), l, font=f, fill=WHITE)
        y += lh
    return im


def draw_sting(w, h, channel):
    im = background(w, h, grid=False)
    logo = Image.open(ASSETS / "brand" / "profile_800.png").convert("RGBA")
    s = int(min(w, h) * 0.42)
    logo = logo.resize((s, s), Image.LANCZOS)
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, s, s], fill=255)
    im.paste(logo, ((w - s) // 2, (h - s) // 2 - int(h * 0.05)), mask)
    d = ImageDraw.Draw(im)
    f = font(FONT_XB, int(min(w, h) * 0.07))
    tw = d.textlength(channel, font=f)
    d.text(((w - tw) / 2, (h + s) / 2), channel, font=f, fill=WHITE)
    return im


def draw_sources(w, h, sources, safety):
    im = background(w, h)
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = layout_box(w, h)
    mw = x1 - x0
    y = y0
    d.text((x0, y), "Sources", font=font(FONT_XB, 80 if h > w else 72), fill=AMBER)
    y += 120
    sf = font(FONT_M, 40 if h > w else 36)
    shown = 0
    for s in sources:
        # the card shows the source name; a trailing " - https://..." link stays in the description only
        label = re.sub(r"\s+-\s+https?://\S+\s*$", "", str(s)).strip() or str(s)
        wl = wrap(d, label, sf, mw - 40)
        if y + len(wl) * sf.size * 1.3 > y1 - (160 if safety else 70):
            break
        d.text((x0, y), "-", font=sf, fill=MINT)
        for l in wl:
            d.text((x0 + 36, y), l, font=sf, fill=WHITE)
            y += int(sf.size * 1.3)
        y += 12
        shown += 1
    note = "Full list in the description." if shown < len(sources) else "Links in the description."
    d.text((x0, y + 10), note, font=font(FONT_B, sf.size), fill=MINT)
    y += 80
    if safety:
        f, lines = fit_text(d, SAFETY_LINE, FONT_B, 44 if h > w else 40, mw, 3)
        for l in lines:
            d.text((x0, y), l, font=f, fill=AMBER)
            y += int(f.size * 1.3)
    return im


def fit_cover(img, w, h):
    iw, ih = img.size
    s = max(w / iw, h / ih)
    img = img.resize((int(iw * s + 0.5), int(ih * s + 0.5)), Image.LANCZOS)
    l, t = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((l, t, l + w, t + h))


def draw_thumbnail(bg_img, lines, pillar):
    w, h = 1280, 720
    im = fit_cover(bg_img.convert("RGB"), w, h) if bg_img else background(w, h)
    shade = Image.new("L", (w, 1))
    for x in range(w):
        shade.putpixel((x, 0), int(max(0, 235 - 300 * x / w)))
    shade = shade.resize((w, h))
    im = Image.composite(Image.new("RGB", (w, h), INK), im, shade)
    d = ImageDraw.Draw(im)
    y = 60
    if pillar:
        y = tag(d, 60, y, pillar, 30) + 40
    lines = [str(l) for l in (lines or [])][:2]
    for i, l in enumerate(lines):
        if len(l.split()) > 4:
            raise PipelineError("thumbnail lines must be four words or fewer")
        f, wl = fit_text(d, l.upper(), FONT_XB, 112, 760, 1)
        d.text((60, y), wl[0], font=f, fill=AMBER if i == 1 else WHITE, stroke_width=3, stroke_fill=INK)
        y += int(f.size * 1.1)
    logo = Image.open(ASSETS / "brand" / "profile_800.png").convert("RGBA").resize((110, 110), Image.LANCZOS)
    m = Image.new("L", (110, 110), 0)
    ImageDraw.Draw(m).ellipse([0, 0, 110, 110], fill=255)
    im.paste(logo, (w - 140, h - 140), m)
    return im


# ---------------------------------------------------------------- FLUX via stable-diffusion.cpp

def seed_for(item, idx, prompt):
    return int(hashlib.sha256(f"{item}|{idx}|{prompt}".encode()).hexdigest()[:8], 16)


class Flux:
    def __init__(self, d):
        from pipeline import models
        self.files = models.ensure()
        self.d = d
        self.log = d / "sdcpp.log"
        self.proc = None
        self.args = ["--diffusion-model", str(self.files["flux_diffusion"]), "--vae", str(self.files["flux_vae"]),
                     "--clip_l", str(self.files["clip_l"]), "--t5xxl", str(self.files["t5xxl"]),
                     "-t", str(os.cpu_count() or 4), "--mmap"]

    def start_server(self):
        exe = SD_BIN / "sd-server"
        if not exe.exists():
            return False
        out = open(self.log, "ab")
        self.proc = subprocess.Popen([str(exe), *self.args, "--cfg-scale", "1.0",
                                      "--listen-ip", "127.0.0.1", "--listen-port", str(PORT)],
                                     stdout=out, stderr=subprocess.STDOUT)
        for _ in range(120):
            if self.proc.poll() is not None:
                log("sd-server exited early; using sd-cli")
                return False
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/sdapi/v1/progress", timeout=5)
                return True
            except Exception:
                time.sleep(5)
        self.stop()
        return False

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def gen(self, prompt, w, h, seed, out):
        if self.proc:
            body = json.dumps({"prompt": prompt, "width": w, "height": h, "steps": 4, "cfg_scale": 1.0,
                               "seed": seed, "batch_size": 1}).encode()
            req = urllib.request.Request(f"http://127.0.0.1:{PORT}/sdapi/v1/txt2img", data=body,
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=3600) as r:
                    data = json.loads(r.read())
                Path(out).write_bytes(base64.b64decode(data["images"][0].split(",")[-1]))
                return
            except Exception as e:
                log(f"sd-server request failed ({type(e).__name__}); using sd-cli")
                self.stop()
        exe = SD_BIN / "sd-cli"
        if not exe.exists():
            raise PipelineError("stable-diffusion.cpp binary missing")
        run([str(exe), *self.args, "-p", prompt, "-W", str(w), "-H", str(h), "--steps", "4",
             "--cfg-scale", "1.0", "--sampling-method", "euler", "-s", str(seed), "-o", str(out)],
            log_path=self.log, secret_words=[prompt])


def placeholder(w, h, idx):
    im = background(w, h, grid=False)
    d = ImageDraw.Draw(im)
    d.rectangle([20, 20, w - 20, h - 20], outline=MINT, width=6)
    f = font(FONT_XB, int(min(w, h) * 0.08))
    d.text((60, 60), f"FLUX {idx}", font=f, fill=WHITE)
    return im


# ---------------------------------------------------------------- main

def crop_in(img, crop, W, H):
    """visual.crop {center: [x, y], zoom: k}: a closer crop of the picture, same shape, e.g. to leave
    out a part the picture got wrong (FLUX's made-up lettering on TEST-SHORT-009's breaker)."""
    k = max(1.0, min(3.0, float(crop.get("zoom") or 1.0)))
    cx, cy = (crop.get("center") or [0.5, 0.5])[:2]
    w, h = W / k, H / k
    x0 = min(max(0.0, cx * W - w / 2), W - w)
    y0 = min(max(0.0, cy * H - h / 2), H - h)
    return img.crop((round(x0), round(y0), round(x0 + w), round(y0 + h))).resize((W, H), Image.LANCZOS)


def soften(img, sharp, boxes):
    """Shallow-focus fix for made-up lettering in a FLUX photo. visual.sharp [x0, y0, x1, y1] keeps that
    part in focus and softens the rest like a real lens; visual.blur [[x0, y0, x1, y1], ...] softens
    each box even inside the sharp part (labels FLUX filled with fake words). Fractions of the picture."""
    from PIL import ImageDraw, ImageFilter
    W, H = img.size
    box = lambda b: (round(b[0] * W), round(b[1] * H), round(b[2] * W), round(b[3] * H))
    soft = img.filter(ImageFilter.GaussianBlur(W * 0.011))
    mask = Image.new("L", (W, H), 255 if sharp else 0)   # 255 = soft
    d = ImageDraw.Draw(mask)
    if sharp:
        d.rounded_rectangle(box(sharp), radius=round(W * 0.03), fill=0)
    for b in boxes:
        d.rounded_rectangle(box(b), radius=round(W * 0.01), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(W * 0.012))
    return Image.composite(soft, img, mask)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("item")
    ap.add_argument("--engine", default=os.environ.get("IMAGE_ENGINE", "flux"), choices=["flux", "placeholder"])
    a = ap.parse_args()
    d = item_dir(a.item)
    s = load_item_script(a.item)
    cfg = read_json(d / "config.json")
    tts = read_json(d / "tts.json")
    fmt = FORMATS[s["format"]]
    W, H, gw, gh = fmt["w"], fmt["h"], fmt["gen_w"], fmt["gen_h"]
    out = d / "images"
    gen = d / "gen"
    out.mkdir(exist_ok=True)
    gen.mkdir(exist_ok=True)
    pillar = s.get("pillar") or ""
    flux, made, t0 = None, 0, time.time()
    plates = []
    store = PictureStore(a.item, cfg) if a.engine == "flux" else None
    flux_total = len({flux_prompt(sc["visual"]) for sc in s["scenes"] if sc["visual"]["type"] == "flux"})
    made_for = {}  # prompt -> picture: a prompt used by two scenes is drawn once (about 35 min saved)
    flux_ready, last_secs = 0, 0.0
    (d / ".partial").unlink(missing_ok=True)
    try:
        for i, sc in enumerate(s["scenes"], start=1):
            v = sc["visual"]
            if v["type"] == "flux":
                prompt = flux_prompt(v)
                key = hashlib.sha256(f"{a.engine}|{gw}x{gh}|{prompt}".encode()).hexdigest()[:16]
                raw = gen / f"scene_{i:02d}_{key}.png"
                if not raw.exists() and prompt in made_for:
                    shutil.copy(made_for[prompt], raw)
                    flux_ready -= 1  # counted once, with the scene that drew it
                if not raw.exists() and store:  # made in an earlier run
                    store.fetch(raw)
                if not raw.exists():  # reused across retries of this step
                    if a.engine == "placeholder":
                        placeholder(gw, gh, i).save(raw)
                    else:
                        if not time_for_another(last_secs):
                            write_json(d / ".partial", {"done": flux_ready, "total": flux_total})
                            raise PicturesPaused(f"pictures {flux_ready} of {flux_total} saved")
                        if flux is None:
                            flux = Flux(d)
                            flux.start_server()
                        ts = time.time()
                        flux.gen(prompt, gw, gh, seed_for(a.item, i, prompt), raw)
                        last_secs = time.time() - ts
                        log(f"{a.item}: scene {i} image in {last_secs:.0f}s")
                        if store:
                            store.keep(raw)
                    made += 1
                flux_ready += 1
                made_for.setdefault(prompt, raw)
                img = Image.open(raw).convert("RGB")
                if img.size != (gw, gh):
                    raise PipelineError(f"scene {i}: image came back at the wrong size")
                img = fit_cover(img, W, H)
                if isinstance(v.get("crop"), dict):
                    img = crop_in(img, v["crop"], W, H)
                if v.get("sharp") or v.get("blur"):
                    img = soften(img, v.get("sharp"), v.get("blur") or [])
            elif v["type"] == "diagram":
                img = motion.draw_diagram(W, H, v, background)
            else:
                img = draw_card(W, H, v, pillar)
            if motion.has_motion(sc):
                img.save(out / f"scene_{i:02d}_plate.png")  # assemble.py animates labels on this
                if any(sc.get(k) for k in ("labels", "arrows")):
                    plates.append((i, img.copy(), sc))
            if sc.get("on_screen"):
                img = draw_label(img, sc["on_screen"])
            img.save(out / f"scene_{i:02d}.png")
    finally:
        if flux:
            flux.stop()
    check = d / "label_check.jpg"
    if check.exists():
        check.unlink()
    if motion.label_check(plates, W, H, check):
        log(f"{a.item}: label check sheet written ({len(plates)} scenes)")
    segs, _ = timeline(s, tts)
    kinds = {g["kind"] for g in segs}
    if "sting" in kinds:
        draw_sting(W, H, cfg["channel"]["name"]).save(out / "sting.png")
    draw_sources(W, H, [str(x) for x in s["sources"]], True).save(out / "sources.png")  # safety line on every video
    for g in segs:
        if not segment_image(d, g).exists():
            raise PipelineError("an image is missing for a segment")
    if s["format"] == "long_video":
        th = s.get("thumbnail") or {}
        idx = th.get("scene")
        if not idx:
            idx = next((i for i, sc in enumerate(s["scenes"], 1) if sc["visual"]["type"] == "flux"), None)
        bg = None
        if idx:
            raws = sorted(gen.glob(f"scene_{int(idx):02d}_*.png"))
            bg = Image.open(raws[-1]) if raws else None
        thumb = draw_thumbnail(bg, th.get("text") or [], pillar)
        thumb.save(d / "thumbnail.jpg", quality=90)
        if (d / "thumbnail.jpg").stat().st_size > 2_000_000:
            thumb.save(d / "thumbnail.jpg", quality=75)
    log(f"{a.item}: images done, generated={made}, engine={a.engine}, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    try:
        main()
    except PicturesPaused as e:
        print(f"images paused: {e}; run render again for this id to carry on")
        sys.exit(PAUSED_EXIT)
    except PipelineError as e:
        print("images failed:", e)
        sys.exit(1)
