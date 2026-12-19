"""Picks the charts of the day from the day's own numbers.

Three slots in config.SCHEDULE are filled here, at build time:
    pick    the most unusual chart of the day
    daily   the weekday's chart; two charts take turns, week by week
    list    one top-25 list; on Friday the index whose ranking moved the most

"Unusual" means: how many of the last 120 trading days were quieter for this chart.
0.95 = only 5% of those days had a bigger move. This makes a stock jump, a streak and
a swing in the fear index comparable. Rare events (a new leader, the S&P 500 crossing
zero for the year, a new month) get a fixed high score.
"""
import datetime as dt
from bisect import bisect_right

import charts as C
import config as cfg
import posts

LOOKBACK = 120
REST_DAYS = 3  # a chart that was used rests for this many trading days...
RARE = 0.97    # ...unless its move is this rare (then only the day before counts)


class Board:
    """Closing prices lined up on the trading days of the market fund."""

    def __init__(self, prices, day):
        self.days = [d for d, _ in prices[cfg.MARKET[1]] if d <= day]
        self.raw, self.rows = prices, {}

    def row(self, t):
        if t not in self.rows:
            s = self.raw.get(t) or []
            ds = [d for d, _ in s]
            self.rows[t] = [s[j - 1][1] if (j := bisect_right(ds, d)) else None for d in self.days]
        return self.rows[t]

    def move(self, t, i, n=1):
        r = self.row(t)
        return r[i] / r[i - n] - 1 if i >= n and r[i] and r[i - n] else None

    def ytd(self, t, i):
        j = bisect_right(self.days, dt.date(self.days[i].year - 1, 12, 31)) - 1
        r = self.row(t)
        return r[i] / r[j] - 1 if j >= 0 and r[i] and r[j] else None


def _biggest(b, pairs, i, n=1):
    moves = [(abs(m), name, m) for name, t in pairs if (m := b.move(t, i, n)) is not None]
    return max(moves, default=(0, "", 0))


def _pct(x):
    return C.pct(x)


def _podium(b, i):
    size, name, m = _biggest(b, cfg.BIG_COMPANIES, i)
    return size, f"{name} moved {_pct(m)} today."


def _cart(b, i):
    size, name, m = _biggest(b, cfg.SHOPPING_CART, i, 5)
    return size, f"{name} moved {_pct(m)} in a week."


def _everything(b, i):
    out = []
    for name, t, unit in cfg.EVERYTHING:
        r = b.row(t)
        if not r[i] or not r[i - 1]:
            continue
        ch = r[i] - r[i - 1] if unit == "yield" else r[i] / r[i - 1] - 1
        text = f"{ch:+.2f} points".replace("-", "−") if unit == "yield" else _pct(ch)
        out.append((abs(ch / 10 if unit == "yield" else ch), f"{name} moved {text} today."))
    return max(out, default=(0, ""))


def _mood(b, i):
    r = b.row(cfg.VIX)
    return abs(r[i] / r[i - 5] - 1), f"The fear index went from {r[i - 5]:.1f} to {r[i]:.1f} in a week."


def _streak(b, i):
    r, n = b.row(cfg.INDEX), 1
    up = r[i] >= r[i - 1]
    while i - n > 0 and (r[i - n] >= r[i - n - 1]) == up:
        n += 1
    return (n if n >= 4 else 0), f"The S&P 500 went {'up' if up else 'down'} {n} days in a row."


def _ranks(b, pairs, i):
    y = {name: b.ytd(t, i) for name, t in pairs}
    order = sorted((n for n in y if y[n] is not None), key=lambda n: -y[n])
    return {n: k for k, n in enumerate(order)}


def _league(b, i):
    now, old = _ranks(b, cfg.SECTORS, i), _ranks(b, cfg.SECTORS, i - 5)
    size, name = max(((old[n] - now[n], n) for n in now if n in old), default=(0, ""))
    return (size if size >= 3 else 0), f"{name} climbed {size} places in a week."


def _distance(b, i):
    n = 0
    for _, t in cfg.SECTORS:
        r = [x for x in b.row(t)[max(0, i - 251):i + 1] if x]
        n += r[-1] >= max(r) * 0.995
    return (n if n >= 3 else 0), f"{n} of {len(cfg.SECTORS)} sectors are at or near a 1-year high."


def _event_scoreboard(b, i):
    def lead(k):
        v = {}
        for name, ts in cfg.SCOREBOARD:
            y = [b.ytd(t, k) for t in ts]
            if None not in y:
                v[name] = sum(y) / len(y)
        return max(v, key=v.get)
    if b.days[i].year != b.days[i - 1].year:
        return None
    now, old = lead(i), lead(i - 1)
    return f"{now} passed {old} and leads the year." if now != old else None


