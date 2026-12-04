"""Weather icons drawn from primitives on a 100×100 unit grid (no icon font needed)."""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

from dashboard.draw import BLACK, LIGHT, WHITE, supersampled

STROKE = 6
RAYS = 8
KINDS = ("clear", "mostly_clear", "partly", "cloudy", "fog", "drizzle", "rain", "snow", "thunder")


def _sun(d: ImageDraw.ImageDraw, u: float, cx: float, cy: float, r: float) -> None:
    d.ellipse([(cx - r) * u, (cy - r) * u, (cx + r) * u, (cy + r) * u], fill=WHITE, outline=BLACK,
              width=int(STROKE * u))
    for k in range(RAYS):
        a = 2 * math.pi * k / RAYS
        inner, outer = r + 7, r + 15
        d.line([((cx + inner * math.cos(a)) * u, (cy + inner * math.sin(a)) * u),
                ((cx + outer * math.cos(a)) * u, (cy + outer * math.sin(a)) * u)],
               fill=BLACK, width=int(STROKE * u))


def _moon(d: ImageDraw.ImageDraw, u: float, cx: float, cy: float, r: float) -> None:
    d.ellipse([(cx - r) * u, (cy - r) * u, (cx + r) * u, (cy + r) * u], fill=BLACK)
    ox, oy, orad = cx + r * 0.45, cy - r * 0.35, r * 0.82
    d.ellipse([(ox - orad) * u, (oy - orad) * u, (ox + orad) * u, (oy + orad) * u], fill=WHITE)


def _cloud(d: ImageDraw.ImageDraw, u: float, x: float, y: float, w: float, fill: int = WHITE) -> None:
    """A cloud w units wide (≈0.62w tall); outlined by painting a grown black copy first."""
    shapes = (
        ("rect", x, y + 0.36 * w, x + w, y + 0.62 * w, 0.13 * w),
        ("circle", x + 0.3 * w, y + 0.38 * w, 0.2 * w),
        ("circle", x + 0.62 * w, y + 0.3 * w, 0.28 * w),
    )
    for grow, colour in ((STROKE, BLACK), (0, fill)):
        for shape in shapes:
            if shape[0] == "rect":
                _, x0, y0, x1, y1, rad = shape
                d.rounded_rectangle([(x0 - grow) * u, (y0 - grow) * u, (x1 + grow) * u, (y1 + grow) * u],
                                    radius=(rad + grow) * u, fill=colour)
            else:
                _, cx, cy, r = shape
                d.ellipse([(cx - r - grow) * u, (cy - r - grow) * u, (cx + r + grow) * u, (cy + r + grow) * u],
                          fill=colour)


def _sky(d: ImageDraw.ImageDraw, u: float, cx: float, cy: float, r: float, is_day: bool) -> None:
    (_sun if is_day else _moon)(d, u, cx, cy, r)


def _precip(d: ImageDraw.ImageDraw, u: float, kind: str) -> None:
    w = int(STROKE * u)
    if kind == "rain":
        for x in (32, 52, 72):
            d.line([(x * u, 66 * u), ((x - 7) * u, 90 * u)], fill=BLACK, width=w)
    elif kind == "drizzle":
        for x, y in ((32, 70), (52, 80), (72, 70), (42, 92), (62, 92)):
            d.ellipse([(x - 3.5) * u, (y - 3.5) * u, (x + 3.5) * u, (y + 3.5) * u], fill=BLACK)
    elif kind == "snow":
        for x, y in ((30, 74), (52, 84), (74, 74)):
            d.ellipse([(x - 5) * u, (y - 5) * u, (x + 5) * u, (y + 5) * u], fill=WHITE, outline=BLACK, width=w // 2)
    elif kind == "thunder":
        bolt = [(56, 58), (40, 80), (52, 80), (44, 98), (66, 72), (54, 72), (62, 58)]
        d.polygon([(x * u, y * u) for x, y in bolt], fill=BLACK)
    elif kind == "fog":
        for y, x0, x1 in ((72, 16, 84), (84, 26, 92)):
            d.line([(x0 * u, y * u), (x1 * u, y * u)], fill=BLACK, width=w)


def weather_icon(kind: str, is_day: bool, size: int) -> Image.Image:
    def paint(d: ImageDraw.ImageDraw, s: float) -> None:
        u = size * s / 100
        if kind == "clear":
            _sky(d, u, 50, 50, 20 if is_day else 30, is_day)
        elif kind == "mostly_clear":
            _sky(d, u, 40, 40, 17, is_day)
            _cloud(d, u, 44, 54, 48)
        elif kind == "partly":
            _sky(d, u, 34, 34, 15, is_day)
            _cloud(d, u, 20, 36, 72)
        elif kind == "cloudy":
            _cloud(d, u, 34, 14, 58, fill=LIGHT)
            _cloud(d, u, 8, 34, 74)
        else:
            _cloud(d, u, 14, 6, 72)
            _precip(d, u, kind)

    return supersampled((size, size), paint)
