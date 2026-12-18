"""3D glass look. Same function names and inputs as charts.py, so posts.py can use either.

Each function writes a small description (spec) of the post. studio/render.mjs draws it
with three.js in headless Chrome and saves the PNG. Needs Node 20+ and `npm ci` in studio/.
"""
import json
import os
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from charts import mood_zone, money, pct

STUDIO = Path(__file__).with_name("studio")
SHORT = {"Factories and transport": "Industry", "Media and telecom": "Media",
         "Banks and finance": "Banks", "Power and water": "Utilities",
         "Shopping and cars": "Shopping", "Mining and materials": "Mining"}
ADVICE = "Not investment advice."
ENV = dict(os.environ)
if os.name == "nt":  # Windows Store Python cannot see the default folder in AppData
    ENV.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(Path.home() / ".sector-table-browsers"))


class RenderError(Exception):
    """The 3D picture could not be made. posts.build() then uses the flat glass look."""


class Post:
    def __init__(self, theme, brand, series, date, week, title, deck):
        self.series, self.date, self.title, self.deck = series, date, title, deck


def render(jobs):
    for exe in ("node",):
        try:
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / "jobs.json"
                f.write_text(json.dumps([{"spec": s, "out": str(Path(o).resolve())} for s, o in jobs]),
                             encoding="utf-8")
                r = subprocess.run([exe, str(STUDIO / "render.mjs"), str(f)], capture_output=True,
                                   text=True, encoding="utf-8", timeout=420, env=ENV)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise RenderError(str(e)) from None
        for line in r.stdout.splitlines():
            print("  3D " + line.encode("ascii", "ignore").decode(), flush=True)
        if r.returncode or not all(Path(o).exists() for _, o in jobs):
            why = " ".join((r.stderr or "no picture").split()).encode("ascii", "ignore").decode()
            raise RenderError(why[:300])
    for _, o in jobs:  # drawn at double size, saved at Instagram size: clean edges
        im = Image.open(o).convert("RGB")
        if im.width != 1080:
            im.resize((1080, 1350), Image.LANCZOS).save(o)


def _draw(p, path, kind, foot, hero=None, mood="up", **data):
    render([({"kind": kind, "title": p.title, "deck": p.deck, "date": p.date, "hero": hero,
              "mood": mood, "foot": foot, **data}, path)])


def _tone(v):
    return "up" if v >= 0 else "down"


def weather_map(p, rows, path):
    mkt, secs = rows[0], rows[1:]
    n_up, v = sum(r["value"] > 0 for r in secs), mkt["value"]
    best, worst = SHORT.get(secs[0]["name"], secs[0]["name"]), SHORT.get(secs[-1]["name"], secs[-1]["name"])
    n = len(secs)
    if n_up == n:
        p.title = f"Every sector rose. {best} led."
    elif n_up == 0:
        p.title = f"Every sector fell. {worst} fell most."
    elif n_up > n / 2:
        p.title = f"{best} led a mostly green day."
    else:
        p.title = f"{worst} led a red day." if n_up < n / 2 else f"{best} up, {worst} down."
    p.deck = (f"All {n} parts of the US stock market went {'up' if n_up else 'down'} today." if n_up in (0, n)
              else f"{n_up} of {n} parts of the US stock market went up today.")
    if n_up == 0:
        secs = secs[::-1]  # the biggest fall is the story, so it goes on top
    _draw(p, path, "rows", ["One-day change of each sector fund.", ADVICE],
          {"value": pct(v), "label": "S&P 500 today", "sign": v}, _tone(v),
          rows=[{"n": SHORT.get(r["name"], r["name"]), "v": r["value"], "t": pct(r["value"]),
                 "hot": i == 0} for i, r in enumerate(secs)])


def league_table(p, rows, week_label, path):
    _draw(p, path, "rows", [f"Change since Jan 1. ▲▼ places moved since {week_label}.", ADVICE],
          {"value": pct(rows[0]["value"]), "label": f"{SHORT.get(rows[0]['name'], rows[0]['name'])}, since Jan 1",
           "sign": rows[0]["value"]}, rank=True,
          rows=[{"n": SHORT.get(r["name"], r["name"]), "v": r["value"], "t": pct(r["value"]),
                 "move": r["move"], "hot": r["hot"]} for r in rows])


def _few(note):
    """'NVDA, MSFT, GOOGL, AVGO' -> 'NVDA, MSFT, GOOGL +1' """
    body, _, tail = note.partition(" (")
    parts = body.split(", ")
    return (", ".join(parts[:3]) + (f" +{len(parts) - 3}" if len(parts) > 3 else "")
            + (f" ({tail}" if tail else ""))


def scoreboard(p, items, focus, start, end, path):
    _draw(p, path, "rows", ["Price change only, no dividends. Baskets split the money equally.", ADVICE],
          level=True, max=max(i["value"] for i in items), vw=124, mark={"v": 1000, "t": "$1,000 at the start"},
          x0=372, rows=[{"n": i["name"], "note": _few(i["note"]), "v": i["value"], "t": money(i["value"]),
                 "hot": i["name"] in focus} for i in items])


