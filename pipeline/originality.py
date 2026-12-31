"""originality.py - hard gate against look-alike, template-made videos (autopilot intake).

YouTube's monetization rules (inauthentic content, clarified 16 Jul 2026) do not pay for generic,
repetitive or template-based videos with little variation between them, or tutorials that copy what
is already common on the platform. Every new batch therefore has to pass these checks before a
single picture is rendered. A failed check sends the item back to the writer; nothing here can be
overridden by a routine.

Three groups of checks, all pure functions (unit-tested, no network):

1. Against every earlier video (all scripts in Drive scripts/):
   * narration overlap (5-word shingles)            block at >= NARRATION_MAX
   * opening hook (first narration line)            block at >= HOOK_MAX, or the same first 3 words
   * closing line                                   block at >= CLOSER_MAX
   * title wording                                  block at >= TITLE_MAX
   * thumbnail text (long videos)                   block at >= THUMB_MAX
   * structure fingerprint (scene visual types)     block at >= STRUCTURE_MAX
   An item may name an earlier video in `replaces` (a held video it stands in for); that one is skipped.
2. Inside the batch (variety):
   * no more than MAX_SAME_HOOK_TYPE items with one hook_type
   * no more than MAX_SAME_STRUCTURE Shorts with one structure fingerprint
   * at least MIN_PILLARS pillars across the batch's Shorts
   * the same pairwise checks as group 1 between items of the batch
3. Original research, per script:
   * an `angle` line (what this video adds that common videos on the topic don't), 40+ characters
   * a `hook_type` from HOOK_TYPES
   * at least MIN_SOURCES sources with links, from at least MIN_DOMAINS different sites,
     and at least one primary source (government, standards body, university or manufacturer page)
   * a fact-check table in the script body (one row per claim)
   * ai_disclosure: true (the AI label goes on every autopilot upload)

4. Cartoon look (only Shorts with cartoon scenes: toon, wrongright, tally), the no-template rule:
   * a Short never shares its palette or its opening with the Short just before it (by id number,
     across batches)
   * the whole look (palette, opening, pointer, face, transition) is never the same as one of the
     RECENT_LOOKS Shorts before it
   * in a batch: a palette at most MAX_SAME_PALETTE times, an opening at most MAX_SAME_OPENING times,
     and with 4+ cartoon Shorts at least 2 kinds each of pointer, face and transition
   Scene layouts are already compared above (kit scene types are part of the layout fingerprint).

Prints and returns reasons only (item IDs, check names, scores), never script text.
"""
import re
from urllib.parse import urlparse

NARRATION_MAX = 0.20
HOOK_MAX = 0.45
CLOSER_MAX = 0.60
TITLE_MAX = 0.60
THUMB_MAX = 0.50
STRUCTURE_MAX = 0.85          # only nearly identical scene-by-scene layouts are blocked
MAX_SAME_HOOK_TYPE = 3
MAX_SAME_STRUCTURE = 2
MIN_PILLARS = 3
MIN_SOURCES = 3
MIN_DOMAINS = 2
MIN_ANGLE_CHARS = 40
RECENT_LOOKS = 6
MAX_SAME_PALETTE = 2
MAX_SAME_OPENING = 3
CARTOON_KINDS = ("toon", "wrongright", "tally", "versus")
REAL_KINDS = ("photo", "photovs")   # realistic look (script look: {mode: realistic})
HOOK_TYPES = ("question", "surprise", "scenario", "myth", "number", "comparison", "story")
PRIMARY_SUFFIXES = (".gov", ".gov.uk", ".gc.ca", ".gov.au", ".edu", ".ac.uk", ".edu.au", ".mil")
PRIMARY_HOSTS = (
    "energy.gov", "energystar.gov", "nist.gov", "epa.gov", "cpsc.gov", "osha.gov", "nrel.gov", "pnnl.gov",
    "iea.org", "iec.ch", "iso.org", "ashrae.org", "nfpa.org", "ul.com", "ieee.org", "ahrinet.org",
    "geappliances.com", "whirlpool.com", "carrier.com", "trane.com", "lennox.com", "daikin.com",
    "mitsubishicomfort.com", "rheem.com", "aosmith.com", "bradfordwhite.com", "leviton.com", "eaton.com",
    "se.com", "schneider-electric.com", "siemens.com", "philips.com", "signify.com", "bosch-home.com",
    "lg.com", "samsung.com", "electrolux.com", "kohler.com", "moen.com", "nest.com", "ecobee.com",
)

