"""Crisp pixel text (Cubic 11, 繁中) drawn straight onto the art-pixel canvas, with a 1-px halo."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_PATH = Path(__file__).resolve().parent.parent / "fonts" / "Cubic_11.ttf"
DESIGN_PX = 12  # 1200 units/em → one font pixel per canvas pixel at this size
PAD = 2  # room for the widest halo


@lru_cache(maxsize=None)
def _font() -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_PATH), DESIGN_PX)


@lru_cache(maxsize=512)
def _mask(text: str) -> Image.Image:
    """1-bit ink mask of the text at design size, padded so the halo fits."""
    width = int(_font().getlength(text)) + 2 * PAD
    img = Image.new("L", (max(width, 1), DESIGN_PX + 2 * PAD), 0)
    d = ImageDraw.Draw(img)
    d.fontmode = "1"
    d.text((PAD, PAD), text, font=_font(), fill=255)
    return img


def text_width(text: str, scale: int = 1) -> int:
    return (_mask(text).width - 2 * PAD) * scale


def draw_text(art: Image.Image, xy: tuple[int, int], text: str, fill: int, halo: int | None,
              scale: int = 1, align: str = "left", halo_width: int = 1) -> None:
    """Draw at art-pixel position xy (top-left of the text box; align='right'/'center' moves it)."""
    mask = _mask(text)
    size = (mask.width * scale, mask.height * scale)
    x, y = xy
    if align == "right":
        x -= text_width(text, scale)
    elif align == "center":
        x -= text_width(text, scale) // 2
    box = (x - PAD * scale, y - PAD * scale)
    if halo is not None:
        ring = mask.filter(ImageFilter.MaxFilter(2 * halo_width + 1)).resize(size, Image.Resampling.NEAREST)
        art.paste(halo, box, ring)
    art.paste(fill, box, mask.resize(size, Image.Resampling.NEAREST))
