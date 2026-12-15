"""Glass style (frosted cards over a lit backdrop) for the market weather post.

Rules taken from the pedronauck "glassmorphism" skill:
- Glass needs a backdrop that carries light: a diagonal gradient with 2-3 large
  blurred color shapes. Over a flat fill, glass reads as a gray box.
- Thin light fill, one light direction (bright rim top-left, soft shadow below),
  moderate blur so the backdrop stays visible as shape and color.
- Glanceable cards with large light numerals suit glass; keep a margin around them.
- Dark backdrop, so the ink is white.
"""
import io

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import charts as C

W, H, M = C.W, C.H, C.M

THEME = dict(bg="#140F2E", ink="#FFFFFF", muted="#C3C6DA", faint="#FFFFFF33",
             accent="#F2C46D", accent_ink="#1A1430", pos="#7FE3B4", neg="#FF9A94",
             cloud="#DCDFF0", rain="#8FB8FF", panel="#FFFFFF22", bar="#FFFFFF55",
             pos_light="#7FE3B48C", neg_light="#FF9A948C", glass=True)


def _backdrop(seed=7):
    return _backdrop_size(W, H, seed)


def _backdrop_size(w, h, seed=7):
    """Diagonal gradient (deep indigo top-left to deep teal bottom-right) plus glow shapes.
    The glow positions are set for 1080 x 1350 and stretched to other heights."""
    y, x = np.mgrid[0:h, 0:w]
    t = ((x / w) + (y / h)) / 2
    a, b = np.array([28, 20, 66]), np.array([8, 40, 58])
    base = (a * (1 - t[..., None]) + b * t[..., None]).astype(np.float32)
    img = Image.fromarray(base.clip(0, 255).astype("uint8"), "RGB").convert("RGBA")

    sy = h / 1350
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    d.ellipse((-160, 120 * sy, 560, 760 * sy), fill=(242, 160, 70, 200))     # warm glow, top-left
    d.ellipse((560, 520 * sy, 1300, 1180 * sy), fill=(40, 190, 170, 170))    # teal, right
    d.ellipse((120, 860 * sy, 760, 1460 * sy), fill=(120, 80, 230, 170))     # violet, bottom-left
    glow = glow.filter(ImageFilter.GaussianBlur(150))
    img = Image.alpha_composite(img, glow)

    rng = np.random.default_rng(seed)  # static grain, a few percent
    arr = np.asarray(img).astype(np.int16)
    arr[..., :3] += rng.integers(-5, 6, size=(h, w, 1), dtype=np.int16)
    return Image.fromarray(arr.clip(0, 255).astype("uint8"), "RGBA")


def _mask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
    return m


def _frost(img, box, hot, r=26):
    """Frosted card: shadow, blurred backdrop crop, light fill, rim lit from top-left.

    hot: False = normal card, True = story card (denser, gold rim),
    "plate" = large reading surface for lists and tables: a smoked tint under the
    white fill keeps white text readable over the bright glows (skill: stabilized plate).
    """
    plate = hot == "plate"
    if plate:
        hot = False
    x0, y0, x1, y1 = map(int, box)
    w, h = x1 - x0, y1 - y0
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((x0 + 4, y0 + 18, x1 + 4, y1 + 18), r,
                                             fill=(6, 4, 20, 120))
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(22)))

    crop = img.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(26))
    if plate:
        crop = Image.alpha_composite(crop, Image.new("RGBA", (w, h), (16, 12, 36, 110)))
    fill = Image.new("RGBA", (w, h), (255, 255, 255, 46 if hot else 30 if not plate else 20))
    crop = Image.alpha_composite(crop, fill)
    # light from the top-left: a soft sheen that fades toward the bottom-right
    yy, xx = np.mgrid[0:h, 0:w]
    sheen = np.clip(1 - ((xx / w) * 0.6 + (yy / h)), 0, 1) ** 2 * 34
    sheen_img = Image.fromarray(np.dstack([np.full((h, w), 255)] * 3 + [sheen]).astype("uint8"), "RGBA")
    crop = Image.alpha_composite(crop, sheen_img)
    img.paste(crop, (x0, y0), _mask(w, h, r))

    rim = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(rim)
    d.rounded_rectangle((x0, y0, x1 - 1, y1 - 1), r, outline=(255, 255, 255, 60), width=2)
    d.arc((x0, y0, x0 + 2 * r, y0 + 2 * r), 180, 270, fill=(255, 255, 255, 150), width=2)
    d.line((x0 + r, y0, x0 + w * 0.55, y0), fill=(255, 255, 255, 150), width=2)
    d.line((x0, y0 + r, x0, y0 + h * 0.45), fill=(255, 255, 255, 110), width=2)
    if hot:
        d.rounded_rectangle((x0, y0, x1 - 1, y1 - 1), r, outline=(242, 196, 109, 150), width=2)
    return Image.alpha_composite(img, rim)


def weather_map(p, tiles, out):
    """Same layout and data as charts.weather_map, drawn as glass cards."""
    t, ax = p.t, p.ax
    top = p.body_top
    cols, gap = 3, 18
    tw = (W - 2 * M - gap * (cols - 1)) / cols
    th = (1170 - top - gap * 3) / 4
    boxes = []
    for i, tl in enumerate(tiles):
        x = M + (i % cols) * (tw + gap)
        y = top + (i // cols) * (th + gap)
        boxes.append(((x, y, x + tw, y + th), tl["hot"]))
        kind = C.weather_kind(tl["value"])
        C.weather_icon(ax, t, kind, x + 46, y + 52)
        C.txt(ax, x + tw - 22, y + 40, kind.upper(), 11, t["muted"], C.SANS_BOLD, ha="right")
        C.txt(ax, x + 24, y + th - 80, tl["name"], 17, t["ink"], C.SANS_BOLD if tl["hot"] else C.SANS)
        C.txt(ax, x + 24, y + th - 38, C.pct(tl["value"]), 32,
              t["pos"] if tl["value"] >= 0 else t["neg"], C.NUM)
        C.txt(ax, x + tw - 22, y + th - 34, tl["sub"], 11, t["muted"], C.NUM, ha="right")
    p.footer(["Sunny = up 1% or more. Partly sunny = up 0.2% to 1%. Cloudy = flat.",
              "Rain = down 0.2% to 1%. Storm = down 1% or more. Not investment advice."])
    compose(p.fig, boxes, out)


def compose(fig, boxes, out):
    """Backdrop, then the frosted panels, then the chart drawn on a transparent layer."""
    buf = io.BytesIO()
    fig.savefig(buf, dpi=100, transparent=True)
    C.plt.close(fig)
    buf.seek(0)
    ink = Image.open(buf).convert("RGBA")

    img = _backdrop()
    for box, hot in boxes:
        img = _frost(img, box, hot)
    Image.alpha_composite(img, ink).convert("RGB").save(out)
