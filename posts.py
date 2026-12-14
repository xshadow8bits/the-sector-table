"""Turn prices into finished posts: images plus caption.

Every number in a title, deck or caption comes from the price data.
Nothing is written by hand, so the text always matches the chart.
"""
import calendar
import datetime as dt
from collections import OrderedDict
from pathlib import Path

import charts as C
import config as cfg
import glass as G
from market_data import DataError, close_on_or_before, high_52w, year_start_close

T = G.THEME if cfg.BRAND["theme"] == "glass" else C.THEMES[cfg.BRAND["theme"]]


def label(day):
    return f"{day:%b} {day.day}, {day.year}"


def tickers_for(job):
    sectors = [t for _, t in cfg.SECTORS]
    return {
        "weather": sectors + [cfg.MARKET[1]],
        "league": sectors,
        "distance": sectors,
        "scoreboard": [t for _, ts in cfg.SCOREBOARD for t in ts],
        "cart": [t for _, t in cfg.SHOPPING_CART],
        "squares": [cfg.MARKET[1]],
    }[job]


def caption(lines):
    body = "\n".join(lines).replace("−", "-")  # plain minus is easier to read in captions
    return (f"{body}\n\nFollow {cfg.BRAND['handle']} for the stock market in plain English."
            f"\n\n{cfg.DISCLAIMER}\n.\n{cfg.HASHTAGS}")


def new_post(series_name, day, title, deck):
    return C.Post(T, cfg.BRAND, series_name, label(day), day.isocalendar()[1], title, deck)


def _last(prices, ticker, day):
    """Close on `day` and the close before it. Fails if `day` has no price."""
    s = prices[ticker]
    if s[-1][0] != day:
        raise DataError(f"{ticker}: last price is for {s[-1][0]}, expected {day}")
    return s[-1][1], s[-2][1]


def _ytd(prices, ticker, day):
    s = prices[ticker]
    return close_on_or_before(s, day)[1] / year_start_close(s, day.year) - 1


# --------------------------------------------------------------------- weather
def weather(prices, day, out):
    def move(t):
        c, p = _last(prices, t, day)
        return c / p - 1

    secs = sorted(({"name": n, "sub": t, "value": move(t)} for n, t in cfg.SECTORS),
                  key=lambda r: -r["value"])
    mkt = {"name": cfg.MARKET[0], "sub": cfg.MARKET[1], "value": move(cfg.MARKET[1]), "hot": True}
    best, worst = secs[0], secs[-1]
    for r in secs:
        r["hot"] = r is best
    n_up = sum(r["value"] > 0 for r in secs)
    title = (f"{best['name']} had the sunniest day" if best["value"] > 0
             else "No sunshine on Wall Street today")
    deck = f"S&P 500 {C.pct(mkt['value'])} today. {n_up} of {len(secs)} sectors went up."
    path = out / f"weather_{day}.png"
    if cfg.WEATHER_STYLE == "glass":
        p = C.Post(G.THEME, cfg.BRAND, "Market weather", label(day), day.isocalendar()[1],
                   title, deck)
        G.weather_map(p, [mkt] + secs, path)
    else:
        p = new_post("Market weather", day, title, deck)
        C.weather_map(p, [mkt] + secs, path)
    cap = caption([
        f"Market weather for {day:%A}, {label(day)}.",
        "",
        f"Sunniest: {best['name']} {C.pct(best['value'])} ({C.weather_kind(best['value'])})",
        f"Stormiest: {worst['name']} {C.pct(worst['value'])} ({C.weather_kind(worst['value'])})",
        f"Whole market (S&P 500): {C.pct(mkt['value'])}",
        "",
        f"{n_up} of {len(secs)} sectors went up today.",
    ])
    return [path], cap


