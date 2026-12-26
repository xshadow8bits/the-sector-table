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
import glass3d
import yearly
from market_data import DataError, close_on_or_before, high_52w, year_start_close

T = G.THEME if cfg.BRAND["theme"].startswith("glass") else C.THEMES[cfg.BRAND["theme"]]
# The module that draws the pictures: glass3d (3D glass) or charts (flat, also the fallback).
V = glass3d if cfg.BRAND["theme"] == "glass3d" else C


def label(day):
    return f"{day:%b} {day.day}, {day.year}"


def tickers_for(job):
    if yearly.is_video_job(job):
        return []  # the period videos fetch their own prices
    if job.startswith("top25_"):
        key = job[len("top25_"):]
        return [t for t, _ in index_members(key)[1]] + [cfg.INDEXES[key][1]]
    if job == "list":
        return [t for k in cfg.INDEXES for t in tickers_for(f"top25_{k}")]
    if job in cfg.SLOTS:  # every chart that can end up in this slot
        return [t for pair in cfg.WEEKDAY_CHARTS for j in pair for t in tickers_for(j)]
    sectors = [t for _, t in cfg.SECTORS]
    return {
        "weather": sectors + [cfg.MARKET[1]],
        "league": sectors,
        "distance": sectors,
        "scoreboard": [t for _, ts in cfg.SCOREBOARD for t in ts],
        "cart": [t for _, t in cfg.SHOPPING_CART],
        "squares": [cfg.MARKET[1]],
        "podium": [t for _, t in cfg.BIG_COMPANIES],
        "everything": [t for _, t, _ in cfg.EVERYTHING],
        "mood": [cfg.VIX],
        "streak": [cfg.INDEX],
        "season": [cfg.INDEX],
    }[job]


def caption(lines):
    body = "\n".join(lines).replace("−", "-")  # plain minus is easier to read in captions
    return (f"{body}\n\nFollow {cfg.BRAND['handle']} for the stock market in plain English, every market day."
            f"\n\n{cfg.DISCLAIMER}\n.\n{cfg.HASHTAGS}")


def new_post(series_name, day, title, deck):
    return V.Post(T, cfg.BRAND, series_name, label(day), day.isocalendar()[1], title, deck)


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
    if V is glass3d:
        p = new_post("Market weather", day, title, deck)
        V.weather_map(p, [mkt] + secs, path)
    elif cfg.WEATHER_STYLE == "glass":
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
    V.league_table(p, rows, label(rows[0]["wk_day"]), path)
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
    V.scoreboard(p, items, focus, label(dt.date(day.year - 1, 12, 31)), label(day), path)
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
    V.shopping_cart(p, rows, path)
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
    V.distance_from_top(p, rows, path)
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
    V.year_squares(p, rows, path)
    cap = caption([
        f"Every trading day of {day.year} so far, one square each.",
        "",
        f"Up days: {up}",
        f"Down days: {n - up}",
        f"S&P 500 since Jan 1: {C.pct(ytd)}",
    ])
    return [path], cap


# ---------------------------------------------------------------------- podium
def podium(prices, day, out):
    rows = []
    for name, t in cfg.BIG_COMPANIES:
        s = prices.get(t)
        if not s or s[-1][0] != day:
            continue  # skipped: renamed ticker or no price today
        rows.append({"name": name, "sub": t, "value": s[-1][1] / s[-2][1] - 1})
    if len(rows) < 30:
        raise DataError(f"podium: only {len(rows)} companies have a price for {day}")
    rows.sort(key=lambda r: -r["value"])
    ups, downs = rows[:3], rows[::-1][:3]
    n_up = sum(r["value"] > 0 for r in rows)
    b = ups[0]
    title = (f"{b['name']} jumped {C.pct(b['value'])[1:]} today" if b["value"] > 0
             else "No big name rose today")
    deck = f"{n_up} of {len(rows)} large US companies rose. {downs[0]['name']} fell the most."
    p = new_post("Podium of the day", day, title, deck)
    path = out / f"podium_{day}.png"
    V.podium(p, ups, downs, n_up, len(rows), path)
    cap = caption([
        f"Podium of the day, {label(day)}. 50 large US companies.",
        "",
        "Biggest gains:",
        *[f"{i + 1}. {r['name']} {C.pct(r['value'])}" for i, r in enumerate(ups)],
        "",
        "Biggest drops:",
        *[f"{i + 1}. {r['name']} {C.pct(r['value'])}" for i, r in enumerate(downs)],
        "",
        f"{n_up} of {len(rows)} rose today.",
    ])
    return [path], cap


