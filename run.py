"""The Sector Table autopost.

  python run.py due        Build all posts of today (from BUILD_AT, New York time).
  python run.py publish    Send the built posts that are approved or whose time has come,
                           and write state/board.json. Dry run unless POSTING=live.
  python run.py check      Test the Meta token and IDs. Reads only, posts nothing.
  python run.py preview JOB [YYYY-MM-DD]
                           Build one post into preview/ and print its caption.
                           JOB: weather, league, scoreboard, cart, distance, squares

Options for testing:  --now "2026-11-25 16:40"  pretends it is that New York time.

Safety rules:
- Posts only on days the US market was open (the S&P 500 fund has a price for today).
- Posts nothing if prices are missing, stale or show an unbelievable one-day move.
- Saves each platform post to state/posted.json right after it succeeds,
  so a crash or a second run never posts the same item twice.
"""
import datetime as dt
import json
import os
import shutil
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import choose
import config as cfg
import market_data as md
import posts
import publish
import review
import yearly

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "state"
POSTED = STATE / "posted.json"
PENDING = STATE / "pending.json"
SKIPPED = STATE / "skipped.json"   # held or too late: never posted
CHOICES = STATE / "choices.json"   # which chart filled each slot, and why
BOARD = STATE / "board.json"       # what the schedule page shows
POSTS_DIR = ROOT / "posts"
NY = ZoneInfo("America/New_York")
KEEP_DAYS = 14  # images older than this are deleted from the repository


def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def save(path, data):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True))


def now_ny(argv):
    if "--now" in argv:
        return dt.datetime.fromisoformat(argv[argv.index("--now") + 1]).replace(tzinfo=NY)
    return dt.datetime.now(NY)


def due_jobs(now, posted, pending, skipped=()):
    """Today's posts that still have to be built. All of them are built from BUILD_AT on."""
    out = []
    at = lambda hhmm: now.replace(hour=int(hhmm[:2]), minute=int(hhmm[3:]), second=0, microsecond=0)
    for entry in cfg.SCHEDULE:
        if now.weekday() not in entry["days"] or str(now.date()) < entry.get("since", ""):
            continue
        when = entry.get("when", "")
        if when.startswith("end_of_") and not yearly.is_period_end(now.date(), when[7:]):
            continue
        if not (at(cfg.BUILD_AT) <= now < at(entry["time"]) + dt.timedelta(minutes=cfg.LATE_WINDOW_MIN)):
            continue
        key = f"{now.date()}:{entry['job']}"
        done = posted.get(key, {})
        if key in pending or key in skipped or all(t in done for t in publish.targets(entry["kind"])):
            continue
        out.append((key, entry))
    return out


def get_prices(jobs, day):
    need = {cfg.MARKET[1]} | {t for j in jobs for t in posts.tickers_for(j)}
    stocks = {t for _, t in cfg.BIG_COMPANIES} | {
        t for k in cfg.INDEXES for t, _ in posts.index_members(k)[1]}
    prices = md.fetch_all(sorted(need), optional=stocks)
    prices = {t: [x for x in s if x[0] <= day] for t, s in prices.items()}
    if prices[cfg.MARKET[1]][-1][0] != day:
        return None  # market closed today (weekend day or holiday)
    # Funds and indices move slowly: a big one-day move there is more likely a data error.
    # Single stocks are not checked: a real +100% day happens (Moderna, Aug 19, 2026).
    funds = [t for _, t in cfg.SECTORS] + [cfg.MARKET[1], cfg.INDEX] + [
        v[1] for v in cfg.INDEXES.values()]
    md.check_daily_moves({t: prices[t] for t in funds if t in prices}, cfg.MAX_DAILY_MOVE)
    return prices


def clean_old_images(today):
    if not POSTS_DIR.exists():
        return
    for folder in POSTS_DIR.iterdir():
        try:
            if (today - dt.date.fromisoformat(folder.name)).days > KEEP_DAYS:
                shutil.rmtree(folder)
        except ValueError:
            pass


def commands_now(now):
    """The owner's approvals and holds. If GitHub cannot be read, posts go out on time as usual."""
    try:
        return review.read(now)
    except Exception as e:
        print(f"::warning::Approvals could not be read, posts go out on time. {e}", flush=True)
        return []