_WORD = re.compile(r"[a-z0-9']+")
_STOP = set("a an the and or of to in on is it its it's that this your you for with as at by be are was "
            "what why how do does can from into out up so just".split())


def words(text):
    return _WORD.findall((text or "").lower())


def content_words(text):
    return [w for w in words(text) if w not in _STOP]


def shingles(text, n=5):
    w = words(text)
    return {tuple(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def jaccard(a, b):
    a, b = set(a), set(b)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def narration(script):
    return " ".join((sc.get("narration") or "").strip() for sc in script.get("scenes") or [])


def lines(script):
    return [(sc.get("narration") or "").strip() for sc in script.get("scenes") or [] if (sc.get("narration") or "").strip()]


def structure(script):
    """Scene-by-scene layout: visual type, whether labels/arrows/flow are used, and the Remotion kit scene if any."""
    out = []
    for sc in script.get("scenes") or []:
        v = (sc.get("visual") or {})
        t = v.get("type", "?")
        if t == "flux":
            t += ":" + str(v.get("style", "cutaway"))
        extras = "".join(k[0] for k in ("labels", "arrows", "flow") if sc.get(k))
        r = sc.get("remotion") if isinstance(sc.get("remotion"), dict) else None
        kit = f">{r.get('scene')}" if r and r.get("scene") else ""
        out.append(f"{t}{'+' + extras if extras else ''}{kit}")
    return out


def seq_similarity(a, b):
    """Similarity of two layouts: 1 - edit distance / longer length."""
    if not a and not b:
        return 1.0
    m, n = len(a), len(b)
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        cur = [i] + [0] * n
        for j in range(1, n + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] != b[j - 1]))
        prev = cur
    return 1 - prev[n] / max(m, n)


def thumb_text(script):
    t = script.get("thumbnail")
    if isinstance(t, dict):
        t = " ".join(str(v) for v in t.values())
    elif isinstance(t, list):
        t = " ".join(str(v) for v in t)
    return str(t or "")


def compare(new, old):
    """Reasons `new` is too close to one earlier script `old` (empty list when it is fine)."""
    why = []
    oid = str(old.get("id"))
    s = jaccard(shingles(narration(new)), shingles(narration(old)))
    if s >= NARRATION_MAX:
        why.append(f"narration overlaps {oid} ({s:.2f})")
    nl, ol = lines(new), lines(old)
    if nl and ol:
        h = jaccard(content_words(nl[0]), content_words(ol[0]))
        if h >= HOOK_MAX:
            why.append(f"opening line like {oid} ({h:.2f})")
        elif words(nl[0])[:3] and words(nl[0])[:3] == words(ol[0])[:3]:
            why.append(f"opening starts with the same 3 words as {oid}")
        c = jaccard(content_words(nl[-1]), content_words(ol[-1]))
        if c >= CLOSER_MAX:
            why.append(f"closing line like {oid} ({c:.2f})")
    t = jaccard(content_words(new.get("title")), content_words(old.get("title")))
    if t >= TITLE_MAX:
        why.append(f"title like {oid} ({t:.2f})")
    if new.get("format") == "long_video" and old.get("format") == "long_video":
        th = jaccard(content_words(thumb_text(new)), content_words(thumb_text(old)))
        if th >= THUMB_MAX:
            why.append(f"thumbnail text like {oid} ({th:.2f})")
    if new.get("format") == old.get("format"):
        st = seq_similarity(structure(new), structure(old))
        if st >= STRUCTURE_MAX:
            why.append(f"scene layout like {oid} ({st:.2f})")
    return why


