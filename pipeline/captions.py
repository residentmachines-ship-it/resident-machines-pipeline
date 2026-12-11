"""captions.py ITEM - captions from the script text and the voice's word timings.

  work/ITEM/captions.ass  burned into the video by assemble.py (current word in amber)
  work/ITEM/captions.srt  plain captions, uploaded with the preview for Gate 3 review
Captions sit inside the platform safe zones: for 9:16 they stay above the bottom
third and away from the right-hand buttons; for 16:9 they sit low and centred.
"""
import re
import sys

from pipeline.common import PipelineError, item_dir, load_item_script, log, read_json, timeline

STYLE = {
    "short": dict(resx=1080, resy=1920, size=72, outline=6, mv=620, ml=110, mr=180, words=3, chars=22),
    "long_video": dict(resx=1920, resy=1080, size=54, outline=4, mv=70, ml=220, mr=220, words=7, chars=44),
}
AMBER_ASS = "&H0047B5FF&"   # #FFB547 as ASS BGR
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


def build(script, tts):
    st = STYLE[script["format"]]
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
            for wi, w in enumerate(ch):
                w_start = start if wi == 0 else w["start"]
                w_end = ch[wi + 1]["start"] if wi + 1 < len(ch) else end
                if w_end <= w_start:
                    continue
                parts = []
                for wj, x in enumerate(ch):
                    t = clean(x["text"])
                    parts.append(f"{{\\c{AMBER_ASS}}}{t}{{\\c&H00FAF7F5&}}" if wj == wi else t)
                events.append(f"Dialogue: 0,{ts_ass(w_start)},{ts_ass(w_end)},Cap,,0,0,0,,{' '.join(parts)}")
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
    ass, srt, n = build(script, tts)
    if n == 0:
        raise PipelineError("no captions were made")
    (d / "captions.ass").write_text(ass, encoding="utf-8")
    (d / "captions.srt").write_text(srt, encoding="utf-8")
    log(f"{item}: captions done, lines={n}")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except PipelineError as e:
        print("captions failed:", e)
        sys.exit(1)
