"""Drawing code for every post type. All images are 1080 x 1350 px (Instagram portrait).

Design rules:
- The title states the main finding. The chart then proves it.
- One accent color marks the story rows. All other rows stay quiet.
- Serif title, clean sans text, and a number font with even-width digits.
"""
import logging
import math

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
        import brand as B  # the logo mark: white box on dark themes, navy box on light ones
        dark = t.get("glass") or t is THEMES["dark"]
        B.draw_mark(ax, M, 56, 34, **({"box": "#FFFFFF", "rest": B.NAVY} if dark else {}))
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
        if self.t.get("glass"):  # frosted cards if the chart set them, else one large plate
            import glass
            boxes = getattr(self, "panels", None) or [
                ((M - 30, self.body_top - 58, W - M + 30, 1190), "plate")]
            glass.compose(self.fig, boxes, path)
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


# =================================================================== new daily posts
def _card(p, box, hot=False):
    """A tile: a glass card in the glass theme, a filled panel otherwise."""
    x0, y0, x1, y1 = box
    if p.t.get("glass"):
        p.panels = getattr(p, "panels", []) + [(box, hot)]
    else:
        rounded(p.ax, x0, y0, x1 - x0, y1 - y0, p.t["panel"], r=14)


def _spark(ax, x0, y0, w, h, values, color, lw=2.2):
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    xs = [x0 + w * i / (len(values) - 1) for i in range(len(values))]
    ys = [y0 + h - h * (v - lo) / span for v in values]
    ax.plot(xs, ys, color=color, lw=lw, solid_capstyle="round", solid_joinstyle="round")
    ax.add_patch(Circle((xs[-1], ys[-1]), 5, fc=color, ec="none"))


# ------------------------------------------------------------------- podium of the day
def podium(p, ups, downs, n_up, n_total, out):
    """ups/downs: 3 dicts each with name, sub, value (daily change)."""
    t, ax = p.t, p.ax
    top = p.body_top
    rh = 96

    def block(y, title, rows, col):
        txt(ax, M, y, title, 13, t["muted"], SANS_BOLD)
        for i, r in enumerate(rows):
            cy = y + 62 + i * rh
            first = i == 0
            ax.add_patch(Circle((M + 28, cy), 28, fc=col if first else "none",
                                ec=col, lw=2))
            txt(ax, M + 28, cy, str(i + 1), 22, t["bg"] if first else col, NUM, ha="center")
            txt(ax, M + 84, cy - 12, r["name"], 25 if first else 22, t["ink"],
                SANS_BOLD if first else SANS)
            txt(ax, M + 84, cy + 20, r["sub"], 12, t["muted"], NUM)
            txt(ax, W - M, cy, pct(r["value"]), 34 if first else 28, col, NUM, ha="right")
        return y + 62 + len(rows) * rh

    y = block(top + 4, "BIGGEST GAINS TODAY", ups, t["pos"])
    hline(ax, y - 30, t["faint"])
    y = block(y + 8, "BIGGEST DROPS TODAY", downs, t["neg"])

    # how the whole group did
    yb = y + 10
    txt(ax, M, yb, f"{n_up} of {n_total} rose today", 18, t["ink"], SANS_BOLD)
    frac = n_up / n_total
    rounded(ax, M, yb + 30, W - 2 * M, 16, t["neg"], r=8)
    rounded(ax, M, yb + 30, max((W - 2 * M) * frac, 8), 16, t["pos"], r=8)
    p.footer(["Daily price change of 50 large US companies (list in the caption).",
              "Price change only. Not investment advice."])
    p.save(out)


