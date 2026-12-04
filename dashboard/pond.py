"""A koi pond seen from above, on the same coarse art-pixel canvas as the sky scene.

Dithered water whose depth follows the time of day, lotus leaves with veins and a notch, a lotus
flower, koi that swim a seamless loop with wagging tails and shadows on the pond floor, surface
glints, and ripples (many small ones when it rains). The caption and forecast band come from layout.

    .venv/bin/python -m dashboard.pond out/pond.gif   # smooth preview of the whole loop
"""

from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from dashboard.draw import BLACK, DARK, LIGHT, MID, PALE, WHITE
from dashboard.scene import BAYER, COLS, GROUND, ROWS, TONES, Sky
from dashboard.stars import LOOP_FRAMES

SEED = 23
WATER_DAY, WATER_NIGHT, WATER_TWILIGHT = 0.40, 0.17, 0.28
RAIN_DIM = 0.04
SHALLOWS = 0.10  # the water lightens toward the stones at the bottom
SHALLOWS_FROM = 230
FISH_SHADOW, LEAF_SHADOW = 0.17, 0.24
SHADOW_OFFSET = (6, 7)  # far below the fish: they swim mid-water
WAG_CYCLES = 24  # tail beats per loop; an integer keeps the loop seamless
SPINE_POINTS = 16
PATH_SAMPLES = 1200
GLINTS = {"day": 70, "dawn": 45, "dusk": 45, "night": 22}
GLINT_PERIODS = (4, 6, 8, 12)
RIPPLES_CALM, RIPPLE_R = 4, 22
RAIN_RIPPLES = {"drizzle": 12, "rain": 22, "thunder": 26}
RAIN_RIPPLE_R = 8
STONE_Y = GROUND - 4
VEINS = 14

Point = tuple[float, float]
Box = tuple[int, int, int, int]


@dataclass(frozen=True)
class Koi:
    length: float
    width: float
    body: int  # the lit side
    shade: int  # the side away from the light, so the body reads as round
    fins: int
    ridge: int  # dorsal fin line along the back
    patch: int | None
    patches: tuple[tuple[float, float, float, float], ...]  # (from s, to s, sideways shift, size)
    laps: int  # times round its path per loop; negative swims the other way
    offset: float
    path: tuple[float, ...]  # cx, cy, ax, ay, bx, by, phase


KOI = (
    Koi(54, 8.0, WHITE, LIGHT, PALE, MID, MID,
        ((0.02, 0.13, 0.0, 0.62), (0.28, 0.46, 0.3, 0.72), (0.56, 0.68, -0.3, 0.6)),
        1, 0.0, (130, 168, 78, 70, 18, 14, 0.0)),  # kohaku: white with red (mid gray) patches
    Koi(46, 7.0, DARK, BLACK, LIGHT, MID, None, (), -1, 0.3, (150, 196, 58, 48, 12, 16, 1.7)),  # karasu
    Koi(48, 7.0, PALE, LIGHT, LIGHT, MID, None, (), 1, 0.55, (118, 122, 70, 50, 16, 10, 3.1)),  # ogon
    Koi(40, 6.0, WHITE, LIGHT, PALE, LIGHT, MID, ((0.04, 0.11, 0.0, 0.5),),
        -2, 0.8, (98, 210, 52, 42, 18, 12, 4.4)),  # tancho: one round spot on the head
)
LIGHT_FROM = (-0.55, -0.65)  # top-left, as on the leaves
LEAVES = (  # cx, cy, radius — 荷葉 seen from above: round, wavy rim, veins from a center boss
    (216, 30, 40), (242, 112, 19), (190, 96, 12),
    (20, 246, 34), (82, 276, 19), (12, 182, 14), (158, 262, 13),
)
FLOWER = (170, 58)
RIM_WAVES, RIM_WAVE = 13, 0.022


