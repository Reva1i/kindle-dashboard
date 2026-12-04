"""Drawing primitives tuned for a 16-level grayscale e-ink screen."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_PATH = Path(__file__).resolve().parent.parent / "fonts" / "NotoSansTC[wght].ttf"
REGULAR, BOLD = 400, 700
BLACK, DARK, MID, LIGHT, PALE, WHITE = 0, 68, 119, 187, 238, 255
EINK_STEP = 17  # 255 / 15: the panel shows 16 gray levels
SUPERSAMPLE = 4
ELLIPSIS = "…"

SPARK_PAD = 4
SPARK_LINE = 2
SPARK_DOT = 3.5
PILL_RADIUS = 8
PILL_BORDER = 2
PILL_FONT = 22
PILL_INSET = 14
TRIANGLE = 11


@lru_cache(maxsize=None)
def font(size: int, weight: int = REGULAR) -> ImageFont.FreeTypeFont:
    face = ImageFont.truetype(str(FONT_PATH), size)
    face.set_variation_by_axes([weight])
    return face


def supersampled(size: tuple[int, int], paint: Callable[[ImageDraw.ImageDraw, float], None]) -> Image.Image:
    """Paint at SUPERSAMPLE× on white and shrink, for smooth shapes (PIL shapes aren't antialiased)."""
    big = Image.new("L", (size[0] * SUPERSAMPLE, size[1] * SUPERSAMPLE), WHITE)
    paint(ImageDraw.Draw(big), SUPERSAMPLE)
    return big.resize(size, Image.Resampling.LANCZOS)


def quantize(img: Image.Image) -> Image.Image:
    return img.point(lambda v: min(255, round(v / EINK_STEP) * EINK_STEP))


def format_price(value: float | None) -> str:
    if value is None:
        return "—"
    if value >= 1000:
        return f"{value:,.0f}"
    if value >= 1:
        return f"{value:,.2f}"
    return f"{value:.4g}"


def format_pct(value: float | None) -> str:
    if value is None:
        return "—"
    size = abs(value)
    return f"{size:.1f}%" if size >= 100 else f"{size:.2f}%"


def fit_text(text: str, face: ImageFont.FreeTypeFont, max_width: float) -> str:
    if face.getlength(text) <= max_width:
        return text
    while text and face.getlength(text + ELLIPSIS) > max_width:
        text = text[:-1]
    return text + ELLIPSIS


def sparkline(values: Sequence[float], size: tuple[int, int]) -> Image.Image | None:
    if len(values) < 2:
        return None
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    w, h = size
    step = (w - 2 * SPARK_PAD) / (len(values) - 1)

    def paint(d: ImageDraw.ImageDraw, s: float) -> None:
        pts = [((SPARK_PAD + i * step) * s, (SPARK_PAD + (hi - v) / span * (h - 2 * SPARK_PAD)) * s)
               for i, v in enumerate(values)]
        start_y = pts[0][1]
        for x in range(0, int(w * s), int(8 * s)):  # dotted line at the period's first value
            d.line([(x, start_y), (x + 3 * s, start_y)], fill=LIGHT, width=int(s))
        d.line(pts, fill=BLACK, width=int(SPARK_LINE * s), joint="curve")
        x, y = pts[-1]
        r = SPARK_DOT * s
        d.ellipse([x - r, y - r, x + r, y + r], fill=BLACK)

    return supersampled(size, paint)


def change_pill(pct: float | None, size: tuple[int, int]) -> Image.Image:
    """Rising: solid black with ▲. Falling: outlined with ▼. Unknown: faint outline and a dash."""
    w, h = size
    rising = pct is not None and pct >= 0
    bg, fg = (BLACK, WHITE) if rising else (WHITE, BLACK)

    def paint(d: ImageDraw.ImageDraw, s: float) -> None:
        d.rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=PILL_RADIUS * s, fill=bg,
                            outline=BLACK if pct is not None else LIGHT, width=int(PILL_BORDER * s))
        if pct is None:
            return
        cx, cy, t = (PILL_INSET + TRIANGLE / 2) * s, h / 2 * s, TRIANGLE * s
        tip, base = (cy - t / 2, cy + t / 2) if rising else (cy + t / 2, cy - t / 2)
        d.polygon([(cx, tip), (cx - t / 2, base), (cx + t / 2, base)], fill=fg)

    tile = supersampled(size, paint)
    ImageDraw.Draw(tile).text((w - PILL_INSET, h / 2), format_pct(pct), font=font(PILL_FONT, BOLD),
                              fill=fg if pct is not None else MID, anchor="rm")
    return tile