# ---------------------------------------------------------------------- league
def league(prices, day, out):
    rows = []
    for n, t in cfg.SECTORS:
        s = prices[t]
        start = year_start_close(s, day.year)
        end_day, end = close_on_or_before(s, day)
        if end_day != day:
            raise DataError(f"{t}: no close for {day}")
        idx = [d for d, _ in s].index(day)
        wk_day, wk = s[idx - 5]  # same weekday last week (5 trading days earlier)
        rows.append({"name": n, "sub": t, "value": end / start - 1,
                     "ytd_wk": wk / start - 1, "week": end / wk - 1, "wk_day": wk_day})
    for i, r in enumerate(sorted(rows, key=lambda r: -r["ytd_wk"])):
        r["rank_wk"] = i + 1
    rows.sort(key=lambda r: -r["value"])
    for i, r in enumerate(rows):
        r["rank"], r["move"] = i + 1, r["rank_wk"] - (i + 1)
    leader = rows[0]
    mover = max(rows, key=lambda r: (abs(r["move"]), abs(r["week"])))
    for r in rows:
        r["hot"] = r is leader or (r is mover and mover["move"] != 0)
    if mover["move"]:
        n = abs(mover["move"])
        deck = (f"{mover['name']} {'rose' if mover['move'] > 0 else 'fell'} {n} "
                f"place{'s' if n > 1 else ''} this week after a {C.pct(mover['week'])} week.")
    else:
        deck = "No sector changed places this week."
    title = f"{leader['name']} leads {day.year}"
    p = new_post("Sector league", day, title, deck)
    path = out / f"league_{day}.png"
    C.league_table(p, rows, label(rows[0]["wk_day"]), path)
    cap = caption([
        f"The sector league table, week {day.isocalendar()[1]}. Ranked by price change since Jan 1.",
        "",
        *[f"{r['rank']}. {r['name']} {C.pct(r['value'])}" for r in rows[:3]],
        "...",
        f"{rows[-1]['rank']}. {rows[-1]['name']} {C.pct(rows[-1]['value'])}",
        "",
        deck,
    ])
    return [path], cap


# ------------------------------------------------------------------ scoreboard
def scoreboard(prices, day, out):
    items = []
    for name, ts in cfg.SCOREBOARD:
        per = 1000 / len(ts)
        value = sum(per * (1 + _ytd(prices, t, day)) for t in ts)
        note = ", ".join(t.replace(".TO", "") for t in ts)
        if any(t.endswith(".TO") for t in ts):
            note += " (in CAD)"
        items.append({"name": name, "note": note, "value": value})
    items.sort(key=lambda r: -r["value"])
    focus = cfg.SCOREBOARD_FOCUS or [items[0]["name"], items[-1]["name"]]
    a = next(i for i in items if i["name"] == focus[0])
    b = next(i for i in items if i["name"] == focus[1])
    title = f"{a['name']} beat {b['name']} by {C.money(abs(a['value'] - b['value']))}"
    deck = f"$1,000 put in on Jan 1. What it is worth on {label(day)}."
    p = new_post("The $1,000 scoreboard", day, title, deck)
    path = out / f"scoreboard_{day}.png"
    C.scoreboard(p, items, focus, label(dt.date(day.year - 1, 12, 31)), label(day), path)
    cap = caption([
        f"If you put $1,000 in each of these on Jan 1, {day.year}:",
        "",
        *[f"{r['name']}: {C.money(r['value'])}" for r in items],
        "",
        "Baskets split the $1,000 equally. Price change only, dividends not included.",
    ])
    return [path], cap


