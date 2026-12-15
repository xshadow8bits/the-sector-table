"""Yearly videos: the top 10 stocks of the year in one index, as an animated bar race.

One video per index (S&P 500, Nasdaq-100, Dow Jones, TSX 60). Ten bars race day by
day through the year (change since Jan 1), with the index itself as a grey reference
bar. Output: vertical MP4 (1080 x 1920) for Instagram Reels and Facebook, plus a
JPEG of the last frame.
"""
import calendar
import datetime as dt
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

import charts as C
import config as cfg
import glass as G
import market_data as md

W, H, M = 1080, 1920, 80
FPS = 30
SECONDS_PER_MONTH = 1.6   # one monthly step, eased in and out
SLOWDOWN = 1.8            # a month in which the leader changes plays slower
HOLD_START = 1.5     # seconds on the first frame
HOLD_END = 3.5       # seconds on the final ranking
TOP_N = 10
PALETTE = ["#F2C46D", "#7FE3B4", "#8FB8FF", "#FF9A94", "#C9A7FF",
           "#6FD3E8", "#F7A86B", "#B8E07A", "#E8A0D8", "#A0B4FF"]

INDEXES = Path(__file__).with_name("indexes.json")
# job name -> (index name in indexes.json, reference ticker, reference label)
JOBS = {
    "year_sp500": ("S&P 500", "^GSPC", "S&P 500 index"),
    "year_nasdaq": ("Nasdaq-100", "^NDX", "Nasdaq-100 index"),
    "year_dow": ("Dow Jones", "^DJI", "Dow Jones index"),
    "year_tsx": ("TSX 60", "^GSPTSE", "TSX index"),
}


def is_last_trading_day(day):
    """True on the last weekday of December that is not Christmas Day."""
    if day.month != 12 or day.weekday() > 4:
        return False
    for d in range(day.day + 1, 32):
        if dt.date(day.year, 12, d).weekday() < 5 and d != 25:
            return False
    return True


# ------------------------------------------------------------------------ data
def _ytd_base(s, year):
    try:
        start = md.close_on_or_before(s, dt.date(year - 1, 12, 31))
    except md.DataError:
        return None  # listed during the year: no full-year number
    return start[1] if start[0].year == year - 1 else None


def top_stocks(index, day):
    members = json.loads(INDEXES.read_text())[index]

    def get(m):
        try:
            return m, md.fetch_series(m[0], "2y", tries=2)
        except md.DataError:
            return m, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        got = [(m, s) for m, s in pool.map(get, members) if s]
    if len(got) < len(members) * 0.9:
        raise md.DataError(f"{index}: only {len(got)} of {len(members)} stocks have prices")
    scored = []
    for (tick, name), s in got:
        s = [x for x in s if x[0] <= day]
        base = _ytd_base(s, day.year)
        if base and (day - s[-1][0]).days <= 4:
            scored.append((s[-1][1] / base - 1, tick, name, s))
    scored.sort(key=lambda x: -x[0])
    return scored[:TOP_N]


def short_name(name):
    name = name.split(" Common Stock")[0]
    for cut in [" Corporation", " Corp.", " Corp", " Incorporated", ", Inc.", " Inc.", " Inc",
                " Limited", " Ltd.", " Ltd", " plc", " Company", " Co.", " Holdings",
                " Group", " (The)", " Class A", " Class B", " Class C"]:
        name = name.replace(cut, "")
    return name.strip(" ,&")


def paths(top, ref_series, ref_label, day):
    """Change since Jan 1 for every bar at monthly keyframes: Jan 1 (0%), then the last
    trading day of each month up to `day`. Monthly steps are calm; daily data flickers."""
    trading = [d for d, _ in ref_series if d.year == day.year and d <= day]
    month_ends = {}
    for d in trading:
        month_ends[d.month] = d  # the last trading day seen in each month
    days = [dt.date(day.year - 1, 12, 31)] + [month_ends[m] for m in sorted(month_ends)]

    def series_on(s):
        base = _ytd_base(s, day.year)
        return [0.0] + [md.close_on_or_before(s, d)[1] / base - 1 for d in days[1:]]

    bars = [{"label": short_name(n), "ticker": t.replace(".TO", ""),
             "color": PALETTE[i % len(PALETTE)], "vals": series_on(s)}
            for i, (_, t, n, s) in enumerate(top)]
    bars.append({"label": ref_label, "ticker": "", "ref": True, "color": "#C3C6DA",
                 "vals": series_on(ref_series)})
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
    return out or name[:limit]