def write_board(now, commands):
    choices = load(CHOICES, {})
    month = str(now.date() - dt.timedelta(days=30))
    choices = {k: c for k, c in choices.items() if k > month}
    save(CHOICES, choices)
    job = lambda key: choices.get(key, {}).get("job", key.split(":")[1])
    images = lambda key: [p.relative_to(ROOT).as_posix() for p in
                          sorted((POSTS_DIR / key.split(":")[0]).glob(f"{job(key)}_2*.jpg"))]
    save(BOARD, review.board(now, load(POSTED, {}), load(PENDING, {}), load(SKIPPED, {}), commands,
                             publish.live(), images,
                             {i["key"]: i["caption"] for i in load(BOARD, {}).get("items", [])}, choices))


def add_videos(now, posted, pending, skipped):
    """Finished videos of today (videos.json). They need no prices, so weekends are fine."""
    for v in cfg.VIDEOS:
        key = f"{v['date']}:video"
        if v["date"] != str(now.date()) or key in pending or key in skipped or all(
                t in posted.get(key, {}) for t in publish.targets(["reel"])):
            continue
        pending[key] = {"job": "video", "kind": ["reel"], "caption": v["caption"], "time": v["time"],
                        "images": [f"docs/videos/{v['file']}.jpg"],
                        "urls": [cfg.VIDEO_BASE + v["file"] + x for x in (".mp4", ".jpg")]}
        print(f"Added {key}: {v['name']}", flush=True)
        save(PENDING, pending)


def cmd_due(argv):
    now = now_ny(argv)
    posted, pending, skipped = load(POSTED, {}), load(PENDING, {}), load(SKIPPED, {})
    add_videos(now, posted, pending, skipped)
    jobs = due_jobs(now, posted, pending, skipped)
    clean_old_images(now.date())
    if not jobs:
        print(f"{now:%Y-%m-%d %H:%M} ET: nothing to build.")
        return
    prices = get_prices([e["job"] for _, e in jobs], now.date())
    if prices is None:
        print(f"{now:%Y-%m-%d} ET: US market closed today. Nothing posted.")
        return
    out_dir = POSTS_DIR / str(now.date())
    choices = load(CHOICES, {})
    for key, entry in jobs:
        # One post with a data problem must not stop the others. A slot then takes its next chart.
        tries = ([(entry["job"], "")] if entry["job"] not in cfg.SLOTS else
                 choose.options(entry["job"], prices, now.date(), choices))
        for job, why in tries[:4]:
            try:
                images, caption = posts.build(job, prices, now.date(), out_dir)
                break
            except md.DataError as e:
                print(f"::warning::{key}: {job} has a data problem: {e}", flush=True)
        else:
            print(f"::error::SKIPPED {key}, nothing posted for it.", flush=True)
            continue
        if entry["job"] in cfg.SLOTS:
            choices[key] = {"job": job, "why": why}
            save(CHOICES, choices)
        pending[key] = {"job": job, "kind": entry["kind"], "caption": caption, "time": entry["time"],
                        "images": [p.relative_to(ROOT).as_posix() for p in images]}
        if "story" in entry["kind"]:
            try:
                pending[key]["story"] = posts.story_image(images[0]).relative_to(ROOT).as_posix()
            except Exception as e:  # the feed picture is used instead
                print(f"::warning::{key}: no story picture ({type(e).__name__}: {e})", flush=True)
        print(f"Built {key} ({job}): {', '.join(pending[key]['images'])}", flush=True)
        save(PENDING, pending)


