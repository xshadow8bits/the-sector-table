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
FPS = 24
SUB = 2              # frames per trading day (smooth movement)
HOLD_START = 1.5     # seconds on the first frame
HOLD_END = 4.0       # seconds on the final ranking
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
    """Daily change since Jan 1 for every bar, on the reference index's trading days."""
    days = [d for d, _ in ref_series if d.year == day.year and d <= day]

    def series_on(s):
        base = _ytd_base(s, day.year)
        return [md.close_on_or_before(s, d)[1] / base - 1 for d in days]

    bars = [{"label": short_name(n), "ticker": t.replace(".TO", ""),
             "color": PALETTE[i % len(PALETTE)], "vals": series_on(s)}
            for i, (_, t, n, s) in enumerate(top)]
    bars.append({"label": ref_label, "ticker": "", "ref": True, "color": "#C3C6DA",
                 "vals": series_on(ref_series)})
    return days, bars


# ---------------------------------------------------------------------- render
def render(days, bars, index, day, out):
    t = G.THEME
    year = day.year
    top, bottom = 430, 1680
    bg = G._frost(G._backdrop_size(W, H), (M - 30, top, W - M + 30, bottom), "plate")

    n = len(bars)
    rows_top, rows_bottom = top + 30, bottom - 190
    row = (rows_bottom - rows_top) / n
    bar_x0, bar_w = M + 10, W - 2 * M - 210
    total = len(days) * SUB
    order = list(range(n - 1))           # current ranking of the stocks (with hysteresis)
    pos = {i: float(i) for i in range(n)}
    pos[n - 1] = float(n - 1)            # reference bar stays last
    import imageio_ffmpeg
    writer = imageio_ffmpeg.write_frames(str(out), (W, H), fps=FPS, codec="libx264",
                                         pix_fmt_out="yuv420p", quality=8, macro_block_size=1,
                                         output_params=["-movflags", "+faststart"])
    writer.send(None)

    def frame(k, final=False):
        i, f = divmod(k, SUB)
        j = min(i + 1, len(days) - 1)
        w = f / SUB
        vals = [b["vals"][i] * (1 - w) + b["vals"][j] * w for b in bars]
        d = days[i]
        hi = max(0.05, max(abs(v) for v in vals) * 1.06)
        # swap neighbours only when one is clearly ahead: no flicker for near-ties
        margin = 0.0 if final else 0.01 * hi  # the first and last frames use the exact order
        if final:
            order.sort(key=lambda b: -vals[b])
        for _ in range(n):
            for a in range(len(order) - 1):
                if vals[order[a + 1]] > vals[order[a]] + margin:
                    order[a], order[a + 1] = order[a + 1], order[a]
        for rank, b in enumerate(order):
            pos[b] += (rank - pos[b]) * (1 if final else 0.18)
        neg = max(0.0, -min(vals))
        zero = bar_x0 + bar_w * neg / (hi + neg)
        scale = bar_w / (hi + neg)

        fig = C.plt.figure(figsize=(W / 100, H / 100), dpi=100)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, W)
        ax.set_ylim(H, 0)
        ax.axis("off")
        C.rounded(ax, M, 70, 34, 34, t["accent"], r=7)
        C.txt(ax, M + 17, 87, cfg.BRAND["letter"], 15, t["accent_ink"], C.SANS_BOLD, ha="center")
        C.txt(ax, M + 50, 87, f"THE YEAR IN STOCKS   ·   {year}", 16, t["muted"], C.SANS_BOLD)
        C.hline(ax, 130, t["faint"])
        C.txt(ax, M, 210, f"Top 10 stocks of {year}", 52, t["ink"], C.SERIF, weight="bold")
        C.txt(ax, M, 282, f"in the {index}", 52, t["ink"], C.SERIF, weight="bold")
        C.txt(ax, M, 350, "Change since Jan 1, day by day. Price only.", 22, t["muted"])

        for b in range(n):
            bar = bars[b]
            y = rows_top + pos[b] * row
            v = vals[b]
            if bar.get("ref"):
                C.hline(ax, y - 6, t["faint"], x0=M, x1=W - M)
            L = abs(v) * scale
            x = zero if v >= 0 else zero - L
            label = bar["label"] + (f"  {bar['ticker']}" if bar["ticker"] else "")
            C.txt(ax, M + 10, y + 22, label, 20, t["muted"] if bar.get("ref") else t["ink"],
                  C.SANS_BOLD)
            C.rounded(ax, x, y + 42, max(L, 6), 30, bar["color"], r=9)
            C.txt(ax, W - M - 10, y + 56, C.pct(v), 26,
                  t["pos"] if v >= 0 else t["neg"], C.NUM, ha="right")
        C.txt(ax, W - M - 10, bottom - 95, calendar.month_abbr[d.month].upper(), 110,
              t["ink"], C.NUM, ha="right", alpha=0.9)
        C.txt(ax, W - M - 10, bottom - 25, f"{d.day} {calendar.month_name[d.month]} {year}",
              18, t["muted"], C.SANS_BOLD, ha="right")
        C.hline(ax, 1720, t["faint"])
        C.txt(ax, M, 1758, f"Top 10 by price change since Jan 1 among {index} members on "
              f"{day:%b} {day.day}, {year}.", 15, t["muted"])
        C.txt(ax, M, 1788, "Price change only, dividends not included. Not investment advice.",
              15, t["muted"])
        C.txt(ax, W - M, 1850, cfg.BRAND["handle"], 22, t["accent"], C.SANS_BOLD, ha="right")
        buf = io.BytesIO()
        fig.savefig(buf, dpi=100, transparent=True)
        C.plt.close(fig)
        buf.seek(0)
        img = Image.alpha_composite(bg, Image.open(buf).convert("RGBA")).convert("RGB")
        return np.asarray(img)

    first = frame(0, final=True)
    for _ in range(int(HOLD_START * FPS)):
        writer.send(first)
    for k in range(total):
        writer.send(frame(k))
    last = frame(total - 1, final=True)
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
