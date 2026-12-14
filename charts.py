"""Drawing code for every post type. All images are 1080 x 1350 px (Instagram portrait).

Design rules:
- The title states the main finding. The chart then proves it.
- One accent color marks the story rows. All other rows stay quiet.
- Serif title, clean sans text, and a number font with even-width digits.
"""
import logging

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)

W, H, M = 1080, 1350, 80  # width, height, side margin (px)

THEMES = {
    "paper": dict(bg="#F5F0E6", panel="#EAE2D2", ink="#1C1B19", muted="#6F6A60",
                  faint="#DCD3C1", bar="#C3B9A5", pos="#1D7A57", neg="#B53B3B",
                  pos_light="#BCD9C6", neg_light="#EBC3BE", accent="#9C6B1C",
                  accent_ink="#F5F0E6", cloud="#B5AD9C", rain="#4C6E9C"),
    "dark": dict(bg="#0D1321", panel="#18213A", ink="#F3EFE6", muted="#8F96A8",
                 faint="#263049", bar="#3A4766", pos="#5BCB94", neg="#F07474",
                 pos_light="#2F5E4A", neg_light="#6B3438", accent="#D9B36C",
                 accent_ink="#0D1321", cloud="#7D8599", rain="#6E96D6"),
}
# Windows fonts first; IBM Plex is installed on the GitHub runner (see workflow).
SERIF = ["Georgia", "IBM Plex Serif", "DejaVu Serif"]
SANS = ["Source Sans Pro", "IBM Plex Sans", "DejaVu Sans"]
SANS_BOLD = ["Source Sans Pro SemiBold", "IBM Plex Sans", "DejaVu Sans"]
NUM = ["Bahnschrift", "IBM Plex Sans", "DejaVu Sans"]
SYMBOL = ["Segoe UI Symbol", "DejaVu Sans"]


# ------------------------------------------------------------------ primitives
def txt(ax, x, y, s, size, color, fam=SANS, **kw):
    kw.setdefault("va", "center")
    if fam is SANS_BOLD:
        kw.setdefault("weight", "semibold")
    return ax.text(x, y, s, fontsize=size, color=color, family=fam, **kw)


def rounded(ax, x, y, w, h, color, r=8, **kw):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=color, ec="none", lw=0, **kw))


def hline(ax, y, color, x0=M, x1=W - M, lw=1):
    ax.add_line(plt.Line2D([x0, x1], [y, y], color=color, lw=lw))


def pct(x, digits=1):
    return f"{x * 100:+.{digits}f}%".replace("-", "−")


def money(x):
    return f"${x:,.0f}"


