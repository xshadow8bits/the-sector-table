"""Period videos: the top 10 stocks of a month, quarter, half-year or year in one index,
as an animated bar race (one video per index: S&P 500, Nasdaq-100, Dow Jones, TSX 60).

Ten bars race through the period (change since the period started), with the index as a
grey reference bar. Steps: a month moves day by day, a quarter week by week, a half-year
every two weeks and a year month by month. Output: vertical MP4 (1080 x 1920) for
Instagram Reels and Facebook, plus a JPEG of the last frame.
"""
import calendar
import datetime as dt
import io
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

import charts as C
import config as cfg
import market_data as md

W, H, M = 1080, 1920, 80
FPS = 30
SLOWDOWN = 1.8            # a step in which the leader changes plays slower
HOLD_START = 1.5          # seconds on the first frame
HOLD_END = 3.5            # seconds on the final ranking
TOP_N = 10

INDEXES = Path(__file__).with_name("indexes.json")

# period -> how the bars step, seconds per step, words used in titles
PERIODS = {
    "month":   {"step": "day",   "secs": 0.9, "steps_text": "day by day"},
    "quarter": {"step": "week",  "secs": 1.3, "steps_text": "week by week"},
    "half":    {"step": "2week", "secs": 1.4, "steps_text": "every two weeks"},
    "year":    {"step": "month", "secs": 1.6, "steps_text": "month by month"},
}


def is_video_job(job):
    period, _, key = job.partition("_")
    return period in PERIODS and key in cfg.INDEXES


# ------------------------------------------------------------- market calendar
def _easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    return dt.date(y, month, (h + l - 7 * m + 114) % 31 + 1)