# ------------------------------------------------------------------ everything
def _fmt(v, unit):
    return {"index": f"{v:,.2f}" if v < 1000 else f"{v:,.0f}", "yield": f"{v:.2f}%",
            "usd_oz": f"${v:,.0f}", "usd_bbl": f"${v:,.2f}", "usd": f"${v:,.0f}"}[unit]


def everything(prices, day, out):
    tiles = []
    for name, t, unit in cfg.EVERYTHING:
        s = [x for x in prices[t] if x[0] <= day]
        if (day - s[-1][0]).days > 4:
            raise DataError(f"{t}: last price is from {s[-1][0]}")
        v, prev = s[-1][1], s[-2][1]
        if unit == "yield":
            ch = v - prev
            ch_text = f"{ch:+.2f} pts".replace("-", "−")
            rel = ch / 10  # 0.1 point in the yield counts like a 1% move
        else:
            ch = v / prev - 1
            ch_text = C.pct(ch)
            rel = ch
        tiles.append({"name": name, "value_text": _fmt(v, unit), "change_text": ch_text,
                      "change": ch, "rel": rel, "spark": [c for _, c in s[-22:]]})
    big = max(tiles, key=lambda x: abs(x["rel"]))
    big["hot"] = True
    if abs(big["rel"]) < 0.005:
        title = "A quiet day for everything"
    else:
        verb = "rose" if big["change"] > 0 else "fell"
        if big["name"].startswith("10-year"):
            title = f"The 10-year yield {verb} to {big['value_text']}"
        else:
            title = f"{big['name']} {verb} {big['change_text'].lstrip('+−')} today"
    deck = "Stocks, bonds, gold, oil, Bitcoin and the dollar in one look."
    p = new_post("The everything board", day, title, deck)
    path = out / f"everything_{day}.png"
    V.everything(p, tiles, path)
    cap = caption([f"The everything board, {label(day)}.", "",
                   *[f"{x['name']}: {x['value_text']} ({x['change_text']})" for x in tiles]])
    return [path], cap


# ------------------------------------------------------------------------ mood
def mood(prices, day, out):
    s = [x for x in prices[cfg.VIX] if x[0] <= day]
    if s[-1][0] != day:
        raise DataError(f"{cfg.VIX}: no close for {day}")
    v = s[-1][1]
    week = s[-6][1]
    year = [c for _, c in s[-252:]]
    zone = C.mood_zone(v)
    word = {"Calm": "calm", "Normal": "relaxed", "Nervous": "nervous", "Scared": "scared"}[zone]
    title = f"Wall Street is {word} today"
    direction = "up from" if v > week else "down from" if v < week else "the same as"
    deck = f"The fear index is at {v:.1f}, {direction} {week:.1f} a week ago."
    p = new_post("Mood meter", day, title, deck)
    path = out / f"mood_{day}.png"
    V.mood(p, v, week, min(year), max(year), [c for _, c in s[-63:]], path)
    cap = caption([
        f"Mood meter, {label(day)}: {zone}.",
        "",
        f"The fear index (VIX) closed at {v:.1f}. A week ago it was {week:.1f}.",
        f"1-year range: {min(year):.1f} to {max(year):.1f}.",
        "",
        "The VIX shows how big the market expects S&P 500 swings to be over the next 30 days.",
        "Calm below 15. Scared above 30.",
    ])
    return [path], cap


# ---------------------------------------------------------------------- streak
def _runs(series):
    """[(start_date, end_date, length, up)] for runs of same-direction daily moves."""
    out = []
    for (d0, c0), (d1, c1) in zip(series, series[1:]):
        up = c1 >= c0
        if out and out[-1][3] == up:
            out[-1] = (out[-1][0], d1, out[-1][2] + 1, up)
        else:
            out.append((d1, d1, 1, up))
    return out


def _span(r):
    a, b = r[0], r[1]
    return f"{a:%b} {a.day} to {b:%b} {b.day}" if a != b else f"{a:%b} {a.day}"


