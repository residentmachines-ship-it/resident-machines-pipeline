"""scheduler.py - picks publish slots from the cadence in config.yaml (pure functions, unit-tested).

Cadence (config.yaml `cadence`): Shorts daily 12:00 America/New_York, long videos Wed and Sat 15:00.
A slot is free when no row with status APPROVED or PUBLISHED (or a platform post) already holds it.
Slots are written as ISO times with the New York offset, e.g. 2027-01-06T12:00:00-05:00.
"""
import datetime as dt
from zoneinfo import ZoneInfo

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MIN_LEAD = dt.timedelta(minutes=90)   # publish needs a run before the slot (10:30 UTC run, IG at 15:15/16:15)
HOLDING = {"APPROVED", "PUBLISHED"}


def cadence_for(cfg, fmt):
    for c in cfg.get("cadence") or []:
        if c.get("format") == fmt:
            return c
    raise ValueError(f"no cadence for format {fmt}")


def slot_times(cfg, fmt, start, days=60):
    """Every cadence slot for `fmt` from `start` (aware datetime) for `days` days, in order."""
    c = cadence_for(cfg, fmt)
    tz = ZoneInfo(c.get("timezone", "America/New_York"))
    wanted = {DAYS.index(d) for d in c.get("days") or DAYS}
    local = start.astimezone(tz)
    out = []
    for n in range(days + 1):
        day = (local + dt.timedelta(days=n)).date()
        if day.weekday() not in wanted:
            continue
        for hhmm in c.get("slots") or ["12:00"]:
            h, m = (int(x) for x in hhmm.split(":"))
            t = dt.datetime(day.year, day.month, day.day, h, m, tzinfo=tz)
            if t >= start:
                out.append(t)
    return sorted(out)


def taken(rows, fmt, parse_time):
    out = set()
    for r in rows:
        if r.get("format") != fmt or not r.get("slot"):
            continue
        if r.get("status") in HOLDING or r.get("yt_post_id") or r.get("fb_post_id") or r.get("ig_post_id"):
            try:
                t = parse_time(r["slot"])
            except Exception:
                continue
            if t:
                out.add(t.astimezone(dt.timezone.utc))
    return out


def assign(cfg, rows, items, now, parse_time):
    """items: [(id, format)] in the order they should go out. Returns {id: slot_iso}."""
    out = {}
    for fmt in {f for _, f in items}:
        busy = taken(rows, fmt, parse_time)
        free = [t for t in slot_times(cfg, fmt, now + MIN_LEAD) if t.astimezone(dt.timezone.utc) not in busy]
        for i, f in items:
            if f != fmt:
                continue
            if not free:
                raise ValueError("no free slot in the next 60 days")
            out[i] = free.pop(0).isoformat()
    return out