# --------------------------------------------------------------- the everything board
def everything(p, tiles, out):
    """tiles: dicts with name, value_text, change_text, change (sign), spark (list)."""
    t, ax = p.t, p.ax
    top = p.body_top - 10
    cols, gap = 2, 20
    tw = (W - 2 * M - gap) / cols
    th = (1176 - top - gap * 2) / 3
    for i, tl in enumerate(tiles):
        x = M + (i % cols) * (tw + gap)
        y = top + (i // cols) * (th + gap)
        _card(p, (x, y, x + tw, y + th), tl.get("hot", False))
        col = t["pos"] if tl["change"] > 0 else t["neg"] if tl["change"] < 0 else t["muted"]
        txt(ax, x + 26, y + 38, tl["name"].upper(), 13, t["muted"], SANS_BOLD)
        txt(ax, x + 26, y + 92, tl["value_text"], 38, t["ink"], NUM)
        txt(ax, x + 26, y + 140, tl["change_text"], 19, col, NUM)
        _spark(ax, x + tw - 190, y + 112, 160, 52, tl["spark"], col)
        txt(ax, x + tw - 26, y + th - 26, "LAST 30 DAYS", 10, t["muted"], SANS_BOLD, ha="right")
    p.footer(["Change from the previous close. Gold and oil are futures prices.",
              "The 10-year yield change is in percentage points. Not investment advice."])
    p.save(out)


# ------------------------------------------------------------------------ mood meter
MOOD_ZONES = [(0, 15, "Calm"), (15, 20, "Normal"), (20, 30, "Nervous"), (30, 50, "Scared")]


def mood_zone(v):
    for lo, hi, name in MOOD_ZONES:
        if v < hi:
            return name
    return "Scared"


def mood(p, vix, week_ago, low, high, hist, out):
    from matplotlib.patches import Wedge
    t, ax = p.t, p.ax
    cx, cy, r = W / 2, p.body_top + 330, 270
    zone_cols = [t["pos"], t["bar"], t["accent"], t["neg"]]
    for (lo, hi, name), col in zip(MOOD_ZONES, zone_cols):
        a0, a1 = 180 + 180 * lo / 50, 180 + 180 * hi / 50
        ax.add_patch(Wedge((cx, cy), r, a0 + 0.6, a1 - 0.6, width=44, fc=col, ec="none",
                           alpha=1 if name == mood_zone(vix) else 0.45))
        mid = math.radians((a0 + a1) / 2)
        txt(ax, cx + math.cos(mid) * (r + 34), cy + math.sin(mid) * (r + 34), name.upper(),
            12, t["muted"], SANS_BOLD, ha="center")
    ang = math.radians(180 + 180 * min(vix, 50) / 50)
    ax.add_line(plt.Line2D([cx, cx + math.cos(ang) * (r - 60)], [cy, cy + math.sin(ang) * (r - 60)],
                           color=t["ink"], lw=5, solid_capstyle="round"))
    ax.add_patch(Circle((cx, cy), 16, fc=t["ink"], ec="none"))
    txt(ax, cx, cy + 70, f"{vix:.1f}", 60, t["ink"], NUM, ha="center")
    txt(ax, cx, cy + 128, mood_zone(vix).upper(), 18, t["accent"], SANS_BOLD, ha="center")

    y = cy + 200
    stats = [("1 WEEK AGO", f"{week_ago:.1f}"), ("1-YEAR LOW", f"{low:.1f}"),
             ("1-YEAR HIGH", f"{high:.1f}")]
    w3 = (W - 2 * M) / 3
    for i, (k, v) in enumerate(stats):
        x = M + i * w3 + w3 / 2
        txt(ax, x, y, k, 12, t["muted"], SANS_BOLD, ha="center")
        txt(ax, x, y + 40, v, 30, t["ink"], NUM, ha="center")
    txt(ax, M, y + 100, "LAST 3 MONTHS", 12, t["muted"], SANS_BOLD)
    _spark(ax, M, y + 120, W - 2 * M, 80, hist, t["accent"], lw=2.6)
    p.footer(["The fear index (VIX) shows how big the market expects S&P 500 swings to be",
              "over the next 30 days. Calm below 15, scared above 30. Not investment advice."])
    p.save(out)


# --------------------------------------------------------------------- streak counter
def streak(p, n, up, last, best_up, best_down, out):
    """last: list of the last 30 daily returns; n: current streak length."""
    t, ax = p.t, p.ax
    top = p.body_top
    col = t["pos"] if up else t["neg"]
    txt(ax, M, top + 70, str(n), 150, col, NUM)
    txt(ax, M + 40 + 95 * len(str(n)), top + 40,
        f"{'up' if up else 'down'} day{'s' if n > 1 else ''}", 34, t["ink"], SANS_BOLD)
    txt(ax, M + 40 + 95 * len(str(n)), top + 92, "in a row for the S&P 500", 24, t["muted"])

    y = top + 230
    txt(ax, M, y, "THE LAST 30 TRADING DAYS", 12, t["muted"], SANS_BOLD)
    pitch = (W - 2 * M) / 30
    for i, r in enumerate(last):
        in_streak = i >= len(last) - n
        c = t["pos"] if r >= 0 else t["neg"]
        if not in_streak:
            c = t["pos_light"] if r >= 0 else t["neg_light"]
        h = 26 + min(abs(r) / 0.02, 1) * 74
        rounded(ax, M + i * pitch + 3, y + 150 - (h if r >= 0 else 0), pitch - 6, h, c, r=4)
    hline(ax, y + 150, t["muted"])
    txt(ax, W - M, y + 280, "TODAY", 11, t["muted"], SANS_BOLD, ha="right")

    y2 = y + 340
    gap = 20
    cw = (W - 2 * M - gap) / 2
    for i, (label, s) in enumerate([("LONGEST UP STREAK THIS YEAR", best_up),
                                    ("LONGEST DOWN STREAK THIS YEAR", best_down)]):
        x = M + i * (cw + gap)
        _card(p, (x, y2, x + cw, y2 + 190))
        txt(ax, x + 26, y2 + 40, label, 12, t["muted"], SANS_BOLD)
        txt(ax, x + 26, y2 + 100, f"{s['n']} days", 40, t["pos"] if i == 0 else t["neg"], NUM)
        txt(ax, x + 26, y2 + 150, s["dates"], 16, t["muted"])
    if getattr(p, "panels", None):  # the streak cards are glass; add a plate for the top part
        p.panels = [((M - 30, top - 58, W - M + 30, y2 - 24), "plate")] + p.panels
    p.footer(["A streak counts closes in a row in the same direction. Bar height = size of the move.",
              "The S&P 500 index. Price change only. Not investment advice."])
    p.save(out)


# ------------------------------------------------------------ is this month usually good
def season(p, years, avg, n_up, so_far, month_name, out):
    """years: list of (year, return) for this month; the last one is this year so far."""
    t, ax = p.t, p.ax
    top = p.body_top
    stats = [(f"AVERAGE {month_name.upper()}", pct(avg)),
             ("YEARS IT ROSE", f"{n_up} of {len(years) - 1}"),
             (f"{month_name.upper()} {years[-1][0]} SO FAR", pct(so_far))]
    w3 = (W - 2 * M) / 3
    for i, (k, v) in enumerate(stats):
        x = M + i * w3
        txt(ax, x, top + 10, k, 12, t["muted"], SANS_BOLD)
        c = t["ink"] if i == 1 else (t["pos"] if (avg if i == 0 else so_far) >= 0 else t["neg"])
        txt(ax, x, top + 58, v, 38, c, NUM)

    y0, y1 = top + 150, 1110
    hi = max(abs(r) for _, r in years) or 0.01
    zero = (y0 + y1) / 2
    scale = (y1 - y0) / 2 / hi
    pitch = (W - 2 * M) / len(years)
    for i, (yr, r) in enumerate(years):
        last = i == len(years) - 1
        c = t["accent"] if last else (t["pos"] if r >= 0 else t["neg"])
        h = max(abs(r) * scale, 3)
        rounded(ax, M + i * pitch + 2, zero - h if r >= 0 else zero, pitch - 4, h, c, r=3)
        if last or i % 5 == 0:
            txt(ax, M + i * pitch + pitch / 2, y1 + 34, str(yr), 11,
                t["accent"] if last else t["muted"], NUM, ha="center")
    hline(ax, zero, t["muted"])
    ax.add_line(plt.Line2D([M, W - M], [zero - avg * scale] * 2, color=t["ink"], lw=1.2,
                           ls=(0, (3, 4)), alpha=0.8))
    txt(ax, W - M, zero - avg * scale - 16, "AVERAGE", 10, t["ink"], SANS_BOLD, ha="right")
    p.footer([f"S&P 500 index change in {month_name} of each year (price only, from the last close",
              "of the previous month). The gold bar is this year so far. Not investment advice."])
    p.save(out)


# ------------------------------------------------------------------ daily top 25
def top25(p, rows, out):
    """rows: dicts with rank, move (int, or None = new in the top 25), name, ticker,
    ytd, day (today's change), hot."""
    t, ax = p.t, p.ax
    top = p.body_top - 8
    rh = (1180 - top - 30) / len(rows)
    x_rank, x_move, x_name = M + 4, M + 58, M + 132
    x_ytd, x_day = W - M - 150, W - M
    for x, label, ha in [(x_rank, "RANK", "left"), (x_name, "STOCK", "left"),
                         (x_ytd, "SINCE JAN 1", "right"), (x_day, "TODAY", "right")]:
        txt(ax, x, top + 4, label, 11, t["muted"], SANS_BOLD, ha=ha)
    top += 26
    for i, r in enumerate(rows):
        y = top + i * rh
        cy = y + rh / 2
        if r.get("hot"):
            rounded(ax, M - 14, y + 2, W - 2 * M + 28, rh - 4, t["panel"], r=8)
        elif i % 5 == 4 and i < len(rows) - 1:
            hline(ax, y + rh, t["faint"])
        txt(ax, x_rank, cy, f"{r['rank']:02d}", 17, t["accent"] if r["rank"] <= 3 else t["ink"],
            NUM)
        mv = r["move"]
        if mv is None:
            txt(ax, x_move, cy, "NEW", 11, t["accent"], SANS_BOLD)
        elif mv:
            txt(ax, x_move, cy, ("▲" if mv > 0 else "▼") + str(abs(mv)), 13,
                t["pos"] if mv > 0 else t["neg"], SYMBOL)
        else:
            txt(ax, x_move + 6, cy, "–", 13, t["muted"])
        name = txt(ax, x_name, cy, r["name"], 17, t["ink"], SANS_BOLD if r.get("hot") else SANS)
        w = name.get_window_extent(p.fig.canvas.get_renderer()).width
        txt(ax, x_name + w + 10, cy + 1, r["ticker"], 11, t["muted"], NUM)
        txt(ax, x_ytd, cy, pct(r["ytd"]), 18, t["pos"] if r["ytd"] >= 0 else t["neg"], NUM,
            ha="right")
        txt(ax, x_day, cy, pct(r["day"]), 15, t["pos"] if r["day"] >= 0 else t["neg"], NUM,
            ha="right")
    p.footer(["▲▼ Places moved since the previous trading day. NEW = joined the top 25 today.",
              "Ranked by share price change since Jan 1 among index members. Not investment advice."])
    p.save(out)

