"""Approvals, holds and feedback, plus the data for the schedule page (docs/index.html).

The page cannot change anything by itself. Its buttons open a pre-filled GitHub issue:
    [approve] 2026-12-21:weather     post it on the next run (an issue starts a run)
    [hold]    2026-12-21:weather     do not post it
    [release] 2026-12-21:weather     cancel the hold: it goes out at its normal time
    [feedback] 2026-12-21:weather    a note for later; the post still goes out
"all" in place of the job name means every post of that day. The newest command wins.
Only issues opened by the owner of the repository count.
"""
import datetime as dt
import json
import os
import re
import urllib.request

import choose
import config as cfg
import yearly

TITLE = re.compile(r"^\[(approve|hold|release|feedback)\]\s*(\d{4}-\d{2}-\d{2}):([a-z0-9_]+)\s*$")


def _api(method, path, data=None):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{path}", method=method,
        data=json.dumps(data).encode() if data else None,
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                 "Accept": "application/vnd.github+json", "User-Agent": "sector-table"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def parse(issues, owner):
    """[{number, kind, date, job, text, at, open}] oldest first; other people's issues are ignored."""
    out = []
    for i in issues:
        m = TITLE.match(i.get("title", ""))
        if m and "pull_request" not in i and i["user"]["login"].lower() == owner.lower():
            text = (i.get("body") or "").split("<!--")[0].strip()
            out.append({"number": i["number"], "kind": m[1], "date": m[2], "job": m[3],
                        "text": text[:1000], "at": i["created_at"], "open": i["state"] == "open"})
    return sorted(out, key=lambda c: (c["at"], c["number"]))


def read(now):
    """Commands of the last 10 days. Without a GitHub token (on your own computer): none."""
    if not os.environ.get("GITHUB_TOKEN") or not os.environ.get("GITHUB_REPOSITORY"):
        return []
    owner = os.environ["GITHUB_REPOSITORY"].split("/")[0]
    since = (now - dt.timedelta(days=10)).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return parse(_api("GET", f"issues?creator={owner}&state=all&since={since}&per_page=100"), owner)


def decision(commands, key):
    """'approve', 'hold' or None for one post ('2026-12-21:weather')."""
    day, job = key.split(":")
    hit = [c["kind"] for c in commands if c["kind"] != "feedback" and c["date"] == day and c["job"] in (job, "all")]
    return hit[-1] if hit and hit[-1] != "release" else None


def close_done(commands):
    """Approve and hold issues are closed once read. Feedback stays open until it is handled."""
    for c in commands:
        if c["open"] and c["kind"] != "feedback":
            try:
                _api("PATCH", f"issues/{c['number']}", {"state": "closed"})
            except Exception as e:  # cosmetic only: the command was already obeyed
                print(f"::warning::issue {c['number']} not closed: {e}")


def _closed(day):
    return day.weekday() > 4 or day in yearly.nyse_holidays(day.year)


def board(now, posted, pending, skipped, commands, live, images, captions=None, choices=None):
    """Everything the page shows. images(key) returns the picture paths still in the repository."""
    items, today = [], now.date()
    for off in range(-7, 9):
        day = today + dt.timedelta(days=off)
        if str(day) < cfg.LIVE_SINCE:
            continue
        plan = [] if _closed(day) else [e for e in cfg.SCHEDULE if str(day) >= e.get("since", "")]
        plan += [{"job": "video", "days": range(7), "time": v["time"], "video": v}
                 for v in cfg.VIDEOS if v["date"] == str(day)]
        jobs = {e["job"] for e in plan}  # below: posts from before the schedule changed
        plan += [{"job": k[11:], "days": range(7), "time": min(v["at"][11:16] for v in d.values())}
                 for k, d in posted.items() if k[:10] == str(day) and k[11:] not in jobs and d]
        for e in plan:
            if day.weekday() not in e["days"] or (e.get("when") and not yearly.is_period_end(day, e["when"][7:])):
                continue
            key = f"{day}:{e['job']}"
            pend, done, choice = pending.get(key), posted.get(key), decision(commands, key)
            if done and not pend:
                status = "posted"
            elif pend:
                status = {"hold": "held", "approve": "approved"}.get(choice, "waiting")
            elif key in skipped:
                status = "held" if skipped[key] == "held" else "missed"
            elif day < today or (day == today and now.strftime("%H:%M") > _plus(e["time"], cfg.LATE_WINDOW_MIN)
                                                     and not e.get("video")):
                if not images(key) and day < today and not e.get("video"):
                    continue  # before this post existed
                status = "missed"
            else:
                status = "held" if choice == "hold" else "planned"
            made = (choices or {}).get(key)
            name, what = (cfg.POST_NAMES.get(made["job"]) if made else choose.planned(e["job"], day)
                          if e["job"] in cfg.SLOTS else cfg.POST_NAMES.get(e["job"], (e["job"], "")))
            slot = cfg.POST_NAMES[e["job"]][0] if made and e["job"] == "pick" else ""
            video = e.get("video")
            if video:
                name, what = video["name"], video["what"]
            items.append({**({"video": cfg.VIDEO_BASE + video["file"] + ".mp4"} if video else {}), "key": key, "date": str(day), "time": e["time"], "name": name, "what": what,
                          "slot": slot, "why": (made or {}).get("why", ""), "status": status,
                          "images": [f"docs/videos/{video['file']}.jpg"] if video else (pend or {}).get("images") or images(key),
                          "caption": video["caption"] if video else (pend or {}).get("caption") or (captions or {}).get(key, ""),
                          "links": {t: v.get("url") for t, v in (done or {}).items()},
                          "notes": [{"text": c["text"], "at": c["at"], "n": c["number"], "open": c["open"]} for c in commands
                                    if c["kind"] == "feedback" and c["date"] == str(day) and c["job"] in (e["job"], "all")]})
    items.sort(key=lambda i: (i["date"], i["time"]))
    return {"updated": now.isoformat(timespec="minutes"), "live": live, "build_at": cfg.BUILD_AT, "items": items}


def _plus(hhmm, minutes):
    h, m = map(int, hhmm.split(":"))
    t = min(h * 60 + m + minutes, 1439)
    return f"{t // 60:02d}:{t % 60:02d}"
