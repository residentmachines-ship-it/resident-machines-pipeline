"""captions.py ITEM - captions from the script text and the voice's word timings.

  work/ITEM/captions.ass  burned into the video by assemble.py (current word in amber)
  work/ITEM/captions.srt  plain captions, uploaded with the preview for Gate 3 review
Captions sit inside the platform safe zones: for 9:16 they stay above the bottom
third and away from the right-hand buttons; for 16:9 they sit low and centred.
"""
import re
import sys

from pipeline.common import FONTS, PipelineError, item_dir, load_item_script, log, read_json, timeline

STYLE = {
    "short": dict(resx=1080, resy=1920, size=72, outline=6, mv=620, ml=110, mr=180, words=3, chars=22),
    "long_video": dict(resx=1920, resy=1080, size=54, outline=4, mv=70, ml=220, mr=220, words=7, chars=44),
}
AMBER_ASS = "&H0047B5FF&"   # #FFB547 as ASS BGR
INK_ASS = "&H00261710&"     # #0E1726 as ASS BGR
BOX_PAD_X, BOX_PAD_Y = 14, 8


class WordBox:
    """Cartoon mix: the spoken word sits in a bright amber box (word-by-word highlight).

    The box is an ASS drawing on a layer under the caption, placed from Inter Bold's own widths, so it
    lines up with libass's text. A line that might wrap keeps the plain amber-word highlight instead."""

    def __init__(self, st):
        from PIL import ImageFont
        path = FONTS / "Inter-Bold.otf"
        probe = ImageFont.truetype(str(path), 1000)
        asc, desc = probe.getmetrics()
        self.em = st["size"] * 1000 / (asc + desc)   # libass sizes a font by ascent + descent, not by em
        self.font = ImageFont.truetype(str(path), max(1, round(self.em)))
        self.st = st
        self.width = st["resx"] - st["ml"] - st["mr"]
        self.cx = st["ml"] + self.width / 2
        self.bottom = st["resy"] - st["mv"]

    def w(self, text):
        return self.font.getlength(text)

    def boxes(self, texts):
        """[(x0, y0, x1, y1)] for each word of a one-line caption, or None if it might wrap."""
        line = " ".join(texts)
        total = self.w(line)
        if total > self.width * 0.96:
            return None
        x = self.cx - total / 2
        top = self.bottom - self.st["size"]
        out = []
        for i, t in enumerate(texts):
            ww = self.w(t)
            out.append((round(x - BOX_PAD_X), round(top - BOX_PAD_Y), round(x + ww + BOX_PAD_X), round(self.bottom + BOX_PAD_Y)))
            x += ww + self.w(" ")
        return out


def box_event(start, end, box):
    x0, y0, x1, y1 = box
    r = 14
    d = (f"m {x0 + r} {y0} l {x1 - r} {y0} b {x1} {y0} {x1} {y0} {x1} {y0 + r} l {x1} {y1 - r} b {x1} {y1} {x1} {y1} {x1 - r} {y1} "
         f"l {x0 + r} {y1} b {x0} {y1} {x0} {y1} {x0} {y1 - r} l {x0} {y0 + r} b {x0} {y0} {x0} {y0} {x0 + r} {y0}")
    return (f"Dialogue: 0,{ts_ass(start)},{ts_ass(end)},Cap,,0,0,0,,{{\\an7\\pos(0,0)\\p1\\bord5\\shad0"
            f"\\1c{AMBER_ASS}\\3c{INK_ASS}}}{d}{{\\p0}}")
PUNCT = re.compile(r"^[^\w]+$")


def merge_tokens(words):
    """Attach punctuation tokens to the word before them."""
    out = []
    for w in words:
        txt = w["text"]
        if not txt:
            continue
        if PUNCT.match(txt) and out:
            out[-1]["text"] += txt
            out[-1]["ws"] = w.get("ws", True)
            out[-1]["end"] = max(out[-1]["end"], w["end"])
            continue
        out.append(dict(w))
    return out