def _canvas():
    fig = C.plt.figure(figsize=(W / 100, H / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    return fig, ax


def _static_layer(index, year, day):
    """Everything that does not move: background, title, footer."""
    fig, ax = _canvas()
    fig.patch.set_facecolor(BG)
    r = fig.canvas.get_renderer()
    import brand as B
    end = B.draw_wordmark(ax, M, 170, 48, ink=INK)  # the logo stamp
    ax.text(end + 22, 194, cfg.BRAND["handle"], fontsize=19, color=MUTED, family=BOLD,
            weight=700, va="center")
    a = ax.text(M, 300, "Top 10 stocks of", fontsize=58, color=INK, family=LIGHT,
                weight=300, va="baseline")
    ax.text(M, 375, "the ", fontsize=58, color=INK, family=LIGHT, weight=300, va="baseline")
    w_the = ax.texts[-1].get_window_extent(r).width
    ax.text(M + w_the, 375, f"{index}", fontsize=58, color=INK, family=HEAVY, weight=900,
            va="baseline")
    w_idx = ax.texts[-1].get_window_extent(r).width
    ax.text(M + w_the + w_idx, 375, f" in {year}", fontsize=58, color=INK, family=HEAVY,
            weight=900, va="baseline")
    ax.text(M, 428, "Change in share price since Jan 1, day by day", fontsize=24, color=MUTED,
            family=REG, va="baseline")
    ax.text(M, 1712, f"Top 10 {index} members (list of {day:%b} {day.day}, {year}) by price "
            "change. Dividends not included.", fontsize=15, color=MUTED, family=REG)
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


def _timeline(days, bars):
    """(segment index, eased progress) for every frame between monthly keyframes.
    A segment in which the leader changes plays slower, so the viewer sees the overtake."""
    stocks = range(len(bars) - 1)
    leader = [max(stocks, key=lambda b: bars[b]["vals"][k]) for k in range(len(days))]
    plan, notes = [], {}
    for s in range(len(days) - 1):
        change = s > 0 and leader[s + 1] != leader[s]
        secs = SECONDS_PER_MONTH * (SLOWDOWN if change else 1)
        if change:
            notes[s] = f"{calendar.month_name[days[s + 1].month]}: " \
                       f"{bars[leader[s + 1]]['label']} takes the lead"
        n = max(2, round(secs * FPS))
        plan += [(s, _ease(j / n)) for j in range(n)]
    plan.append((len(days) - 2, 1.0))
    return plan, notes


def render(days, bars, index, day, out):
    year = day.year
    static = _static_layer(index, year, day)
    n = len(bars)
    rows_top, row = 480, 86           # inside the Reels safe area
    bar_h = 54
    label_r = M + 245                 # names end here (right-aligned)
    badge_x = label_r + 14            # ticker badges start here (left-aligned column)
    bar_x0 = badge_x + 104 + 14       # widest badge (5 letters) + gap
    right = W - 140                   # the Reels buttons cover the right edge
    bar_max = right - 140
    labels = ["Jan 1"] + [calendar.month_name[d.month] for d in days[1:]]
    plan, notes = _timeline(days, bars)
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
        after = labels[s + 2] if s + 2 < len(labels) else str(year + 1)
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
    index, ref_ticker, ref_label = JOBS[job]
    top = top_stocks(index, day)
    ref = md.fetch_series(ref_ticker, "2y")
    days, bars = paths(top, ref, ref_label, day)
    out = Path(out_dir) / f"{job}_{day.year}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    render(days, bars, index, day, out)
    lines = [f"The top 10 stocks of {day.year} in the {index}, by price change since Jan 1:", ""]
    lines += [f"{i + 1}. {b['label']} ({b['ticker']}) {C.pct(b['vals'][-1])}"
              for i, b in enumerate(bars[:-1])]
    lines += ["", f"{ref_label}: {C.pct(bars[-1]['vals'][-1])}", "",
              f"Index members as of {day:%b} {day.day}, {day.year}. Price change only, "
              "dividends not included."]
    return [out], lines