def cmd_publish(argv):
    now = now_ny(argv)
    posted, pending, skipped = load(POSTED, {}), load(PENDING, {}), load(SKIPPED, {})
    is_live, commands = publish.live(), commands_now(now)
    base = os.environ.get("IMAGE_BASE_URL", "")
    failures = 0
    for key, item in list(pending.items()):
        choice = review.decision(commands, key)
        if key.split(":")[0] != str(now.date()):  # yesterday's numbers are never posted
            skipped[key] = "held" if choice == "hold" else "late"
            del pending[key]
            print(f"Dropped {key}: {skipped[key]}")
            continue
        if choice == "hold":
            print(f"On hold: {key}")
            continue
        if choice != "approve" and f"{now:%H:%M}" < item.get("time", "00:00"):
            print(f"Waiting until {item['time']} ET: {key}")
            continue
        urls = item.get("urls") or [base + p for p in item["images"]]
        done = posted.setdefault(key, {})
        for target in publish.targets(item["kind"]):
            if target in done:
                continue
            if not is_live:
                print(f"[dry run] {key} -> {target}: {urls}")
                continue
            try:
                done[target] = {"id": publish.send(target, [base + item["story"]] if target == "instagram_story"
                                                   and item.get("story") else urls, item["caption"]),
                                "at": dt.datetime.now(NY).isoformat(timespec="seconds")}
                print(f"Posted {key} -> {target}: {done[target]['id']}")
            except publish.PublishError as e:
                failures += 1
                print(f"FAILED {key} -> {target}: {e}")
            save(POSTED, posted)  # save after every attempt, never lose a success
        if not is_live:
            posted.pop(key, None)
        if not is_live or all(t in done for t in publish.targets(item["kind"])):
            del pending[key]
        save(PENDING, pending)
    save(PENDING, pending)
    week = str(now.date() - dt.timedelta(days=8))
    for key in [k for k in skipped if k < week]:
        del skipped[key]
    save(SKIPPED, skipped)
    if is_live:  # addresses of the public posts, for the schedule page
        for key, done in posted.items():
            for target, v in done.items():
                if key >= week and "url" not in v:
                    v["url"] = publish.permalink(target, v["id"])
        save(POSTED, posted)
    write_board(now, commands)
    if commands:
        review.close_done(commands)
    if failures:
        sys.exit(1)  # makes the workflow run red, so GitHub emails you


def cmd_check(argv):
    missing = [k for k in ("META_PAGE_TOKEN", "IG_USER_ID", "FB_PAGE_ID") if not os.environ.get(k)]
    if missing:
        sys.exit(f"Missing GitHub secrets: {', '.join(missing)}")
    try:
        print("\n".join(publish.check()))
        if publish.threads_ready():
            print("\n".join(publish.threads_check()))
    except publish.PublishError as e:
        sys.exit(f"CHECK FAILED: {e}")


def cmd_preview(argv):
    job = argv[1]
    day = dt.date.fromisoformat(argv[2]) if len(argv) > 2 and not argv[2].startswith("--") \
        else now_ny(argv).date()
    prices = md.fetch_all(sorted(set(posts.tickers_for(job)) | {cfg.MARKET[1]}),
                          optional={t for _, t in cfg.BIG_COMPANIES} | {
                              t for k in cfg.INDEXES for t, _ in posts.index_members(k)[1]})
    prices = {t: [x for x in s if x[0] <= day] for t, s in prices.items()}
    if prices[cfg.MARKET[1]][-1][0] != day:
        sys.exit(f"The US market has no close for {day}. Pick a trading day.")
    images, caption = posts.build(job, prices, day, ROOT / "preview")
    print("\n".join(str(p) for p in images))
    print("-" * 60)
    print(caption)


def cmd_youtube_test(argv):
    """Builds the November 2026 S&P 500 video and uploads it to YouTube as PRIVATE."""
    if not publish.youtube_ready():
        sys.exit("Missing GitHub secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN")
    files, lines = yearly.build("month_sp500", dt.date(2026, 11, 30), ROOT / "preview")
    try:
        vid = publish.youtube_short(str(files[0]), "\n".join(lines), privacy="private")
    except publish.PublishError as e:
        sys.exit(f"YOUTUBE TEST FAILED: {e}")
    print(f"Uploaded as a private video: https://youtube.com/shorts/{vid}")


if __name__ == "__main__":
    args = sys.argv[1:]
    commands = {"due": cmd_due, "publish": cmd_publish, "preview": cmd_preview,
                "check": cmd_check, "youtube_test": cmd_youtube_test}
    if not args or args[0] not in commands:
        sys.exit(__doc__)
    try:
        commands[args[0]](args)
    except md.DataError as e:
        print(f"::error::STOPPED, nothing posted. The next run tries again. Data problem: {e}", flush=True)
        sys.exit(1)
