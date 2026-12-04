"""A twinkling pixel-art night sky for the banner, generated in code (no image assets).

Each Kindle update shows the next frame, so the sky slowly changes over the day.

    .venv/bin/python -m dashboard.stars out/sky.gif   # smooth preview of the whole loop
"""

from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image

from dashboard.draw import BLACK, DARK, LIGHT, MID, WHITE

ART_PIXEL = 3  # screen pixels per art pixel: chunky, dotted look
LOOP_FRAMES = 48
FRAME_MINUTES = 30  # one frame per Kindle update → the loop takes a day
SEED = 7
PERIODS = (4, 6, 8, 12, 16, 24)  # all divide LOOP_FRAMES, so the loop is seamless
STAR_COUNTS = {"dot": 110, "plus": 16, "diamond": 9, "sparkle": 7}  # per BASE_AREA of sky
BASE_AREA = 253 * 87  # the 758×260 banner, in art pixels
RADIUS = {"dot": 0, "plus": 1, "diamond": 2, "sparkle": 7}
SHOOTING_EVERY = 12
SHOOTING_LENGTH = 16
PREVIEW_MS = 220

Pixel = tuple[int, int, int]  # dx, dy, gray


@dataclass(frozen=True)
class Star:
    x: int
    y: int
    kind: str
    period: int
    phase: int


def frame_index(t: datetime) -> int:
    return int(t.timestamp() // (FRAME_MINUTES * 60)) % LOOP_FRAMES


def make_sky(cols: int, rows: int, seed: int = SEED) -> tuple[Star, ...]:
    rng = random.Random(seed)
    stars = []
    density = cols * rows / BASE_AREA
    for kind, count in STAR_COUNTS.items():
        r = RADIUS[kind]
        if cols <= 2 * r or rows <= 2 * r:
            continue
        for _ in range(round(count * density)):
            stars.append(Star(rng.randrange(r, cols - r), rng.randrange(r, rows - r), kind,
                              rng.choice(PERIODS), rng.randrange(LOOP_FRAMES)))
    return tuple(stars)


def brightness(star: Star, frame: int) -> float:
    """0 (dim) … 1 (bright), a smooth cosine pulse with the star's own period and phase."""
    t = ((frame + star.phase) % star.period) / star.period
    return 0.5 - 0.5 * math.cos(2 * math.pi * t)


def _dot(level: float) -> list[Pixel]:
    gray = WHITE if level > 0.66 else LIGHT if level > 0.33 else DARK
    return [(0, 0, gray)]


def _plus(level: float) -> list[Pixel]:
    arm = WHITE if level > 0.6 else MID if level > 0.25 else None
    return [(0, 0, WHITE)] + ([(dx, dy, arm) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))] if arm else [])


def _diamond(level: float) -> list[Pixel]:
    if level < 0.3:
        return [(0, 0, MID)]
    gray = WHITE if level > 0.7 else LIGHT
    ring = ((0, -2), (1, -1), (2, 0), (1, 1), (0, 2), (-1, 1), (-2, 0), (-1, -1))
    return [(dx, dy, gray) for dx, dy in ring]


def _sparkle(level: float) -> list[Pixel]:
    arm = 2 + round(level * (RADIUS["sparkle"] - 2))
    px: list[Pixel] = [(dx, dy, WHITE) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    for i in range(2, arm + 1):
        gray = WHITE if i < arm - 1 else LIGHT if i < arm else MID
        px += [(i, 0, gray), (-i, 0, gray), (0, i, gray), (0, -i, gray)]
    if level > 0.75:
        px += [(dx, dy, MID) for dx in (-2, 2) for dy in (-2, 2)]
    return px


SPRITES = {"dot": _dot, "plus": _plus, "diamond": _diamond, "sparkle": _sparkle}


def _shooting_star(cols: int, rows: int, frame: int) -> list[tuple[int, int, int]]:
    """Every SHOOTING_EVERY frames a meteor streaks down-left somewhere in the sky."""
    if frame % SHOOTING_EVERY != SHOOTING_EVERY // 2:
        return []
    rng = random.Random(SEED * 1000 + frame)
    x0, y0 = rng.randrange(cols // 3, cols - 2), rng.randrange(2, rows // 2)
    tail = ((x0 + i, y0 - i // 2) for i in range(SHOOTING_LENGTH))
    return [(x, y, WHITE if i < 3 else LIGHT if i < 8 else MID) for i, (x, y) in enumerate(tail)]


def _within(star: Star, box: tuple[int, int, int, int] | None) -> bool:
    if box is None:
        return False
    r = RADIUS[star.kind]
    return box[0] - r <= star.x <= box[2] + r and box[1] - r <= star.y <= box[3] + r


def paint_stars(art: Image.Image, frame: int, keep: float = 1.0, rows: int | None = None,
                avoid: tuple[int, int, int, int] | None = None) -> None:
    """Plot the star field onto an art-pixel canvas (lighten only). keep < 1 hides stars behind
    cloud; rows limits the field to the top of the canvas; no star lands inside the avoid box."""
    cols, height = art.size
    field = rows or height
    hide = random.Random(SEED + 1)
    stars = [s for s in make_sky(cols, field) if hide.random() < keep and not _within(s, avoid)]
    pixels = [(s.x + dx, s.y + dy, g) for s in stars
              for dx, dy, g in SPRITES[s.kind](brightness(s, frame % LOOP_FRAMES))]
    for x, y, gray in pixels + _shooting_star(cols, field, frame % LOOP_FRAMES):
        if 0 <= x < cols and 0 <= y < field:
            art.putpixel((x, y), max(gray, art.getpixel((x, y))))


def sky_image(width: int, height: int, frame: int) -> Image.Image:
    cols, rows = -(-width // ART_PIXEL), -(-height // ART_PIXEL)
    art = Image.new("L", (cols, rows), BLACK)
    paint_stars(art, frame)
    return art.resize((cols * ART_PIXEL, rows * ART_PIXEL), Image.Resampling.NEAREST).crop((0, 0, width, height))


def save_preview_gif(path: Path, width: int = 758, height: int = 260) -> None:
    frames = [sky_image(width, height, f) for f in range(LOOP_FRAMES)]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=PREVIEW_MS, loop=0)


if __name__ == "__main__":
    save_preview_gif(Path(sys.argv[1] if len(sys.argv) > 1 else "out/sky.gif"))
