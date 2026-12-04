"""Tones, the Noto Sans font (issue covers) and number formatting for a 16-level e-ink screen."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageFont

FONT_PATH = Path(__file__).resolve().parent.parent / "fonts" / "NotoSansTC[wght].ttf"
REGULAR, BOLD = 400, 700
BLACK, DARK, MID, LIGHT, PALE, WHITE = 0, 68, 119, 187, 238, 255
EINK_STEP = 17  # 255 / 15: the panel shows 16 gray levels


@lru_cache(maxsize=None)
def font(size: int, weight: int = REGULAR) -> ImageFont.FreeTypeFont:
    face = ImageFont.truetype(str(FONT_PATH), size)
    face.set_variation_by_axes([weight])
    return face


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