def _host(src):
    m = re.search(r"https?://\S+", str(src))
    if not m:
        return ""
    h = (urlparse(m.group(0).rstrip(").,")).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def is_primary(host):
    return bool(host) and (host.endswith(PRIMARY_SUFFIXES) or any(host == p or host.endswith("." + p)
                                                                  for p in PRIMARY_HOSTS))


def research(script, body=""):
    """Reasons the script does not show its own research (empty list when it does)."""
    why = []
    if len(str(script.get("angle") or "").strip()) < MIN_ANGLE_CHARS:
        why.append("angle missing or too short (say what this video adds)")
    if script.get("hook_type") not in HOOK_TYPES:
        why.append("hook_type missing or unknown")
    hosts = [_host(s) for s in script.get("sources") or []]
    linked = [h for h in hosts if h]
    if len(linked) < MIN_SOURCES:
        why.append(f"{len(linked)} linked sources (need {MIN_SOURCES})")
    if len(set(linked)) < MIN_DOMAINS:
        why.append(f"sources from {len(set(linked))} site(s) (need {MIN_DOMAINS})")
    if not any(is_primary(h) for h in linked):
        why.append("no primary source (government, standards body, university or manufacturer)")
    rows = [ln for ln in (body or "").splitlines() if ln.strip().startswith("|") and "---" not in ln]
    if len(rows) < 3:   # header plus at least two claims
        why.append("fact-check table missing in the script body")
    if script.get("ai_disclosure") is not True:
        why.append("ai_disclosure must be true on autopilot videos")
    return why


def batch_variety(scripts):
    """Reasons the batch as a whole is too uniform."""
    why = []
    shorts = [s for s in scripts if s.get("format") == "short"]
    counts = {}
    for s in scripts:
        counts[s.get("hook_type")] = counts.get(s.get("hook_type"), 0) + 1
    for k, n in counts.items():
        if k and n > MAX_SAME_HOOK_TYPE:
            why.append(f"{n} items use hook_type {k} (max {MAX_SAME_HOOK_TYPE})")
    layouts = {}
    for s in shorts:
        layouts.setdefault(tuple(structure(s)), []).append(str(s.get("id")))
    for ids in layouts.values():
        if len(ids) > MAX_SAME_STRUCTURE:
            why.append(f"{len(ids)} Shorts share one scene layout ({','.join(ids)})")
    pillars = {s.get("pillar") for s in shorts if s.get("pillar")}
    if len(shorts) >= 5 and len(pillars) < MIN_PILLARS:
        why.append(f"Shorts cover {len(pillars)} pillar(s) (need {MIN_PILLARS})")
    return why


def is_cartoon(script):
    """A Short with a styled look (cartoon or realistic); both go through the no-template rule."""
    return script.get("format") == "short" and any(
        isinstance(sc.get("remotion"), dict) and sc["remotion"].get("scene") in CARTOON_KINDS + REAL_KINDS
        for sc in script.get("scenes") or [])


def mode(script):
    lk = script.get("look")
    return "realistic" if isinstance(lk, dict) and lk.get("mode") == "realistic" else "cartoon"


def _keys(script):
    """The five look keys: colour (palette or grade), opening, two motion keys, transition."""
    if mode(script) == "realistic":
        return ("grade", "opening", "focus", "camera", "transition")
    return ("palette", "opening", "pointer", "face", "transition")


def look(script):
    """The video's cartoon look: palette, opening, pointer, face, transition (filled from the id when unset)."""
    from pipeline.remotion_scenes import style_for
    from pipeline.short_openings import opening_of
    st = style_for(str(script.get("id")), script)
    block = script.get("look") if mode(script) == "realistic" else script.get("cartoon")
    declared = block.get("opening") if isinstance(block, dict) else None
    found = opening_of(script) or ["?"]
    st["opening"] = declared or found[0]
    return st


def _short_no(sid):
    m = re.match(r"^RM-S(\d+)$", str(sid))
    return int(m.group(1)) if m else None


def look_reasons(scripts, history):
    """{id: [reasons]} for the new cartoon Shorts in `scripts` (no-template rule, group 4)."""
    new_ids = {str(s.get("id")) for s in scripts}
    seen, ordered = set(), []
    for s in list(history) + list(scripts):
        sid = str(s.get("id"))
        if sid in seen or _short_no(sid) is None or not is_cartoon(s):
            continue
        seen.add(sid)
        ordered.append(s)
    ordered.sort(key=lambda s: _short_no(s.get("id")))
    per = {}
    for i, s in enumerate(ordered):
        sid = str(s.get("id"))
        if sid not in new_ids:
            continue
        why, me, keys = [], look(s), _keys(s)
        if i > 0:
            prev = ordered[i - 1]
            pl = look(prev)
            if mode(prev) == mode(s):
                for k in keys[:2]:
                    if me[k] == pl[k]:
                        why.append(f"same {mode(s)} {k} ({me[k]}) as {prev.get('id')}, the Short before it")
            elif me["opening"] == pl["opening"]:
                why.append(f"same opening ({me['opening']}) as {prev.get('id')}, the Short before it")
        for old in ordered[max(0, i - RECENT_LOOKS):i]:
            if mode(old) == mode(s) and all(me[k] == look(old)[k] for k in keys):
                why.append(f"same {mode(s)} look as {old.get('id')} ({', '.join(keys)})")
                break
        per[sid] = why
    return per


def look_variety(scripts):
    """Batch reasons for the cartoon looks (group 4)."""
    why = []
    styled = [s for s in scripts if is_cartoon(s)]
    counts = {}
    for s in styled:
        o = look(s)["opening"]
        counts[o] = counts.get(o, 0) + 1
    for v, n in counts.items():
        if n > MAX_SAME_OPENING:
            why.append(f"{n} Shorts use opening {v} (max {MAX_SAME_OPENING})")
    for m in ("cartoon", "realistic"):
        cs = [s for s in styled if mode(s) == m]
        if not cs:
            continue
        keys = _keys(cs[0])
        counts = {}
        for s in cs:
            v = look(s)[keys[0]]
            counts[v] = counts.get(v, 0) + 1
        for v, n in counts.items():
            if n > MAX_SAME_PALETTE:
                why.append(f"{n} {m} Shorts use {keys[0]} {v} (max {MAX_SAME_PALETTE})")
        if len(cs) >= 4:
            for k in keys[2:]:
                if len({look(s)[k] for s in cs}) < 2:
                    why.append(f"every {m} Short uses the same {k}; vary it")
    return why


def check_batch(items, history):
    """items: [(script, body)], history: [script]. Returns ({id: [reasons]}, [batch reasons]).

    Each item is compared with every earlier video and with the items before it in the batch.
    An item with any reason is rejected; batch reasons reject the whole batch.
    """
    per = {}
    accepted = []
    looks = look_reasons([s for s, _ in items], history)
    for script, body in items:
        sid = str(script.get("id"))
        skip = {str(x) for x in (script.get("replaces") or [])} if isinstance(script.get("replaces"), list) \
            else {str(script.get("replaces"))} if script.get("replaces") else set()
        why = research(script, body)
        for old in history:
            if str(old.get("id")) in skip or str(old.get("id")) == sid:
                continue
            why += compare(script, old)
        for prev in accepted:
            why += [w + " (same batch)" for w in compare(script, prev)]
        why += looks.get(sid, [])
        per[sid] = why
        if not why:
            accepted.append(script)
    return per, batch_variety([s for s, _ in items]) + look_variety([s for s, _ in items])
