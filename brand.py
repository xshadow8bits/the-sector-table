"""The Sector Table logo: a rounded square with three ranked bars (a league table),
the top bar in the accent colour, plus the wordmark "The Sector Table".

    python brand.py      writes the logo files to brand/
"""
import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)

NAVY = "#0E2240"
RED = "#E0301E"
WHITE = "#FFFFFF"
LIGHT = ["Source Sans Pro Light", "IBM Plex Sans", "DejaVu Sans"]
HEAVY = ["Source Sans Pro Black", "IBM Plex Sans", "DejaVu Sans"]

# bar lengths and positions inside the unit square (y grows downwards on our canvases)
_BARS = [(0.62, 0.24), (0.46, 0.44), (0.30, 0.64)]  # (length, top)
_BAR_H = 0.13


def draw_mark(ax, x, y, size, box=NAVY, top=RED, rest=WHITE, zorder=5):
    """Draw the mark with its top-left corner at (x, y) on a y-down canvas."""
    ax.add_patch(FancyBboxPatch((x, y), size, size,
                                boxstyle=f"round,pad=0,rounding_size={size * 0.22}",
                                fc=box, ec="none", zorder=zorder))
    for i, (length, ty) in enumerate(_BARS):
        ax.add_patch(FancyBboxPatch((x + size * 0.19, y + size * ty), size * length,
                                    size * _BAR_H,
                                    boxstyle=f"round,pad=0,rounding_size={size * 0.03}",
                                    fc=top if i == 0 else rest, ec="none", zorder=zorder + 1))


def draw_wordmark(ax, x, y, size, ink=NAVY, mark=True, mark_colors=None, zorder=5):
    """Mark plus "The Sector Table" on one line. (x, y) is the top-left; size = mark height.
    Returns the right edge, so callers can place text after it."""
    tx = x
    if mark:
        draw_mark(ax, x, y, size, **(mark_colors or {}), zorder=zorder)
        tx = x + size * 1.32
    fs = size * 0.62  # points = pixels at dpi 100 * 0.72; tuned by eye for our canvases
    a = ax.text(tx, y + size * 0.5, "The Sector ", fontsize=fs, color=ink, family=LIGHT,
                weight=300, va="center", zorder=zorder)
    r = ax.figure.canvas.get_renderer()
    w = a.get_window_extent(r).width
    b = ax.text(tx + w, y + size * 0.5, "Table", fontsize=fs, color=ink, family=HEAVY,
                weight=900, va="center", zorder=zorder)
    return tx + w + b.get_window_extent(r).width


def _canvas(w, h, bg):
    fig = plt.figure(figsize=(w / 100, h / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.axis("off")
    fig.patch.set_facecolor(bg)
    return fig, ax


def export(out_dir="brand"):
    out = Path(__file__).with_name(out_dir)
    out.mkdir(exist_ok=True)
    # 1. profile picture: the mark centred, safe inside Instagram's circle crop
    fig, ax = _canvas(1080, 1080, "#EEF2F7")
    draw_mark(ax, 240, 240, 600)
    fig.savefig(out / "profile_1080.png", dpi=100)
    plt.close(fig)
    # 2. mark alone, transparent background
    fig, ax = _canvas(512, 512, "none")
    draw_mark(ax, 16, 16, 480)
    fig.savefig(out / "mark_512.png", dpi=100, transparent=True)
    plt.close(fig)
    # 3. horizontal wordmark on light and on dark
    for name, bg, ink, colors in [("wordmark_light.png", "#EEF2F7", NAVY, {}),
                                  ("wordmark_dark.png", NAVY, WHITE,
                                   {"box": WHITE, "top": RED, "rest": NAVY})]:
        fig, ax = _canvas(1600, 400, bg)
        draw_wordmark(ax, 120, 110, 180, ink=ink, mark_colors=colors)
        fig.savefig(out / name, dpi=100, facecolor=bg)
        plt.close(fig)
    print("logo files written to", out)


if __name__ == "__main__":
    export()