def streak(prices, day, out):
    s = [x for x in prices[cfg.INDEX] if x[0] <= day]
    if s[-1][0] != day:
        raise DataError(f"{cfg.INDEX}: no close for {day}")
    runs = _runs(s[-400:])
    now = runs[-1]
    n, up = now[2], now[3]
    this_year = [r for r in runs if r[1].year == day.year]
    best_up = max((r for r in this_year if r[3]), key=lambda r: r[2])
    best_dn = max((r for r in this_year if not r[3]), key=lambda r: r[2])
    last = [b / a - 1 for (_, a), (_, b) in zip(s[-31:], s[-30:])]
    move = "rose" if up else "fell"
    if n == 1:
        prev = runs[-2]
        title = f"The S&P 500 {move} today after {prev[2]} {'up' if prev[3] else 'down'} day{'s' if prev[2] > 1 else ''}"
    else:
        title = f"The S&P 500 {move} {n} days in a row"
    deck = (f"Longest streaks in {day.year}: {best_up[2]} days up, {best_dn[2]} days down.")
    p = new_post("Streak counter", day, title, deck)
    path = out / f"streak_{day}.png"
    V.streak(p, n, up, last, {"n": best_up[2], "dates": _span(best_up)},
             {"n": best_dn[2], "dates": _span(best_dn)}, path)
    cap = caption([
        f"Streak counter, {label(day)}.",
        "",
        f"{title}.",
        f"Longest up streak in {day.year}: {best_up[2]} days ({_span(best_up)}).",
        f"Longest down streak in {day.year}: {best_dn[2]} days ({_span(best_dn)}).",
    ])
    return [path], cap