def chunk(words, max_words, max_chars):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cand = " ".join(x["text"] for x in cur + [w])
        if cur and (len(cur) >= max_words or len(cand) > max_chars or w["start"] - cur[-1]["end"] > 0.6):
            chunks.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.!?;:]$", w["text"]) or (re.search(r",$", w["text"]) and len(cur) >= 2):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def ts_ass(t):
    t = max(t, 0)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def ts_srt(t):
    ms = int(round(max(t, 0) * 1000))
    h, r = divmod(ms, 3600000)
    m, r = divmod(r, 60000)
    s, ms = divmod(r, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def clean(t):
    return t.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def build(script, tts, word_box=False):
    st = STYLE[script["format"]]
    wb = WordBox(st) if word_box and script["format"] == "short" else None
    segs, total = timeline(script, tts)
    events, srt = [], []
    for seg in segs:
        words = merge_tokens(seg["words"])
        chunks = chunk(words, st["words"], st["chars"])
        seg_end = seg["start"] + seg["duration"]
        for ci, ch in enumerate(chunks):
            start = ch[0]["start"]
            nxt = chunks[ci + 1][0]["start"] if ci + 1 < len(chunks) else None
            end = min(nxt if nxt is not None else ch[-1]["end"] + 0.35, seg_end)
            if end <= start:
                end = start + 0.3
            srt.append((start, end, " ".join(clean(w["text"]) for w in ch)))
            texts = [clean(x["text"]) for x in ch]
            boxes = wb.boxes(texts) if wb else None
            for wi, w in enumerate(ch):
                w_start = start if wi == 0 else w["start"]
                w_end = ch[wi + 1]["start"] if wi + 1 < len(ch) else end
                if w_end <= w_start:
                    continue
                parts = []
                for wj, t in enumerate(texts):
                    if wj != wi:
                        parts.append(t)
                    elif boxes:   # dark word on the amber box
                        parts.append(f"{{\\c{INK_ASS}\\bord0\\shad0}}{t}{{\\c&H00FAF7F5&\\bord{st['outline']}\\shad2}}")
                    else:
                        parts.append(f"{{\\c{AMBER_ASS}}}{t}{{\\c&H00FAF7F5&}}")
                if boxes:
                    events.append(box_event(w_start, w_end, boxes[wi]))
                events.append(f"Dialogue: 1,{ts_ass(w_start)},{ts_ass(w_end)},Cap,,0,0,0,,{' '.join(parts)}")
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {st['resx']}
PlayResY: {st['resy']}
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Inter,{st['size']},&H00FAF7F5,&H00FAF7F5,&H00261710,&H96261710,-1,0,0,0,100,100,0,0,1,{st['outline']},2,2,{st['ml']},{st['mr']},{st['mv']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass = head + "\n".join(events) + "\n"
    srt_txt = "\n".join(f"{n}\n{ts_srt(a)} --> {ts_srt(b)}\n{t}\n" for n, (a, b, t) in enumerate(srt, start=1))
    return ass, srt_txt, len(srt)


def main(item):
    d = item_dir(item)
    script = load_item_script(item)
    tts = read_json(d / "tts.json")
    cfg = read_json(d / "config.json") if (d / "config.json").exists() else {}
    from pipeline import remotion_scenes
    box = remotion_scenes.mode(cfg, item) == "mixed" and (remotion_scenes.cartoon(cfg, item) or remotion_scenes.realistic(cfg, item))
    ass, srt, n = build(script, tts, word_box=box)
    if n == 0:
        raise PipelineError("no captions were made")
    (d / "captions.ass").write_text(ass, encoding="utf-8")
    (d / "captions.srt").write_text(srt, encoding="utf-8")
    log(f"{item}: captions done, lines={n}{', word box' if box else ''}")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except PipelineError as e:
        print("captions failed:", e)
        sys.exit(1)