def shopping_cart(p, rows, path):
    cart = rows[-1]
    _draw(p, path, "rows", ["Share price change since Jan 1.", ADVICE],
          {"value": pct(cart["value"]), "label": "the whole cart", "sign": cart["value"]}, _tone(cart["value"]),
          rows=[{"n": r["name"], "v": r["value"], "t": pct(r["value"]), "hot": r["hot"]} for r in rows[:-1]])


def distance_from_top(p, rows, path):
    scale = max(0.1, max(-r["value"] for r in rows) * 1.25)
    _draw(p, path, "rows", [f"A full tube = at the 52-week high. An empty tube = {scale * 100:.0f}% below it.", ADVICE],
          level=True, max=1, vw=124,
          rows=[{"n": SHORT.get(r["name"], r["name"]), "v": max(0.01, 1 + r["value"] / scale),
                 "t": "At high" if r["value"] > -0.0005 else pct(r["value"]), "hot": r["hot"]} for r in rows])


def top25(p, rows, path):
    _draw(p, path, "top", ["▲▼ places moved since the last trading day. NEW = joined the top 25.",
                           "Ranked by price change since Jan 1. " + ADVICE],
          rows=[{"rank": r["rank"], "move": r["move"], "n": r["name"], "v": r["ytd"], "t": pct(r["ytd"]),
                 "d": pct(r["day"]), "dv": r["day"], "hot": r.get("hot")} for r in rows])


def year_squares(p, rows, path):
    total = 1.0
    for _, _, m in rows:
        total *= 1 + m
    _draw(p, path, "squares", ["One cube = one trading day. Right: the month. S&P 500 (SPY fund).", ADVICE],
          {"value": pct(total - 1), "label": "S&P 500, since Jan 1", "sign": total - 1}, _tone(total - 1),
          months=[{"n": m, "r": r, "v": v, "t": pct(v)} for m, r, v in rows])


def podium(p, ups, downs, n_up, n, path):
    f = lambda q: [{"n": r["name"], "v": r["value"], "t": pct(r["value"])} for r in q]
    red = n_up * 2 < n  # on a red day the drops take the big tubes
    if red:
        p.title = f"{downs[0]['name']} fell {pct(downs[0]['value'])[1:]} today"
        p.deck = f"Only {n_up} of {n} large US companies rose."
        if ups[0]["value"] > 0:
            p.deck += f" {ups[0]['name']} rose the most."
    _draw(p, path, "podium", [f"One-day change. {n} large US companies.", ADVICE], mood="down" if red else "up",
          up=f(downs if red else ups), down=f(ups if red else downs), small="Biggest gains" if red else "Biggest drops")


def everything(p, tiles, path):
    _draw(p, path, "board", ["Change today. Lines: the last 22 trading days, each on its own scale.", ADVICE],
          mood=_tone(tiles[0]["change"]),
          tiles=[{"n": x["name"], "value": x["value_text"], "change": x["change_text"], "v": x["change"],
                  "spark": x["spark"], "hot": x.get("hot")} for x in tiles])


def mood(p, v, week, lo, hi, hist, path):
    zone = mood_zone(v)
    color = {"Calm": "#00e08a", "Normal": "#19b8ff", "Nervous": "#ff9a3c", "Scared": "#ff2d5f"}[zone]
    _draw(p, path, "gauge", ["The VIX shows how big the market expects S&P 500 swings to be.", ADVICE],
          mood="up" if zone in ("Calm", "Normal") else "down", v=v, zone=zone, color=color,
          facts=[{"n": "a week ago", "value": f"{week:.1f}"}, {"n": "1-year low", "value": f"{lo:.1f}"},
                 {"n": "1-year high", "value": f"{hi:.1f}"}])


def streak(p, n, up, last, best_up, best_dn, path):
    v = last[-1]
    bars = [{"v": x, "hot": i == len(last) - 1, "t": pct(x)} for i, x in enumerate(last)]
    bars[0]["l"], bars[-1]["l"] = "", "Today"
    _draw(p, path, "bars", ["S&P 500, the last 30 trading days. Bar height = size of the move.", ADVICE], mood=_tone(v),
          big={"value": n, "sign": 1 if up else -1, "a": f"{'up' if up else 'down'} day{'s' if n > 1 else ''}",
               "b": "in a row for the S&P 500" if n > 1 else "so far for the S&P 500"}, bars=bars,
          facts=[{"n": f"longest rise, {best_up['dates']}", "value": f"{best_up['n']} days", "sign": 1},
                 {"n": f"longest fall, {best_dn['dates']}", "value": f"{best_dn['n']} days", "sign": -1}])


def season(p, years, avg, n_up, so_far, name, path):
    bars = [{"v": r, "l": f"’{y % 100:02d}" if y % 5 == 0 and y < years[-1][0] - 2 else None} for y, r in years]
    bars[-1].update(hot=True, l="Now")
    _draw(p, path, "bars", [f"S&P 500 in {name}, {years[0][0]} to {years[-1][0]}. Past patterns do not predict the future.", ADVICE],
          mood=_tone(avg), bars=bars,
          facts=[{"n": f"average {name}", "value": pct(avg), "sign": avg}, {"n": "years it rose", "value": f"{n_up} of {len(years) - 1}"},
                 {"n": f"{name} so far", "value": pct(so_far), "sign": so_far}])
