#!/usr/bin/env python3
"""YB-Sync Autopilot trend hunter.

    hunt.py --dry-run     show today's picks (nothing is uploaded)
    hunt.py --plan        print picks as "url<TAB>publish_at<TAB>title" lines (used by run.sh)
    hunt.py --due         exit 0 if today's run is due (after run_at, not done yet)
    hunt.py --mark-done   remember that today's run happened
"""
import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import yb  # noqa: E402  (config, history, quota helpers)
import yt_dlp  # noqa: E402

CFG = yb.CFG
STAMP = os.path.join(yb.BASE_DIR, "autopilot", ".last_run")
# YouTube search filters: "newest first + under 4 min" and "under 4 min" (relevance)
SEARCH_FILTERS = ("CAISAhgB", "EgIYAQ%3D%3D")


def _tz():
    raw = str(CFG.get("utc_offset", "+05:30")).strip()
    sign = -1 if raw.startswith("-") else 1
    hh, _, mm = raw.lstrip("+-").partition(":")
    return timezone(sign * timedelta(hours=int(hh or 0), minutes=int(mm or 0)))


TZ = _tz()


def _times(key, default):
    out = []
    for part in str(CFG.get(key, default)).split(","):
        hh, _, mm = part.strip().partition(":")
        if hh.isdigit():
            out.append((int(hh), int(mm or 0)))
    return sorted(out)


def _num(key, default):
    try:
        return int(str(CFG.get(key, default)).strip())
    except ValueError:
        return default


def _ydl(extra=None):
    opts = {"quiet": True, "no_warnings": True, "skip_download": True,
            "js_runtimes": {"deno": {}, "node": {}}}
    opts.update(extra or {})
    return yt_dlp.YoutubeDL(opts)


def search(keyword, limit=50):
    found = {}
    for sp in SEARCH_FILTERS:
        url = f"https://www.youtube.com/results?search_query={quote_plus(keyword + ' shorts')}&sp={sp}"
        with _ydl({"extract_flat": "in_playlist", "playlistend": limit}) as ydl:
            info = ydl.extract_info(url, download=False)
        for e in info.get("entries") or []:
            if e and e.get("id"):
                found.setdefault(e["id"], e)
    return list(found.values())


def details(video_id):
    with _ydl() as ydl:
        return ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)


def publish_slots(count):
    now = datetime.now(TZ)
    slots = []
    for day in range(3):
        d = (now + timedelta(days=day)).date()
        for hh, mm in _times("publish_at", "09:00"):
            t = datetime(d.year, d.month, d.day, hh, mm, tzinfo=TZ)
            if t > now + timedelta(minutes=20):
                slots.append(t.isoformat(timespec="seconds"))
    return slots[:count]


def pick():
    needed = yb.PER_DAY - yb.uploads_today()
    if needed <= 0:
        return []
    keywords = [k.strip() for k in str(CFG.get("keywords", "")).split(",") if k.strip()]
    if not keywords:
        sys.exit("[-] No keywords in autopilot/config.ini")
    max_dur, min_views = _num("max_duration", 180), _num("min_views", 10000)
    max_age_h = _num("max_age_days", 14) * 24
    done = yb.uploaded_ids()

    cands = {}
    for kw in keywords:
        try:
            entries = search(kw)
        except Exception as e:
            print(f"[-] Search failed for '{kw}': {e}", file=sys.stderr)
            continue
        for e in entries:
            dur, views = e.get("duration") or 0, e.get("view_count") or 0
            if e["id"] in done or (dur and dur > max_dur) or (views and views < min_views):
                continue
            cands.setdefault(e["id"], e)

    # Full details only for the most-viewed candidates (keeps requests low).
    top = sorted(cands.values(), key=lambda e: e.get("view_count") or 0, reverse=True)[: min(18, needed * 3)]
    now = datetime.now(timezone.utc).timestamp()
    scored = []
    for e in top:
        try:
            info = details(e["id"])
        except Exception as err:
            print(f"[-] Skipping {e['id']}: {err}", file=sys.stderr)
            continue
        views, dur, ts = info.get("view_count") or 0, info.get("duration") or 0, info.get("timestamp")
        if not ts and info.get("upload_date"):
            ts = datetime.strptime(info["upload_date"], "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()
        age_h = max((now - ts) / 3600, 1) if ts else max_age_h
        if dur > max_dur or views < min_views or age_h > max_age_h * 4:
            continue
        scored.append({"id": info["id"], "url": info.get("webpage_url") or e.get("url"),
                       "title": (info.get("title") or "").replace("\t", " "),
                       "views": views, "age_h": round(age_h), "score": round(views / age_h),
                       "recent": age_h <= max_age_h})
    # Recent videos first (by views/hour); older ones only fill the remaining slots.
    scored.sort(key=lambda x: (x["recent"], x["score"]), reverse=True)
    picks = scored[:needed]
    for p, slot in zip(picks, publish_slots(len(picks))):
        p["publish_at"] = slot
    return [p for p in picks if p.get("publish_at")]


def is_due():
    now = datetime.now(TZ)
    hh, mm = (_times("run_at", "07:00") or [(7, 0)])[0]
    if (now.hour, now.minute) < (hh, mm):
        return False
    try:
        return open(STAMP).read().strip() != now.date().isoformat()
    except OSError:
        return True


def main():
    ap = argparse.ArgumentParser(description="YB-Sync Autopilot trend hunter")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--plan", action="store_true")
    g.add_argument("--due", action="store_true")
    g.add_argument("--mark-done", action="store_true")
    a = ap.parse_args()

    if a.due:
        sys.exit(0 if is_due() else 1)
    if a.mark_done:
        with open(STAMP, "w") as f:
            f.write(datetime.now(TZ).date().isoformat())
        return

    picks = pick()
    if a.plan:
        for p in picks:
            print(f"{p['url']}\t{p['publish_at']}\t{p['title']}")
        return
    print(f"Today so far: {yb.uploads_today()}/{yb.PER_DAY}. Picks: {len(picks)}")
    for p in picks:
        print(f"  {p['publish_at'][11:16]}  {p['views']:>9,} views  {p['age_h']:>4}h old  {p['score']:>7,}/h  {p['title'][:60]}")


if __name__ == "__main__":
    main()