# ---------------------------------------------------------------------- season
def season(prices, day, out, n_years=30):
    s = [x for x in prices[cfg.INDEX] if x[0] <= day]
    if s[-1][0] != day:
        raise DataError(f"{cfg.INDEX}: no close for {day}")
    m = day.month

    def month_ret(year):
        start = close_on_or_before(s, dt.date(year, m, 1) - dt.timedelta(days=1))[1]
        end_day = dt.date(year + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
        return close_on_or_before(s, min(end_day, day))[1] / start - 1

    years = [(y, month_ret(y)) for y in range(day.year - n_years, day.year + 1)]
    past = [r for _, r in years[:-1]]
    avg = sum(past) / len(past)
    n_up = sum(r > 0 for r in past)
    so_far = years[-1][1]
    name = calendar.month_name[m]
    quality = "good" if avg > 0.005 and n_up > len(past) * 0.6 else (
        "weak" if avg < 0 else "mixed")
    title = f"{name} is usually {quality}: up in {n_up} of {len(past)} years"
    deck = f"Average {name} since {years[0][0]}: {C.pct(avg)}. This {name} so far: {C.pct(so_far)}."
    p = new_post("Is this month usually good?", day, title, deck)
    path = out / f"season_{day}.png"
    V.season(p, years, avg, n_up, so_far, name, path)
    cap = caption([
        f"Is {name} usually good for stocks?",
        "",
        f"S&P 500 in {name}, {years[0][0]} to {years[-2][0]}:",
        f"Average: {C.pct(avg)}",
        f"Up in {n_up} of {len(past)} years",
        f"Best: {max(past) * 100:+.1f}%  Worst: {min(past) * 100:+.1f}%",
        "",
        f"{name} {day.year} so far: {C.pct(so_far)}",
        "",
        "Past patterns do not predict the future.",
    ])
    return [path], cap


# ----------------------------------------------------------------- daily top 25
def index_members(key):
    import json
    name = cfg.INDEXES[key][0]
    return name, json.loads(yearly.INDEXES.read_text())[name]


def top25(prices, day, out, key):
    name, members = index_members(key)
    # Trading days come from the market fund (SPY): the feed sometimes adds an index's
    # close hours later than the fund's (Dec 16, 2026: ^GSPC had no close at 7:21 PM ET).
    ref = prices[cfg.MARKET[1]]
    if ref[-1][0] != day:
        raise DataError(f"{name}: no market close for {day}")
    prev = ref[-2][0]  # the previous trading day

    def score(on):
        rows = {}
        for tick, comp in members:
            s = prices.get(tick)
            if not s:
                continue
            try:
                base_day, base = close_on_or_before(s, dt.date(day.year - 1, 12, 31))
                d, c = close_on_or_before(s, on)
            except DataError:
                continue
            if base_day.year == day.year - 1 and (on - d).days <= 4:
                rows[tick] = (c / base - 1, comp)
        order = sorted(rows, key=lambda t: -rows[t][0])
        return rows, {t: i + 1 for i, t in enumerate(order)}

    now, rank_now = score(day)
    if len(now) < len(members) * 0.9:
        raise DataError(f"{name}: only {len(now)} of {len(members)} stocks have prices")
    first_day = prev.year != day.year  # first trading day of the year: no movement yet
    _, rank_prev = score(prev)
    top = sorted(now, key=lambda t: rank_now[t])[:25]
    rows = []
    for t in top:
        before = rank_prev.get(t)
        move = 0 if first_day else (None if not before or before > 25 else before - rank_now[t])
        today = prices[t][-1][1] / close_on_or_before(prices[t], prev)[1] - 1
        today = 0.0 if abs(today) < 0.0005 else today  # no "-0.0%"
        rows.append({"rank": rank_now[t], "move": move, "name": yearly._fit(
            yearly.short_name(now[t][1]), 24), "ticker": t.replace(".TO", ""),
            "ytd": now[t][0], "day": today})
    climbers = [r for r in rows if r["move"]]
    best = max(climbers, key=lambda r: r["move"], default=None)
    rows[0]["hot"] = True
    if best and best["move"] > 0:
        best["hot"] = True
    new = [r for r in rows if r["move"] is None]
    dropped = [t for t, r in rank_prev.items() if r <= 25 and rank_now.get(t, 99) > 25]
    lead = rows[0]
    title = f"The {'Dow' if key == 'dow' else name}'s top 25 of {day.year}"
    deck = f"{lead['name']} leads at {C.pct(lead['ytd'])}."
    if best and best["move"] > 0:
        deck += f" {best['name']} climbed {best['move']} place{'s' if best['move'] > 1 else ''}."
    p = new_post(f"{name} top 25", day, title, deck)
    path = out / f"top25_{key}_{day}.png"
    V.top25(p, rows, path)
    lines = [f"The top 25 stocks of the {name} so far in {day.year}, at the close on "
             f"{day:%b} {day.day}. Ranked by price change since Jan 1.", ""]
    lines += [f"{r['rank']}. {r['name']} {C.pct(r['ytd'])}" for r in rows[:10]]
    lines.append("...")
    ups = sorted([r for r in rows if r["move"] and r["move"] > 0], key=lambda r: -r["move"])[:3]
    if ups:
        lines += ["", "Biggest climbs today:"]
        lines += [f"{r['name']}: up {r['move']} to #{r['rank']}" for r in ups]
    if new:
        lines += ["", "New in the top 25: " + ", ".join(r["name"] for r in new)]
    if dropped:
        lines.append("Dropped out: " + ", ".join(
            yearly.short_name(dict(members).get(t, t)) for t in dropped))
    return [path], caption(lines)


BUILDERS = {"weather": weather, "league": league, "scoreboard": scoreboard,
            "cart": cart, "distance": distance, "squares": squares,
            "podium": podium, "everything": everything, "mood": mood,
            "streak": streak, "season": season}
for _key in cfg.INDEXES:
    BUILDERS[f"top25_{_key}"] = (lambda k: lambda pr, d, o: top25(pr, d, o, k))(_key)


def build(job, prices, day, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if yearly.is_video_job(job):  # period video: gets its own prices for every index member
        files, lines = yearly.build(job, day, out)
        return files, caption(lines)
    global V
    try:
        images, cap = BUILDERS[job](prices, day, out)
    except glass3d.RenderError as e:  # never lose a post: draw it with the flat glass look
        print(f"::warning::{job}: 3D picture failed, flat glass used. {e}", flush=True)
        V, keep = C, V
        try:
            images, cap = BUILDERS[job](prices, day, out)
        finally:
            V = keep
    return [_to_jpeg(p) if p.suffix == ".png" else p for p in images], cap


def _to_jpeg(png):
    """Instagram's posting API officially accepts JPEG only. Keep the PNG out of the repo."""
    from PIL import Image
    jpg = png.with_suffix(".jpg")
    Image.open(png).convert("RGB").save(jpg, "JPEG", quality=93, optimize=True, subsampling=0)
    png.unlink()
    return jpg


def story_image(jpg):
    """The feed picture (4:5) as a full story screen (1080 x 1920). The chart keeps its size in the
    middle; its own background goes on above and below and gets darker toward the edges."""
    import numpy as np
    from PIL import Image
    im = np.asarray(Image.open(jpg).convert("RGB")).astype(float)
    h, w, _ = im.shape
    pad = (round(w * 16 / 9) - h) // 2
    dark = np.array([6, 8, 14.0])

    def strip(rows):
        row = rows.mean(axis=0)
        wide = np.pad(row, ((60, 60), (0, 0)), mode="edge")
        soft = np.stack([np.convolve(wide[:, c], np.ones(121) / 121, "valid") for c in range(3)], 1)
        k = np.linspace(0, 1, pad)[:, None, None]  # 0 = next to the chart
        near = np.clip(k / .25, 0, 1)
        band = row * (1 - near) + soft * near
        ease = (k * k * (3 - 2 * k)) * .85
        return band * (1 - ease) + dark * ease + np.random.default_rng(1).normal(0, .7, (pad, w, 1))

    full = np.concatenate([strip(im[:3])[::-1], im, strip(im[-3:])])
    out = jpg.with_name(jpg.name.replace("_2", "_story_2", 1))
    Image.fromarray(np.clip(full + .5, 0, 255).astype("uint8")).save(out, "JPEG", quality=93, subsampling=0)
    return out