class Post:
    """One image: masthead, title, deck, body (drawn by caller), footer."""

    def __init__(self, t, brand, series, date_label, week, title, deck):
        self.t = t
        self.fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
        ax = self.ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, W)
        ax.set_ylim(H, 0)
        ax.axis("off")
        self.fig.patch.set_facecolor(t["bg"])
        self.brand = brand
        # masthead
        rounded(ax, M, 58, 30, 30, t["accent"], r=6)
        txt(ax, M + 15, 73, brand["letter"], 13, t["accent_ink"], SANS_BOLD, ha="center")
        txt(ax, M + 46, 73, f"{series.upper()}   ·   WEEK {week}", 14, t["muted"], SANS_BOLD)
        txt(ax, W - M, 73, date_label.upper(), 14, t["muted"], SANS_BOLD, ha="right")
        hline(ax, 108, t["faint"])
        self.body_top = self._titles(title, deck)

    def _titles(self, title, deck):
        """Title on one line if it fits, else on two balanced lines. Returns body top."""
        ax, t = self.ax, self.t
        one = txt(ax, M, 175, title, 40, t["ink"], SERIF, weight="bold")
        if one.get_window_extent(self.fig.canvas.get_renderer()).width <= W - 2 * M:
            txt(ax, M, 232, deck, 19, t["muted"])
            return 330
        one.remove()
        words = title.split()
        cut = min(range(1, len(words)),
                  key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
        txt(ax, M, 150, " ".join(words[:cut]), 40, t["ink"], SERIF, weight="bold")
        txt(ax, M, 207, " ".join(words[cut:]), 40, t["ink"], SERIF, weight="bold")
        txt(ax, M, 262, deck, 19, t["muted"])
        return 345

    def footer(self, lines):
        ax, t = self.ax, self.t
        hline(ax, 1196, t["faint"])
        y = 1228
        for line in lines:
            txt(ax, M, y, line, 13, t["muted"])
            y += 25
        txt(ax, W - M, 1300, self.brand["handle"], 17, t["accent"], SANS_BOLD, ha="right")

    def save(self, path):
        if self.t.get("glass"):  # one large frosted plate behind the chart body
            import glass
            glass.compose(self.fig, [((M - 30, self.body_top - 58, W - M + 30, 1190), "plate")],
                          path)
            return
        self.fig.savefig(path, dpi=100, facecolor=self.t["bg"])
        plt.close(self.fig)


# ------------------------------------------------------------- shared row table
def _row(p, y, rh, hot):
    if hot:
        rounded(p.ax, M - 18, y + 4, W - 2 * M + 36, rh - 8, p.t["panel"], r=12)
    else:
        hline(p.ax, y + rh, p.t["faint"])


def _name(p, x, cy, name, sub, hot):
    txt(p.ax, x, cy - 11, name, 22, p.t["ink"], SANS_BOLD if hot else SANS)
    txt(p.ax, x, cy + 18, sub, 12, p.t["muted"], NUM)


def _headers(p, top, left, mid, right, mid_x):
    t = p.t
    txt(p.ax, M, top - 26, left, 12, t["muted"], SANS_BOLD)
    if mid:
        txt(p.ax, mid_x, top - 26, mid, 12, t["muted"], SANS_BOLD)
    txt(p.ax, W - M, top - 26, right, 12, t["muted"], SANS_BOLD, ha="right")


def diverging_table(p, rows, top, rh, name_x, show_rank, header):
    """rows: dicts with name, sub, value, hot, optional rank/move."""
    t, ax = p.t, p.ax
    _headers(p, top, *header, name_x)
    pos_max = max(0.001, max(r["value"] for r in rows))
    neg_max = max(0.0, -min(r["value"] for r in rows))
    bl, br = 585, 845
    scale = (br - bl) / (pos_max + neg_max)
    zero = bl + neg_max * scale
    for i, r in enumerate(rows):
        y = top + i * rh
        cy = y + rh / 2
        _row(p, y, rh, r["hot"])
        if show_rank:
            txt(ax, M + 6, cy, f"{r['rank']:02d}", 26, t["accent"] if r["hot"] else t["ink"], NUM)
            mv = r.get("move", 0)
            if mv:
                txt(ax, M + 72, cy, ("▲" if mv > 0 else "▼") + str(abs(mv)), 14,
                    t["pos"] if mv > 0 else t["neg"], SYMBOL)
        _name(p, name_x, cy, r["name"], r["sub"], r["hot"])
        v = r["value"]
        L = abs(v) * scale
        x = zero if v >= 0 else zero - L
        col = (t["accent"] if r["hot"] else t["bar"]) if v >= 0 else t["neg"]
        rounded(ax, x, cy - 7, max(L, 4), 14, col, r=7)
        txt(ax, W - M, cy, pct(v), 24, t["pos"] if v >= 0 else t["neg"], NUM, ha="right")
    ax.add_line(plt.Line2D([zero, zero], [top + 8, top + rh * len(rows) - 8],
                           color=t["muted"], lw=1, alpha=0.6))


# --------------------------------------------------------------- post: league
def league_table(p, rows, week_ago_label, out):
    diverging_table(p, rows, p.body_top, 76, M + 150, True, ("RANK", "SECTOR", "SINCE JAN 1"))
    p.footer([f"▲▼ Places moved since {week_ago_label}. Price change only, dividends not included.",
              "Each sector is measured by its SPDR sector fund (ticker shown). Not investment advice."])
    p.save(out)


# ----------------------------------------------------------------- post: cart
def shopping_cart(p, rows, out):
    diverging_table(p, rows, p.body_top, 76, M, False, ("BRAND", None, "SINCE JAN 1"))
    p.footer(["Your cart = equal dollars in each brand on Jan 1. Price change only.",
              "Brands are shown by their company's stock. Not investment advice."])
    p.save(out)


# ------------------------------------------------------------- post: distance
def distance_from_top(p, rows, out):
    """rows: name, sub, value (<= 0, distance below the 52-week high), hot."""
    t, ax = p.t, p.ax
    top, rh = p.body_top, 76
    _headers(p, top, "SECTOR", None, "BELOW ITS HIGH", 0)
    far = max(0.01, max(-r["value"] for r in rows))
    right, left = 845, 470
    scale = (right - left) / far
    for i, r in enumerate(rows):
        y = top + i * rh
        cy = y + rh / 2
        _row(p, y, rh, r["hot"])
        _name(p, M, cy, r["name"], r["sub"], r["hot"])
        d = -r["value"]
        col = t["pos"] if d <= 0.03 else (t["bar"] if d <= 0.10 else t["neg"])
        if r["hot"] and d <= 0.03:
            col = t["accent"]
        rounded(ax, left, cy - 7, right - left, 14, t["faint"], r=7)
        L = max(d * scale, 4)
        rounded(ax, right - L, cy - 7, L, 14, col, r=7)
        label = "At its high" if d < 0.0005 else pct(r["value"])
        txt(ax, W - M, cy, label, 24 if d >= 0.0005 else 18,
            t["pos"] if d <= 0.03 else t["ink"] if d <= 0.10 else t["neg"], NUM, ha="right")
    ax.add_line(plt.Line2D([right, right], [top + 8, top + rh * len(rows) - 8],
                           color=t["ink"], lw=1.5))
    txt(ax, right, top + rh * len(rows) + 16, "52-WEEK HIGH", 11, t["muted"], SANS_BOLD, ha="center")
    p.footer(["Green = within 3% of its highest close in the last 52 weeks. Red = more than 10% below.",
              "Each sector is measured by its SPDR sector fund (ticker shown). Not investment advice."])
    p.save(out)


# ----------------------------------------------------------- post: scoreboard
def scoreboard(p, items, focus, start_label, end_label, out):
    t, ax = p.t, p.ax
    top, rh = p.body_top, 136
    vmax = max(i["value"] for i in items) * 1.04
    x0, x1 = M, W - M
    scale = (x1 - x0) / vmax
    start_x = x0 + 1000 * scale
    for k, r in enumerate(items):
        y = top + k * rh
        hot, up = r["name"] in focus, r["value"] >= 1000
        if hot:
            rounded(ax, M - 18, y, W - 2 * M + 36, rh - 14, t["panel"], r=14)
        txt(ax, M, y + 34, r["name"], 23, t["ink"], SANS_BOLD)
        txt(ax, M, y + 62, r["note"], 12, t["muted"], NUM)
        txt(ax, W - M, y + 36, money(r["value"]), 38, t["ink"], NUM, ha="right")
        gain = r["value"] - 1000
        txt(ax, W - M, y + 72, ("+" if gain >= 0 else "−") + money(abs(gain)), 15,
            t["pos"] if up else t["neg"], NUM, ha="right")
        rounded(ax, x0, y + 92, x1 - x0, 10, t["faint"], r=5)
        fill = t["accent"] if (hot and up) else (t["neg"] if not up else t["bar"])
        rounded(ax, x0, y + 92, r["value"] * scale, 10, fill, r=5)
    yb = top + rh * len(items) - 10
    ax.add_line(plt.Line2D([start_x, start_x], [top + 80, yb], color=t["ink"], lw=1.2,
                           ls=(0, (2, 4)), alpha=0.7))
    txt(ax, start_x, yb + 18, "$1,000 START", 11, t["muted"], SANS_BOLD, ha="center")
    p.footer([f"Start: close of {start_label}. End: close of {end_label}. "
              "Baskets split the $1,000 equally.",
              "Price change only, dividends not included. Not investment advice."])
    p.save(out)


# --------------------------------------------------------------- post: weather
def _sun(ax, x, y, r, col):
    ax.add_patch(Circle((x, y), r, fc=col, ec="none"))
    import math
    for k in range(8):
        a = k * math.pi / 4
        ax.add_line(plt.Line2D([x + math.cos(a) * r * 1.45, x + math.cos(a) * r * 1.9],
                               [y + math.sin(a) * r * 1.45, y + math.sin(a) * r * 1.9],
                               color=col, lw=3, solid_capstyle="round"))


def _cloud(ax, x, y, s, col):
    for dx, dy, rr in [(-0.55, 0.15, 0.42), (0, -0.15, 0.55), (0.55, 0.15, 0.4)]:
        ax.add_patch(Circle((x + dx * s, y + dy * s), rr * s, fc=col, ec="none"))
    rounded(ax, x - 0.95 * s, y + 0.05 * s, 1.9 * s, 0.5 * s, col, r=0.25 * s)


def weather_icon(ax, t, kind, x, y):
    if kind == "Sunny":
        _sun(ax, x, y, 14, t["accent"])
    elif kind == "Partly sunny":
        _sun(ax, x - 10, y - 8, 11, t["accent"])
        _cloud(ax, x + 6, y + 6, 17, t["cloud"])
    elif kind == "Cloudy":
        _cloud(ax, x, y, 20, t["cloud"])
    elif kind == "Rain":
        _cloud(ax, x, y - 6, 19, t["cloud"])
        for dx in (-12, 0, 12):
            ax.add_line(plt.Line2D([x + dx, x + dx - 5], [y + 18, y + 30], color=t["rain"],
                                   lw=3, solid_capstyle="round"))
    else:  # Storm
        _cloud(ax, x, y - 6, 19, t["muted"])
        ax.add_patch(Polygon([[x + 2, y + 10], [x - 9, y + 27], [x, y + 27], [x - 5, y + 40],
                              [x + 10, y + 21], [x + 1, y + 21], [x + 7, y + 10]],
                             closed=True, fc=t["accent"], ec="none"))


def weather_kind(move):
    if move >= 0.01:
        return "Sunny"
    if move >= 0.002:
        return "Partly sunny"
    if move > -0.002:
        return "Cloudy"
    if move > -0.01:
        return "Rain"
    return "Storm"


def weather_map(p, tiles, out):
    """tiles: dicts with name, sub, value, hot. First tile is the whole market."""
    t, ax = p.t, p.ax
    top = p.body_top
    cols, gap = 3, 16
    tw = (W - 2 * M - gap * (cols - 1)) / cols
    th = (1170 - top - gap * 3) / 4
    for i, tl in enumerate(tiles):
        x = M + (i % cols) * (tw + gap)
        y = top + (i // cols) * (th + gap)
        rounded(ax, x, y, tw, th, t["panel"] if tl["hot"] else t["bg"], r=14)
        if not tl["hot"]:
            ax.add_patch(FancyBboxPatch((x, y), tw, th, boxstyle="round,pad=0,rounding_size=14",
                                        fc="none", ec=t["faint"], lw=1.2))
        kind = weather_kind(tl["value"])
        weather_icon(ax, t, kind, x + 46, y + 52)
        txt(ax, x + tw - 22, y + 40, kind.upper(), 11, t["muted"], SANS_BOLD, ha="right")
        txt(ax, x + 24, y + th - 78, tl["name"], 17, t["ink"], SANS_BOLD if tl["hot"] else SANS)
        txt(ax, x + 24, y + th - 38, pct(tl["value"]), 30,
            t["pos"] if tl["value"] >= 0 else t["neg"], NUM)
        txt(ax, x + tw - 22, y + th - 34, tl["sub"], 11, t["muted"], NUM, ha="right")
    p.footer(["Sunny = up 1% or more. Partly sunny = up 0.2% to 1%. Cloudy = flat.",
              "Rain = down 0.2% to 1%. Storm = down 1% or more. Not investment advice."])
    p.save(out)


# --------------------------------------------------------------- post: squares
def year_squares(p, months, out):
    """months: list of (label, [daily returns], month return)."""
    t, ax = p.t, p.ax
    top = p.body_top + 10
    rh = min(70, (1110 - top) / max(1, len(months)))
    x0, x1 = M + 70, W - M - 120
    pitch = (x1 - x0) / 23
    sq = pitch * 0.8
    for i, (label, rets, mret) in enumerate(months):
        cy = top + i * rh + rh / 2
        txt(ax, M, cy, label.upper(), 13, t["muted"], SANS_BOLD)
        for k, r in enumerate(rets):
            if r >= 0.01:
                col = t["pos"]
            elif r >= 0:
                col = t["pos_light"]
            elif r > -0.01:
                col = t["neg_light"]
            else:
                col = t["neg"]
            rounded(ax, x0 + k * pitch, cy - sq / 2, sq, sq, col, r=4)
        txt(ax, W - M, cy, pct(mret), 20, t["pos"] if mret >= 0 else t["neg"], NUM, ha="right")
    ly = top + len(months) * rh + 34
    x = M
    for col, label in [(t["pos"], "Up 1%+"), (t["pos_light"], "Up"), (t["neg_light"], "Down"),
                       (t["neg"], "Down 1%+")]:
        rounded(ax, x, ly - 10, 20, 20, col, r=4)
        txt(ax, x + 30, ly, label, 14, t["muted"])
        x += 150
    p.footer(["One square = one trading day. Right column = change for the month.",
              "The S&P 500 is measured by the SPY fund. Price change only. Not investment advice."])
    p.save(out)