def _dither(level: np.ndarray) -> np.ndarray:
    rows, cols = level.shape
    scaled = np.clip(level, 0, 1) * (len(TONES) - 1)
    low = np.minimum(scaled.astype(int), len(TONES) - 2)
    bayer = np.tile(np.array(BAYER), (rows // 4 + 1, cols // 4 + 1))[:rows, :cols]
    tones = np.array(TONES, dtype=np.uint8)
    return np.where((scaled - low) * 16 > bayer, tones[low + 1], tones[low])


def _water_level(sky: Sky) -> np.ndarray:
    base = {"day": WATER_DAY, "night": WATER_NIGHT}.get(sky.period, WATER_TWILIGHT)
    if sky.kind in RAIN_RIPPLES:
        base -= RAIN_DIM
    y, x = np.mgrid[0:GROUND, 0:COLS].astype(float)
    swell = 0.04 * np.sin(x * 0.07 + y * 0.05) + 0.03 * np.sin(x * 0.13 - y * 0.09 + 1.3)
    shallows = SHALLOWS * np.clip((y - SHALLOWS_FROM) / (GROUND - SHALLOWS_FROM), 0, 1)
    return base + swell + shallows


# ── koi ──────────────────────────────────────────────────────────────────────

def _path_points(path: tuple[float, ...]) -> np.ndarray:
    cx, cy, ax, ay, bx, by, phase = path
    u = np.linspace(0, 2 * math.pi, PATH_SAMPLES, endpoint=False)
    return np.stack([cx + ax * np.cos(u) + bx * np.sin(2 * u + phase),
                     cy + ay * np.sin(u) + by * np.cos(3 * u + phase)], axis=1)


def _spine(koi: Koi, t: float) -> list[Point]:
    """Head first. The body trails along the path; the tail wags more than the head."""
    pts = _path_points(koi.path)
    if koi.laps < 0:
        pts = pts[::-1]
    seg = np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)
    arc = np.concatenate([[0], np.cumsum(seg)])
    total = arc[-1]
    head = ((t * abs(koi.laps) + koi.offset) % 1) * total
    spine = []
    for i in range(SPINE_POINTS):
        s = i / (SPINE_POINTS - 1)
        at = (head - s * koi.length) % total
        k = int(np.searchsorted(arc, at, side="right") - 1) % PATH_SAMPLES
        frac = (at - arc[k]) / max(seg[k], 1e-6)
        p = pts[k] + (pts[(k + 1) % PATH_SAMPLES] - pts[k]) * frac
        nxt = pts[(k + 1) % PATH_SAMPLES] - pts[k]
        nx, ny = -nxt[1], nxt[0]
        norm = math.hypot(nx, ny) or 1.0
        wag = 1.8 * s ** 1.6 * math.sin(2 * math.pi * (WAG_CYCLES * t - 1.1 * s))
        spine.append((p[0] + nx / norm * wag, p[1] + ny / norm * wag))
    return spine


def _radius(koi: Koi, s: float) -> float:
    """Blunt round head, full shoulders, a long taper to the tail."""
    if s < 0.12:
        return koi.width * (0.7 + 0.3 * math.sin(s / 0.12 * math.pi / 2))
    if s < 0.35:
        return koi.width
    return koi.width * (1 - 0.8 * ((s - 0.35) / 0.65) ** 1.3)


def _normal(spine: list[Point], i: int) -> Point:
    a, b = spine[max(i - 1, 0)], spine[min(i + 1, len(spine) - 1)]
    dx, dy = a[0] - b[0], a[1] - b[1]
    n = math.hypot(dx, dy) or 1.0
    return -dy / n, dx / n


def _discs(d: ImageDraw.ImageDraw, spine: list[Point], koi: Koi, fill: int, shift: Point = (0, 0),
           scale: float = 1.0, span: tuple[float, float] = (0.0, 1.0), side: float = 0.0,
           toward_light: float = 0.0) -> None:
    for i in reversed(range(len(spine))):
        s = i / (len(spine) - 1)
        if not span[0] <= s <= span[1]:
            continue
        full = _radius(koi, s)
        r = full * scale
        nx, ny = _normal(spine, i)
        x = spine[i][0] + shift[0] + nx * side * full + LIGHT_FROM[0] * toward_light * full
        y = spine[i][1] + shift[1] + ny * side * full + LIGHT_FROM[1] * toward_light * full
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def _oval(center: Point, axis: Point, a: float, b: float, steps: int = 12) -> list[Point]:
    ux, uy = axis
    return [(center[0] + ux * a * math.cos(k * 2 * math.pi / steps) - uy * b * math.sin(k * 2 * math.pi / steps),
             center[1] + uy * a * math.cos(k * 2 * math.pi / steps) + ux * b * math.sin(k * 2 * math.pi / steps))
            for k in range(steps)]


def _unit(x: float, y: float) -> Point:
    n = math.hypot(x, y) or 1.0
    return x / n, y / n


def _fins(spine: list[Point], koi: Koi) -> list[list[Point]]:
    """A forked tail fan and two paddle-shaped pectoral fins swept back from the shoulders."""
    tail, before = spine[-1], spine[-3]
    dx, dy = _unit(tail[0] - before[0], tail[1] - before[1])
    px_, py_ = -dy, dx
    size = koi.length * 0.3

    def turn(angle: float, length: float) -> Point:
        c, s = math.cos(angle), math.sin(angle)
        return tail[0] + (dx * c - dy * s) * length, tail[1] + (dx * s + dy * c) * length

    polys = [[(tail[0] + px_ * 1.5, tail[1] + py_ * 1.5), turn(0.5, size), turn(0.15, size * 0.62),
              turn(-0.15, size * 0.62), turn(-0.5, size), (tail[0] - px_ * 1.5, tail[1] - py_ * 1.5)]]
    i = round(0.2 * (SPINE_POINTS - 1))
    nx, ny = _normal(spine, i)
    bx, by = _unit(spine[i + 1][0] - spine[i][0], spine[i + 1][1] - spine[i][1])
    r = _radius(koi, 0.2)
    a, b = koi.width * 0.8, koi.width * 0.4
    for side in (1, -1):
        out = (nx * side, ny * side)
        axis = _unit(out[0] * 0.75 + bx * 0.65, out[1] * 0.75 + by * 0.65)
        base = (spine[i][0] + out[0] * r * 0.75, spine[i][1] + out[1] * r * 0.75)
        polys.append(_oval((base[0] + axis[0] * a, base[1] + axis[1] * a), axis, a, b))
    return polys


def _layer() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("L", (COLS, ROWS), 0)
    return img, ImageDraw.Draw(img)


def _fish_shadows(t: float) -> np.ndarray:
    mask, d = _layer()
    for koi in KOI:
        spine = _spine(koi, t)
        _discs(d, spine, koi, 255, shift=SHADOW_OFFSET)
        for poly in _fins(spine, koi):
            d.polygon([(x + SHADOW_OFFSET[0], y + SHADOW_OFFSET[1]) for x, y in poly], fill=255)
    return np.asarray(mask)[:GROUND] > 0


def _paint_koi(px: np.ndarray, t: float) -> None:
    for koi in KOI:
        spine = _spine(koi, t)
        layer, d = _layer()
        edge = DARK if koi.fins > MID else BLACK
        for poly in _fins(spine, koi):
            d.polygon(poly, fill=koi.fins, outline=edge)
        _discs(d, spine, koi, koi.shade)
        _discs(d, spine, koi, koi.body, scale=0.78, toward_light=0.22)
        for start, end, side, size in koi.patches:
            _discs(d, spine, koi, koi.patch, scale=size, span=(start, end), side=side, toward_light=0.1)
        ridge = [spine[i] for i in range(len(spine)) if 0.28 <= i / (len(spine) - 1) <= 0.62]
        d.line(ridge, fill=koi.ridge, width=1)
        outline = _discs_mask(spine, koi)
        body = np.asarray(outline)
        rim = body & ~np.asarray(outline.filter(ImageFilter.MinFilter(3)))
        shape = np.asarray(layer) > 0
        shape |= body
        px[shape] = np.asarray(layer)[shape]
        px[rim] = DARK if koi.body > MID else MID
        if koi.body > MID:
            nx, ny = _normal(spine, 1)
            r = _radius(koi, 0.07) * 0.62
            for side in (1, -1):
                x, y = round(spine[1][0] + nx * side * r), round(spine[1][1] + ny * side * r)
                if 0 <= x < COLS and 0 <= y < GROUND:
                    px[y, x] = BLACK


def _discs_mask(spine: list[Point], koi: Koi) -> Image.Image:
    img, d = _layer()
    _discs(d, spine, koi, 255)
    return img.point(lambda v: 255 if v else 0).convert("1")


# ── surface ──────────────────────────────────────────────────────────────────

def _within(x: float, y: float, box: Box | None, pad: int = 2) -> bool:
    return box is not None and box[0] - pad <= x <= box[2] + pad and box[1] - pad <= y <= box[3] + pad


def _paint_glints(px: np.ndarray, sky: Sky, t: float, avoid: Box | None) -> None:
    if sky.kind in RAIN_RIPPLES:
        return
    rng = random.Random(SEED)
    for _ in range(GLINTS.get(sky.period, 40)):
        x, y = rng.uniform(4, COLS - 8), rng.uniform(4, STONE_Y - 10)
        period, phase, length = rng.choice(GLINT_PERIODS), rng.random(), rng.choice((2, 3, 3, 4))
        level = 0.5 - 0.5 * math.cos(2 * math.pi * (t * LOOP_FRAMES / period + phase))
        if level < 0.45 or _within(x, y, avoid):
            continue
        x += 2 * math.sin(2 * math.pi * (t * 4 + phase))
        tone = WHITE if level > 0.8 else LIGHT
        for dx in range(length):
            xi, yi = round(x) + dx, round(y)
            if 0 <= xi < COLS:
                px[yi, xi] = tone


def _paint_ripples(px: np.ndarray, sky: Sky, t: float, avoid: Box | None) -> None:
    raining = sky.kind in RAIN_RIPPLES
    count = RAIN_RIPPLES.get(sky.kind, RIPPLES_CALM)
    max_r = RAIN_RIPPLE_R if raining else RIPPLE_R
    rng = random.Random(SEED + 1)
    for _ in range(count):
        cx, cy = rng.uniform(10, COLS - 10), rng.uniform(10, STONE_Y - 16)
        speed, phase = rng.choice((2, 3, 4) if raining else (1, 2)), rng.random()
        grow = (t * speed + phase) % 1
        if _within(cx, cy, avoid, pad=max_r // 2):
            continue
        for ring, lag in ((1.0, 0.0), (0.6, 0.18)):
            g = grow - lag
            if g <= 0:
                continue
            r = max_r * g * ring + 1
            tone = WHITE if g < 0.35 else LIGHT if g < 0.7 else MID
            steps = max(8, int(math.pi * r))
            for k in range(steps):
                a = 2 * math.pi * k / steps
                x, y = round(cx + r * math.cos(a)), round(cy + r * math.sin(a) * 0.9)
                if 0 <= x < COLS and 0 <= y < GROUND:
                    px[y, x] = tone


def _paint_moonlight(px: np.ndarray, sky: Sky, t: float) -> None:
    if sky.period != "night" or sky.moon is None:
        return
    cx, cy, r = 40 + sky.moon * (COLS - 80), 64, 8
    for dy in range(-r, r + 1, 2):  # broken into wobbling strokes, like a reflection
        half = math.sqrt(max(r * r - dy * dy, 0)) * (0.4 + 0.6 * sky.phase * 2 if sky.phase <= 0.5
                                                        else 0.4 + 0.6 * (1 - sky.phase) * 2)
        shift = 2 * math.sin(2 * math.pi * (t * 6) + dy * 0.7)
        for x in range(round(cx - half + shift), round(cx + half + shift) + 1):
            if 0 <= x < COLS:
                px[cy + dy, x] = PALE


# ── leaves, flowers, stones ──────────────────────────────────────────────────

def _leaf_masks() -> tuple[np.ndarray, np.ndarray]:
    """(leaf tone where a leaf is, else 0; shadow mask on open water)"""
    tones = np.zeros((GROUND, COLS), dtype=np.int16)
    shadow = np.zeros((GROUND, COLS), dtype=bool)
    y, x = np.mgrid[0:GROUND, 0:COLS].astype(float)
    bayer = np.tile(np.array(BAYER), (GROUND // 4 + 1, COLS // 4 + 1))[:GROUND, :COLS]
    for n, (cx, cy, r) in enumerate(LEAVES):
        dx, dy = x - cx, y - cy
        dist, ang = np.hypot(dx, dy), np.arctan2(dy, dx)
        edge = r * (1 + RIM_WAVE * np.sin(RIM_WAVES * ang + n * 1.7) + RIM_WAVE * np.sin(5 * ang + n))
        sx, sy = dx - SHADOW_OFFSET[0], dy - SHADOW_OFFSET[1]
        shadow |= np.hypot(sx, sy) <= edge
        inside = dist <= edge
        lit = (dx + dy) / r  # light from the top-left
        bright = 0.35 + 0.6 * (dist / r) - 0.12 * lit  # cupped: shaded center, bright toward the rim
        leaf = np.where(bright * 16 > bayer, LIGHT, MID)
        leaf = np.where(dist < 2.5, MID, leaf)
        leaf = np.where(dist < 1.2, PALE, leaf)
        leaf = np.where(dist > edge - 1.3, np.where(lit < 0, PALE, DARK), leaf)
        tones = np.where(inside, leaf, tones)
    return tones, shadow & (tones == 0)


def _paint_veins(d: ImageDraw.ImageDraw) -> None:
    for n, (cx, cy, r) in enumerate(LEAVES):
        for k in range(VEINS):
            a = 2 * math.pi * k / VEINS + n
            inner, outer = 3, r - 2.5
            d.line([(cx + math.cos(a) * inner, cy + math.sin(a) * inner),
                    (cx + math.cos(a) * outer, cy + math.sin(a) * outer)], fill=MID)


def _petal(d: ImageDraw.ImageDraw, c: Point, a: float, length: float, width: float, fill: int) -> None:
    cx, cy = c
    tip = (cx + math.cos(a) * length, cy + math.sin(a) * length)
    mid = (cx + math.cos(a) * length * 0.55, cy + math.sin(a) * length * 0.55)
    left = (mid[0] + math.cos(a + math.pi / 2) * width, mid[1] + math.sin(a + math.pi / 2) * width)
    right = (mid[0] - math.cos(a + math.pi / 2) * width, mid[1] - math.sin(a + math.pi / 2) * width)
    d.polygon([c, left, tip, right], fill=fill, outline=DARK)


def _paint_flower(d: ImageDraw.ImageDraw) -> None:
    """A lotus seen from above: two rings of petals around a seed pod, and a closed bud."""
    cx, cy = FLOWER
    for k in range(10):
        _petal(d, FLOWER, 2 * math.pi * k / 10, 18, 6.5, LIGHT)
    for k in range(7):
        _petal(d, FLOWER, 2 * math.pi * (k + 0.5) / 7, 12, 4.5, WHITE)
    d.ellipse([cx - 4.5, cy - 4.5, cx + 4.5, cy + 4.5], fill=PALE, outline=DARK)
    for k in range(6):
        a = 2 * math.pi * k / 6
        d.point((round(cx + math.cos(a) * 2), round(cy + math.sin(a) * 2)), fill=MID)


def _paint_stones(d: ImageDraw.ImageDraw) -> None:
    rng = random.Random(SEED + 2)
    x = -6.0
    while x < COLS + 6:
        rx, ry = rng.uniform(6, 12), rng.uniform(4, 7)
        cy = STONE_Y + rng.uniform(-2, 3)
        d.ellipse([x, cy - ry, x + 2 * rx, cy + ry], fill=MID, outline=DARK)
        d.ellipse([x + rx * 0.4, cy - ry * 0.7, x + rx * 1.1, cy - ry * 0.1], fill=LIGHT)
        x += 2 * rx - rng.uniform(1, 4)


def paint_pond(sky: Sky, frame: float, avoid: Box | None = None) -> Image.Image:
    """frame may be fractional (smooth previews); the loop repeats every LOOP_FRAMES frames."""
    t = (frame % LOOP_FRAMES) / LOOP_FRAMES
    level = _water_level(sky)
    level = level - FISH_SHADOW * _fish_shadows(t)
    leaf_tones, leaf_shadow = _leaf_masks()
    level = level - LEAF_SHADOW * leaf_shadow
    px = np.zeros((ROWS, COLS), dtype=np.uint8)
    px[:GROUND] = _dither(level)
    _paint_moonlight(px, sky, t)
    _paint_koi(px, t)
    _paint_glints(px, sky, t, avoid)
    _paint_ripples(px, sky, t, avoid)
    leafy = leaf_tones > 0
    px[:GROUND][leafy] = leaf_tones[leafy]
    art = Image.fromarray(px, "L")
    d = ImageDraw.Draw(art)
    _paint_veins(d)
    _paint_flower(d)
    _paint_stones(d)
    d.rectangle([0, GROUND, COLS - 1, ROWS - 1], fill=BLACK)
    return art


def save_preview_gif(path: Path, sky: Sky, frames: int = 96, ms: int = 120) -> None:
    from dashboard.stars import ART_PIXEL
    images = [paint_pond(sky, i * LOOP_FRAMES / frames).resize((COLS * ART_PIXEL, ROWS * ART_PIXEL),
                                                                Image.Resampling.NEAREST) for i in range(frames)]
    images[0].save(path, save_all=True, append_images=images[1:], duration=ms, loop=0)


if __name__ == "__main__":
    from datetime import datetime

    from dashboard.scene import sky_state
    save_preview_gif(Path(sys.argv[1] if len(sys.argv) > 1 else "out/pond.gif"), sky_state(None, datetime(2026, 12, 4, 14)))