def _nth_weekday(y, m, weekday, n):
    d = dt.date(y, m, 1)
    d += dt.timedelta(days=(weekday - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def _last_weekday(y, m, weekday):
    d = dt.date(y, m, calendar.monthrange(y, m)[1])
    return d - dt.timedelta(days=(d.weekday() - weekday) % 7)


def _observed(d):
    return d - dt.timedelta(days=1) if d.weekday() == 5 else (
        d + dt.timedelta(days=1) if d.weekday() == 6 else d)


def nyse_holidays(y):
    days = {_nth_weekday(y, 1, 0, 3), _nth_weekday(y, 2, 0, 3),
            _easter(y) - dt.timedelta(days=2), _last_weekday(y, 5, 0),
            _nth_weekday(y, 9, 0, 1), _nth_weekday(y, 11, 3, 4)}
    for m, d in [(6, 19), (7, 4), (12, 25)]:
        days.add(_observed(dt.date(y, m, d)))
    if dt.date(y, 1, 1).weekday() != 5:  # Jan 1 on a Saturday is not moved to Dec 31
        days.add(_observed(dt.date(y, 1, 1)))
    return days


def last_trading_day_of_month(y, m):
    d = dt.date(y, m, calendar.monthrange(y, m)[1])
    hol = nyse_holidays(y)
    while d.weekday() > 4 or d in hol:
        d -= dt.timedelta(days=1)
    return d


def is_period_end(day, period):
    if day != last_trading_day_of_month(day.year, day.month):
        return False
    return {"month": True, "quarter": day.month % 3 == 0, "half": day.month % 6 == 0,
            "year": day.month == 12}[period]


def is_last_trading_day(day):
    return is_period_end(day, "year")


def period_start(day, period):
    m = {"month": day.month, "quarter": 3 * ((day.month - 1) // 3) + 1,
         "half": 1 if day.month <= 6 else 7, "year": 1}[period]
    return dt.date(day.year, m, 1)


def period_name(day, period, long=True):
    """'December 2026', 'Q4 2026', 'the second half of 2026', '2026'."""
    if period == "month":
        return f"{calendar.month_name[day.month]} {day.year}"
    if period == "quarter":
        return f"Q{(day.month - 1) // 3 + 1} {day.year}"
    if period == "half":
        return (f"the {'first' if day.month <= 6 else 'second'} half of {day.year}" if long
                else f"H{1 if day.month <= 6 else 2} {day.year}")
    return str(day.year)


def next_period_name(day, period):
    first_next = dt.date(day.year + (day.month == 12), day.month % 12 + 1, 1)
    return period_name(first_next, period, long=False) if period != "month" else \
        calendar.month_name[first_next.month]


# ------------------------------------------------------------------------ data
def _base(s, start):
    """The last close before the period started, or None if the stock listed later."""
    try:
        d, c = md.close_on_or_before(s, start - dt.timedelta(days=1))
    except md.DataError:
        return None
    return c if (start - d).days <= 7 else None


_PRICES = {}  # index name -> {ticker: series}; one fetch serves all 4 period videos


def top_stocks(index, day, start):
    members = json.loads(INDEXES.read_text())[index]
    if index not in _PRICES:
        _PRICES[index] = md.fetch_many([t for t, _ in members])
    got = [(m, _PRICES[index][m[0]]) for m in members if m[0] in _PRICES[index]]
    if len(got) < len(members) * 0.9:
        raise md.DataError(f"{index}: only {len(got)} of {len(members)} stocks have prices")
    scored = []
    for (tick, name), s in got:
        s = [x for x in s if x[0] <= day]
        base = _base(s, start)
        if base and (day - s[-1][0]).days <= 4:
            scored.append((s[-1][1] / base - 1, tick, name, s))
    scored.sort(key=lambda x: -x[0])
    return scored[:TOP_N]


# Full names (start of the official name) -> the name people know.
KNOWN_AS = {
    "Amazon.Com": "Amazon", "UNITEDHEALTH": "UnitedHealth", "VISA": "Visa",
    "International Business Machines": "IBM", "Hewlett Packard Enterprise": "HP Enterprise",
    "Intercontinental Exchange": "ICE", "Automatic Data Processing": "ADP",
    "International Flavors": "IFF", "Fidelity National Information": "FIS",
    "Packaging Corporation of America": "Packaging Corp",
    "Power Corporation of Canada": "Power Corp", "Lilly (Eli)": "Eli Lilly",
    "Canadian Imperial Bank": "CIBC", "Canadian National Railway": "CN Rail",
    "Canadian Pacific Kansas": "CPKC", "Public Service Enterprise": "PSEG",
    "Space Exploration Technologies": "SpaceX", "Seagate Technology": "Seagate",
    "Fox Corporation": "Fox", "News Corp": "News Corp",
    "Brookfield Infrastructure": "Brookfield Infra", "Brookfield Asset": "Brookfield Asset",
}
SHARE_WORDS = re.compile(r",? \(?(American Depositary|Ordinary Share|Common Share|Common Stock|"
                         r"Class [A-C]\b|N\.V\.|NV\b|PLC\b|plc\b|L\.P\.).*$")


def short_name(name):
    for start, known in KNOWN_AS.items():
        if name.lower().startswith(start.lower()):
            return known
    name = SHARE_WORDS.sub("", name)
    if name.startswith("The "):
        name = name[4:]
    name = name.split(" Common Stock")[0]
    for cut in [" Corporation", " Corp.", " Corp", " Incorporated", ", Inc.", " Inc.", " Inc",
                " Limited", " Ltd.", " Ltd", " plc", ", PBC", " Company", " Co.", " Holdings",
                " Group", " (The)", " Class A", " Class B", " Class C"]:
        name = name.replace(cut, "")
    return name.strip(" ,&")


def keyframes(ref_series, start, day, step):
    """The base day (last close before the period), then one trading day per step."""
    trading = [d for d, _ in ref_series if start <= d <= day]
    if step == "day":
        picked = trading
    else:
        groups = {}
        for d in trading:
            k = {"week": d.isocalendar()[:2], "2week": (d.isocalendar()[0], d.isocalendar()[1] // 2),
                 "month": (d.year, d.month)}[step]
            groups[k] = d  # the last trading day in each group
        picked = sorted(groups.values())
    if picked[-1] != day:
        picked.append(day)
    base_day = md.close_on_or_before(ref_series, start - dt.timedelta(days=1))[0]
    return [base_day] + picked


def paths(top, ref_series, ref_label, start, day, step):
    days = keyframes(ref_series, start, day, step)

    def series_on(s):
        base = _base(s, start)
        return [0.0] + [md.close_on_or_before(s, d)[1] / base - 1 for d in days[1:]]

    bars = [{"label": short_name(n), "ticker": t.replace(".TO", ""), "vals": series_on(s)}
            for _, t, n, s in top]
    bars.append({"label": ref_label, "ticker": "", "ref": True, "vals": series_on(ref_series)})
    return days, bars


# ---------------------------------------------------------------------- render
# Editorial style (after Statista charts): calm light background, a light-and-heavy
# title, one strong bar colour, round badges, bold values at the bar ends, and the
# current month large at the bottom right with the next month faded below it.
BG = "#EEF2F7"
INK = "#0E2240"
MUTED = "#5B6B82"
FAINT = "#C9D3E0"
BAR = "#E0301E"
BAR_REF = "#9AA8BA"
LIGHT = ["Source Sans Pro Light", "IBM Plex Sans", "DejaVu Sans"]
HEAVY = ["Source Sans Pro Black", "IBM Plex Sans", "DejaVu Sans"]
BOLD = ["Source Sans Pro", "IBM Plex Sans", "DejaVu Sans"]
REG = ["Source Sans Pro", "IBM Plex Sans", "DejaVu Sans"]


def _fit(name, limit=18):
    """Shorten long names at a whole word: 'Canadian Natural Resources' -> 'Canadian Natural'."""
    if len(name) <= limit:
        return name
    words, out = name.split(), ""
    for w in words:
        if len((out + " " + w).strip()) > limit:
            break
        out = (out + " " + w).strip()
    # do not end on a joining word: 'Royal Bank of' -> 'Royal Bank'
    while out.split() and out.split()[-1].lower() in {"of", "and", "&", "the", "de", "-"}:
        out = out.rsplit(" ", 1)[0] if " " in out else ""
    return out or name[:limit]


def _canvas():
    fig = C.plt.figure(figsize=(W / 100, H / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    return fig, ax


def _static_layer(index, day, period, start):
    """Everything that does not move: background, title, footer."""
    fig, ax = _canvas()
    fig.patch.set_facecolor(BG)
    r = fig.canvas.get_renderer()
    import brand as B
    end = B.draw_wordmark(ax, M, 170, 48, ink=INK)  # the logo stamp
    ax.text(end + 22, 194, cfg.BRAND["handle"], fontsize=19, color=MUTED, family=BOLD,
            weight=700, va="center")
    since = f"{start:%b} {start.day}"
    line2 = f"in {period_name(day, period)}"
    size = 58  # shrink the title until both lines fit the width
    while True:
        a = ax.text(M, 300, "Top 10 stocks of the ", fontsize=size, color=INK, family=LIGHT,
                    weight=300, va="baseline")
        w1 = a.get_window_extent(r).width
        b = ax.text(M + w1, 300, index, fontsize=size, color=INK, family=HEAVY, weight=900,
                    va="baseline")
        c = ax.text(M, 375, line2, fontsize=size, color=INK, family=HEAVY, weight=900,
                    va="baseline")
        widest = max(w1 + b.get_window_extent(r).width, c.get_window_extent(r).width)
        if widest <= W - 2 * M or size <= 36:
            break
        for t in (a, b, c):
            t.remove()
        size -= 2
    ax.text(M, 428, f"Change in share price since {since}, {PERIODS[period]['steps_text']}",
            fontsize=24, color=MUTED, family=REG, va="baseline")
    ax.text(M, 1712, f"Top 10 {index} members (list of {day:%b} {day.day}, {day.year}) by price "
            f"change since {since}. Dividends not included.", fontsize=15, color=MUTED,
            family=REG)
    ax.text(M, 1740, "Source: daily closing prices. Not investment advice.", fontsize=15,
            color=MUTED, family=REG)
    ax.add_patch(C.Circle((M + 14, 1878), 0, fc="none"))
    buf = io.BytesIO()
    fig.savefig(buf, dpi=100, facecolor=BG)
    C.plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGBA")


FADED = "#DCE3EC"


def _mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))


def _ease(t):
    """Ease in-out: each monthly move starts and stops gently."""
    return 2 * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 2 / 2


def _timeline(days, bars, labels, secs_per_step):
    """(segment index, eased progress) for every frame between monthly keyframes.
    A segment in which the leader changes plays slower, so the viewer sees the overtake."""
    stocks = range(len(bars) - 1)
    leader = [max(stocks, key=lambda b: bars[b]["vals"][k]) for k in range(len(days))]
    plan, notes = [], {}
    for s in range(len(days) - 1):
        change = s > 0 and leader[s + 1] != leader[s]
        secs = secs_per_step * (SLOWDOWN if change else 1)
        if change:
            notes[s] = f"{labels[s + 1]}: {bars[leader[s + 1]]['label']} takes the lead"
        n = max(2, round(secs * FPS))
        plan += [(s, _ease(j / n)) for j in range(n)]
    plan.append((len(days) - 2, 1.0))
    return plan, notes


def render(days, bars, index, day, period, start, out):
    year = day.year
    static = _static_layer(index, day, period, start)
    spec = PERIODS[period]
    n = len(bars)
    rows_top, row = 480, 86           # inside the Reels safe area
    bar_h = 54
    label_r = M + 245                 # names end here (right-aligned)
    badge_x = label_r + 14            # ticker badges start here (left-aligned column)
    bar_x0 = badge_x + 104 + 14       # widest badge (5 letters) + gap
    right = W - 140                   # the Reels buttons cover the right edge
    bar_max = right - 140
    if spec["step"] == "month":
        steps = [calendar.month_name[d.month] for d in days[1:]]
    else:
        steps = [f"{d:%b} {d.day}" for d in days[1:]]
    labels = [f"{start:%b} {start.day}"] + steps
    plan, notes = _timeline(days, bars, labels, spec["secs"])
    final_order = sorted(range(n - 1), key=lambda b: -bars[b]["vals"][-1])
    ranks = []
    for k in range(len(days)):
        order_k = final_order if k == 0 else sorted(range(n - 1), key=lambda b: -bars[b]["vals"][k])
        ranks.append({b: r for r, b in enumerate(order_k)} | {n - 1: n - 1})
    import imageio_ffmpeg
    writer = imageio_ffmpeg.write_frames(str(out), (W, H), fps=FPS, codec="libx264",
                                         pix_fmt_out="yuv420p", quality=8, macro_block_size=1,
                                         output_params=["-movflags", "+faststart"])
    writer.send(None)
    note_alpha = {"text": "", "a": 0.0}

    def frame(s, f):
        vals = [b["vals"][s] + (b["vals"][s + 1] - b["vals"][s]) * f for b in bars]
        hi = max(0.05, max(vals) * 1.02)  # leader-relative scale: the top bar fills the width
        # two phases per month: bars grow in place, then swap places quickly at the end,
        # so crossing bars overlap only for a moment
        g = _ease(min(1.0, max(0.0, (f - 0.6) / 0.4)))
        pos = {b: ranks[s][b] + (ranks[s + 1][b] - ranks[s][b]) * g for b in range(n)}
        scale = (bar_max - bar_x0) / hi

        fig, ax = _canvas()
        for b in range(n):
            bar = bars[b]
            ref = bar.get("ref")
            y = rows_top + (pos[b] + (0.3 if ref else 0)) * row
            cy = y + bar_h / 2
            v = vals[b]
            ax.text(label_r, cy, _fit(bar["label"]), fontsize=22, color=MUTED if ref else INK,
                    family=REG, ha="right", va="center")
            # ticker badge: the full ticker in a rounded pill (index row: "INDEX")
            tk = bar["ticker"] or "INDEX"
            bw = 30 + 14.5 * len(tk)
            ax.add_patch(C.FancyBboxPatch((badge_x, cy - 19), bw, 38,
                                          boxstyle="round,pad=0,rounding_size=19",
                                          fc=FAINT if ref else INK, ec="none"))
            ax.text(badge_x + bw / 2, cy + 1, tk, fontsize=15, color=INK if ref else "white",
                    family=HEAVY, weight=900, ha="center", va="center")
            L = max(v, 0) * scale
            ax.add_patch(C.FancyBboxPatch((bar_x0, y), max(L, 3), bar_h,
                                          boxstyle="square,pad=0", fc=BAR_REF if ref else BAR,
                                          ec="none"))
            ax.text(bar_x0 + max(L, 3) + 14, cy, C.pct(v), fontsize=25, color=INK,
                    family=HEAVY, weight=900, va="center")

        # rolling month label: the current month slides up and fades, the next one arrives
        mx, my, step = right, 1575, 84
        cur, nxt = labels[s], labels[s + 1]
        after = labels[s + 2] if s + 2 < len(labels) else next_period_name(day, period)
        e = _ease(min(1.0, max(0.0, (f - 0.35) / 0.3)))
        if e > 0:
            ax.text(mx, my - e * step, cur, fontsize=76, color=INK, family=HEAVY, weight=900,
                    ha="right", va="baseline", alpha=1 - e)
        ax.text(mx, my + step - e * step, nxt, fontsize=76, family=HEAVY, weight=900,
                ha="right", va="baseline", color=_mix(FADED, INK, e))
        ax.text(mx, my + 2 * step - e * step, after, fontsize=76, color=FADED,
                family=HEAVY, weight=900, ha="right", va="baseline", alpha=e)
        if e == 0:
            ax.text(mx, my, cur, fontsize=76, color=INK, family=HEAVY, weight=900,
                    ha="right", va="baseline")
        ax.text(mx, my - 92, str(year), fontsize=22, color=MUTED, family=BOLD, weight=700,
                ha="right", va="baseline")

        # one short note when the lead changes, then it fades
        if s in notes:
            note_alpha["text"], note_alpha["a"] = notes[s], min(1.0, note_alpha["a"] + 0.12)
        else:
            note_alpha["a"] = max(0.0, note_alpha["a"] - 0.04)
        if note_alpha["a"] > 0:
            ax.text(M, 1480, note_alpha["text"], fontsize=24, color=BAR, family=BOLD, weight=700,
                    va="baseline", alpha=note_alpha["a"])
        buf = io.BytesIO()
        fig.savefig(buf, dpi=100, transparent=True)
        C.plt.close(fig)
        buf.seek(0)
        img = Image.alpha_composite(static, Image.open(buf).convert("RGBA")).convert("RGB")
        return np.asarray(img)

    first = frame(0, 0.0)
    for _ in range(int(HOLD_START * FPS)):
        writer.send(first)
    for s, f in plan[:-1]:
        writer.send(frame(s, f))
    last = frame(len(days) - 2, 1.0)  # exact final ranking (positions come from keyframe ranks)
    for _ in range(int(HOLD_END * FPS)):
        writer.send(last)
    writer.close()
    Image.fromarray(last).save(Path(out).with_suffix(".jpg"), quality=92)  # cover / preview


def build(job, day, out_dir):
    """Returns ([mp4 path], caption lines)."""
    period, _, key = job.partition("_")
    spec = PERIODS[period]
    index, ref_ticker, ref_label = cfg.INDEXES[key]
    start = period_start(day, period)
    top = top_stocks(index, day, start)
    ref = md.fetch_series(ref_ticker, "2y")
    days, bars = paths(top, ref, ref_label, start, day, spec["step"])
    out = Path(out_dir) / f"{job}_{day}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    render(days, bars, index, day, period, start, out)
    since = f"{start:%b} {start.day}"
    lines = [f"The top 10 stocks of the {index} in {period_name(day, period)}, "
             f"by price change since {since}:", ""]
    lines += [f"{i + 1}. {b['label']} ({b['ticker']}) {C.pct(b['vals'][-1])}"
              for i, b in enumerate(sorted(bars[:-1], key=lambda b: -b["vals"][-1]))]
    lines += ["", f"{ref_label}: {C.pct(bars[-1]['vals'][-1])}", "",
              f"Index members as of {day:%b} {day.day}, {day.year}. Price change only, "
              "dividends not included."]
    return [out], lines