def _event_squares(b, i):
    now, old = b.ytd(cfg.MARKET[1], i), b.ytd(cfg.MARKET[1], i - 1)
    if b.days[i].year != b.days[i - 1].year or (now >= 0) == (old >= 0):
        return None
    return f"The S&P 500 is now {'up' if now >= 0 else 'down'} for the year."


def _event_season(b, i):
    d = b.days[i]
    return f"{d:%B} starts today." if d.month != b.days[i - 1].month else None


MEASURES = {"podium": _podium, "everything": _everything, "mood": _mood, "streak": _streak,
            "league": _league, "distance": _distance, "cart": _cart}
EVENTS = {"squares": (0.985, _event_squares), "season": (0.97, _event_season),
          "scoreboard": (0.96, _event_scoreboard)}


def rank_charts(prices, day):
    """[(score, job, reason)], the most unusual chart first. A chart without data is left out."""
    b, out = Board(prices, day), []
    i = len(b.days) - 1
    for job, f in MEASURES.items():
        try:
            size, why = f(b, i)
            past = [f(b, i - k)[0] for k in range(1, LOOKBACK + 1)]
            if size:  # 0 = nothing to say today
                out.append((sum(p < size for p in past) / len(past), job, why))
        except (TypeError, IndexError, ValueError, KeyError, ZeroDivisionError) as e:
            print(f"pick: {job} left out ({type(e).__name__})", flush=True)
    for job, (score, f) in EVENTS.items():
        try:
            if why := f(b, i):
                out.append((score, job, why))
        except (TypeError, IndexError, ValueError, KeyError, ZeroDivisionError) as e:
            print(f"pick: {job} left out ({type(e).__name__})", flush=True)
    return sorted(out, key=lambda x: -x[0])


def list_change(prices, day, key):
    """How much the top 25 of one index moved in a week: places moved, 5 for each new name."""
    b = Board(prices, day)
    i = len(b.days) - 1
    pairs = [(t, t) for t, _ in posts.index_members(key)[1]]
    now, old = _ranks(b, pairs, i), _ranks(b, pairs, max(i - 5, 0))
    top = [t for t, r in now.items() if r < 25]
    return sum(5 if old.get(t, 99) >= 25 else min(abs(old[t] - now[t]), 5) for t in top)


def weekday_pair(day):
    """The two charts of this weekday, the one whose turn it is first."""
    a, b = cfg.WEEKDAY_CHARTS[day.weekday()]
    return [a, b] if day.isocalendar()[1] % 2 else [b, a]


def planned(slot, day):
    """(name, description) for a day that is not built yet."""
    if slot == "daily":
        return cfg.POST_NAMES[weekday_pair(day)[0]]
    if slot == "list" and cfg.WEEKDAY_LISTS[day.weekday()]:
        return cfg.POST_NAMES[f"top25_{cfg.WEEKDAY_LISTS[day.weekday()]}"]
    return cfg.POST_NAMES[slot]


def options(slot, prices, day, choices):
    """[(job, reason)] to try in order for one slot. choices: {"2026-12-21:pick": {"job": …}}."""
    if slot == "list":
        fixed = cfg.WEEKDAY_LISTS[day.weekday()]
        if fixed:
            keys = [fixed] + [k for k in cfg.INDEXES if k != fixed]
            return [(f"top25_{k}", "") for k in keys]
        size = {k: list_change(prices, day, k) for k in cfg.INDEXES}
        return [(f"top25_{k}", "This ranking moved the most this week.") for k in sorted(size, key=lambda k: -size[k])]
    today = {c["job"] for k, c in choices.items() if k.startswith(str(day))}
    recent_days = [str(d) for d, _ in prices[cfg.MARKET[1]] if d < day][-REST_DAYS:]
    recent = {c["job"] for k, c in choices.items() if k[:10] in recent_days}
    last = {c["job"] for k, c in choices.items() if recent_days and k[:10] == recent_days[-1]}
    pair = weekday_pair(day)
    if slot == "daily":
        found = [(j, "", j in recent, j in last) for j in pair]
        found += [(j, "", j in recent, True) for two in cfg.WEEKDAY_CHARTS for j in two if j not in pair]
    else:
        found = [(job, why, job in recent and (score < RARE or job in last), job in last)
                 for score, job, why in rank_charts(prices, day)]
        known = {x[0] for x in found}
        found += [(j, "", True, True) for two in cfg.WEEKDAY_CHARTS for j in two if j not in known]
    # First the rested charts, then those not used the day before, then the others.
    if slot == "daily":
        order = lambda x: 0 if x[0] in pair and not x[2] else 1 if x[0] in pair and not x[3] else 2 if not x[2] else 3
    else:
        order = lambda x: 0 if not x[2] else 1 if not x[3] else 2
    return [(x[0], x[1]) for x in sorted(found, key=order) if x[0] not in today]