# ------------------------------------------------------------------------ cart
def cart(prices, day, out):
    rows = sorted(({"name": n, "sub": t, "value": _ytd(prices, t, day)}
                   for n, t in cfg.SHOPPING_CART), key=lambda r: -r["value"])
    best, worst = rows[0], rows[-1]
    avg = sum(r["value"] for r in rows) / len(rows)
    for r in rows:
        r["hot"] = r is best or r is worst
    rows.append({"name": "Your cart", "sub": f"ALL {len(rows)} BRANDS", "value": avg, "hot": True})
    title = f"{best['name']} leads the shopping cart in {day.year}"
    deck = (f"A cart of all {len(rows) - 1} brands is {C.pct(avg)} since Jan 1. "
            f"{worst['name']} is last.")
    p = new_post("Shopping cart index", day, title, deck)
    path = out / f"cart_{day}.png"
    C.shopping_cart(p, rows, path)
    cap = caption([
        "The shopping cart index: brands you buy from, and how their stocks did since Jan 1.",
        "",
        *[f"{r['name']}: {C.pct(r['value'])}" for r in rows[:-1]],
        "",
        f"The whole cart: {C.pct(avg)}",
    ])
    return [path], cap


# -------------------------------------------------------------------- distance
def distance(prices, day, out):
    rows = []
    for n, t in cfg.SECTORS:
        s = prices[t]
        close = close_on_or_before(s, day)[1]
        rows.append({"name": n, "sub": t, "value": min(0.0, close / high_52w(s) - 1)})
    rows.sort(key=lambda r: -r["value"])
    for r in rows:
        r["hot"] = r is rows[0] or r is rows[-1]
    near = sum(-r["value"] <= 0.03 for r in rows)
    if near == 0:
        title = "No sector is near its high"
    else:
        title = (f"1 of {len(rows)} sectors is near its high" if near == 1
                 else f"{near} of {len(rows)} sectors are near their high")
    far = rows[-1]
    deck = f"{far['name']} is {C.pct(far['value'])[1:]} below its 52-week high."
    p = new_post("Distance from the top", day, title, deck)
    path = out / f"distance_{day}.png"
    C.distance_from_top(p, rows, path)
    cap = caption([
        "How far is each sector below its highest close of the last 52 weeks?",
        "",
        *[f"{r['name']}: {'at its high' if r['value'] > -0.0005 else C.pct(r['value'])}" for r in rows],
    ])
    return [path], cap


# --------------------------------------------------------------------- squares
def squares(prices, day, out):
    s = [x for x in prices[cfg.MARKET[1]] if x[0] <= day]
    prev = year_start_close(s, day.year)
    months = OrderedDict()
    for d, c in s:
        if d.year != day.year:
            continue
        months.setdefault(d.month, []).append(c / prev - 1)
        prev = c
    rows, up, n, level = [], 0, 0, year_start_close(s, day.year)
    for m, rets in months.items():
        mret = 1.0
        for r in rets:
            mret *= 1 + r
        rows.append((calendar.month_abbr[m], rets, mret - 1))
        up += sum(r > 0 for r in rets)
        n += len(rets)
    ytd = s[-1][1] / level - 1
    title = f"The S&P 500 rose on {up} of {n} days in {day.year}"
    deck = (f"It is {C.pct(ytd)} since Jan 1. "
            + ("Down days are normal, even in a good year." if ytd >= 0
               else "Even a down year has many up days."))
    p = new_post("The year in squares", day, title, deck)
    path = out / f"squares_{day}.png"
    C.year_squares(p, rows, path)
    cap = caption([
        f"Every trading day of {day.year} so far, one square each.",
        "",
        f"Up days: {up}",
        f"Down days: {n - up}",
        f"S&P 500 since Jan 1: {C.pct(ytd)}",
    ])
    return [path], cap


BUILDERS = {"weather": weather, "league": league, "scoreboard": scoreboard,
            "cart": cart, "distance": distance, "squares": squares}


def build(job, prices, day, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    images, cap = BUILDERS[job](prices, day, out)
    return [_to_jpeg(p) for p in images], cap


def _to_jpeg(png):
    """Instagram's posting API officially accepts JPEG only. Keep the PNG out of the repo."""
    from PIL import Image
    jpg = png.with_suffix(".jpg")
    Image.open(png).convert("RGB").save(jpg, "JPEG", quality=93, optimize=True, subsampling=0)
    png.unlink()
    return jpg
