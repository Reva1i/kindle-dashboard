"""Paint "Taichung's sky right now" on a coarse art-pixel canvas (3×3 screen px per art px).

Sky by time of day (dithered twilight), real sun/moon positions and moon phase, twinkling stars,
drifting clouds, rain/snow/fog/lightning from the weather code, and a pixel skyline whose windows
light up at night.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache

from PIL import Image, ImageDraw

from dashboard.astro import arc_point, moon_arc, moon_phase, sun_arc, time_of_day
from dashboard.draw import BLACK, DARK, LIGHT, MID, WHITE
from dashboard.stars import paint_stars
from dashboard.weather import Weather, condition

COLS, ROWS = 253, 342
GROUND = 296  # first art row of the black street band
HORIZON = 262  # sun and moon sink behind the buildings here
PEAK = 26
ARC_LEFT, ARC_RIGHT = 24, 229
TONES = (BLACK, DARK, MID, LIGHT, WHITE)
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))

SUN_R, MOON_R = 7, 10
MAX_CLOUDS = 8
CLOUD_TOP, CLOUD_BOTTOM = 18, 96  # keep clouds above the caption
CITY_GLOW, GLOW_START = 0.22, 0.78
CRATERS = frozenset({(-4, -3), (-3, -3), (-4, -2), (3, -5), (2, 1), (3, 1), (-1, 5), (5, 3)})
DAY_TOP, DAY_HAZE, OVERCAST_DIM = 0.86, 0.14, 0.25
CLOUD_DRIFT = 0.08  # art px per minute
CITY_SEED = 11
RAIN_DROPS = {"drizzle": 70, "rain": 150, "thunder": 200}
RAIN_PER_MM = 25
MAX_DROPS = 360
FOG_DEPTH = 90
DAY_HOURS = range(6, 18)  # fallback when the weather (sunrise/sunset) is missing


@dataclass(frozen=True)
class Sky:
    when: datetime  # local
    period: str  # day / dawn / dusk / night
    cloud: float  # 0…1
    kind: str  # clear, partly, cloudy, fog, drizzle, rain, snow, thunder…
    rain_mm: float
    sun: float | None  # position on today's arc, 0 east … 1 west
    moon: float | None
    phase: float  # 0 new … 0.5 full

    @property
    def dark(self) -> bool:
        return self.period != "day"


def sky_state(weather: Weather | None, when: datetime) -> Sky:
    phase = moon_phase(when)
    if weather is None or weather.sunrise is None or weather.sunset is None:
        period = "day" if when.hour in DAY_HOURS else "night"
        return Sky(when, period, 0.3, "partly", 0.0, None, moon_arc(when, phase), phase)
    return Sky(
        when=when,
        period=time_of_day(when, weather.sunrise, weather.sunset),
        cloud=weather.cloud_cover / 100,
        kind=condition(weather.code)[1],
        rain_mm=weather.precipitation,
        sun=sun_arc(when, weather.sunrise, weather.sunset),
        moon=moon_arc(when, phase),
        phase=phase,
    )


def dither(level: float, x: int, y: int) -> int:
    """Ordered-dither a 0…1 brightness onto the five tones, for that chunky pixel-art gradient."""
    scaled = max(0.0, min(1.0, level)) * (len(TONES) - 1)
    low = min(int(scaled), len(TONES) - 2)
    return TONES[low + 1] if (scaled - low) * 16 > BAYER[y % 4][x % 4] else TONES[low]


def _sky_level(sky: Sky, y: int) -> float:
    t = y / HORIZON
    if sky.period == "night":  # city glow just above the rooftops so the skyline reads
        return CITY_GLOW * max(0.0, (t - GLOW_START) / (1 - GLOW_START)) ** 1.5
    if sky.period == "day":  # deeper overhead, paler at the horizon, greyer when overcast
        return DAY_TOP + DAY_HAZE * t - OVERCAST_DIM * max(0.0, (sky.cloud - 0.4) / 0.6)
    return 0.05 + 0.8 * t ** 1.8  # twilight: dark overhead, glowing at the horizon


def _paint_sky(art: Image.Image, sky: Sky) -> None:
    data = bytearray(COLS * ROWS)
    for y in range(GROUND):
        level = _sky_level(sky, y)
        row = y * COLS
        for x in range(COLS):
            data[row + x] = dither(level, x, y)
    art.paste(Image.frombytes("L", (COLS, ROWS), bytes(data)))


def _paint_sun(d: ImageDraw.ImageDraw, sky: Sky) -> None:
    if sky.sun is None or sky.cloud > 0.9:
        return
    x, y = arc_point(sky.sun, ARC_LEFT, ARC_RIGHT, HORIZON, PEAK)
    d.ellipse([x - SUN_R, y - SUN_R, x + SUN_R, y + SUN_R], fill=WHITE, outline=BLACK)
    for k in range(8):
        a = math.pi * k / 4
        for r in (SUN_R + 3, SUN_R + 4, SUN_R + 6):
            d.point((round(x + r * math.cos(a)), round(y + r * math.sin(a))), fill=BLACK)


def _paint_moon(art: Image.Image, sky: Sky) -> None:
    if sky.moon is None or not sky.dark:
        return
    cx, cy = arc_point(sky.moon, ARC_LEFT, ARC_RIGHT, HORIZON, PEAK)
    k = math.cos(2 * math.pi * sky.phase)  # 1 new … −1 full
    waxing = sky.phase < 0.5
    for dy in range(-MOON_R - 3, MOON_R + 4):
        for dx in range(-MOON_R - 3, MOON_R + 4):
            x, y, dist = cx + dx, cy + dy, math.hypot(dx, dy)
            if not (0 <= x < COLS and 0 <= y < HORIZON):
                continue
            if dist > MOON_R:
                if dist < MOON_R + 3:  # clear stars out of a faint dithered glow
                    art.putpixel((x, y), DARK if BAYER[y % 4][x % 4] < 4 else BLACK)
                continue
            half = math.sqrt(max(MOON_R ** 2 - dy ** 2, 0))
            lit = dx > k * half if waxing else dx < -k * half
            crater = lit and (dx, dy) in CRATERS
            art.putpixel((x, y), MID if crater else LIGHT if lit and dist > MOON_R - 1 else WHITE if lit else DARK)


def _clouds(sky: Sky) -> list[list[tuple[int, int, int]]]:
    rng = random.Random(sky.when.toordinal())
    drift = (sky.when.hour * 60 + sky.when.minute) * CLOUD_DRIFT
    clouds = []
    for _ in range(int(sky.cloud * MAX_CLOUDS)):  # a few % cover draws nothing
        base = (rng.uniform(0, COLS + 80) + drift) % (COLS + 80) - 40
        y = rng.randrange(CLOUD_TOP, CLOUD_BOTTOM)
        puffs = [(round(base + i * rng.randrange(7, 11)), y - rng.randrange(0, 8), rng.randrange(6, 12))
                 for i in range(rng.randrange(3, 6))]
        clouds.append(puffs)
    return clouds


def _cloud_mask(sky: Sky) -> Image.Image:
    mask = Image.new("L", (COLS, ROWS), 0)
    d = ImageDraw.Draw(mask)
    for puffs in _clouds(sky):
        for x, y, r in puffs:
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return mask


def _cloud_tone(sky: Sky, x: int, y: int, inside) -> int:
    """Day: white puff, dark outline, grey belly. Night: dithered dark puff with a moonlit rim."""
    edge = not all(inside(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    if not sky.dark:
        return DARK if edge else LIGHT if not inside(x, y + 3) else WHITE
    if not inside(x, y - 1):
        return MID if sky.moon is not None or sky.period != "night" else DARK
    return DARK if BAYER[y % 4][x % 4] < 6 else BLACK


def _paint_clouds(art: Image.Image, sky: Sky) -> None:
    mask = _cloud_mask(sky)
    box = mask.getbbox()
    if not box:
        return
    px = mask.load()

    def inside(x: int, y: int) -> bool:
        return 0 <= x < COLS and 0 <= y < ROWS and px[x, y] > 0

    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            if px[x, y]:
                art.putpixel((x, y), _cloud_tone(sky, x, y, inside))


@lru_cache(maxsize=1)
def city() -> tuple[tuple[int, int, int, bool], ...]:
    """(x, width, height, is_tower) buildings across the skyline, the same every day."""
    rng = random.Random(CITY_SEED)
    x, buildings = 0, []
    while x < COLS:
        tower = rng.random() < 0.12
        w = rng.randrange(7, 11) if tower else rng.randrange(10, 25)
        h = rng.randrange(66, 92) if tower else rng.randrange(14, 56)
        buildings.append((x, w, h, tower))
        x += w + rng.randrange(0, 3)
    return tuple(buildings)


def _lit_share(hour: int) -> float:
    if 17 <= hour < 19:
        return 0.3
    if 19 <= hour < 23:
        return 0.42
    if hour >= 23 or hour < 1:
        return 0.2
    if 1 <= hour < 5:
        return 0.05
    return 0.12 if 5 <= hour < 7 else 0.0


def _paint_city(d: ImageDraw.ImageDraw, sky: Sky) -> None:
    share = _lit_share(sky.when.hour) if sky.dark else 0.0
    for x, w, h, tower in city():
        top = GROUND - h
        d.rectangle([x, top, x + w - 1, GROUND - 1], fill=BLACK)
        if tower:
            d.line([(x + w // 2, top - 7), (x + w // 2, top - 1)], fill=BLACK)
        rng = random.Random(hash((x, sky.when.toordinal(), sky.when.hour)))
        for wy in range(top + 3, GROUND - 3, 4):
            for wx in range(x + 2, x + w - 2, 3):
                if rng.random() < share:
                    d.line([(wx, wy), (wx, wy + 1)], fill=LIGHT if rng.random() < 0.7 else WHITE)


def _paint_weather(art: Image.Image, d: ImageDraw.ImageDraw, sky: Sky, frame: int) -> None:
    rng = random.Random(frame * 7919 + sky.when.minute)
    ink = LIGHT if sky.dark else DARK
    if sky.kind in RAIN_DROPS:
        drops = min(MAX_DROPS, RAIN_DROPS[sky.kind] + round(sky.rain_mm * RAIN_PER_MM))
        for _ in range(drops):
            x, y = rng.randrange(COLS), rng.randrange(GROUND)
            for i in (0, 2, 4):  # dotted streak, falling slightly to the left
                d.point((x - i // 3, y + i), fill=ink)
    elif sky.kind == "snow":
        for _ in range(140):
            d.point((rng.randrange(COLS), rng.randrange(GROUND)), fill=WHITE if sky.dark else MID)
    elif sky.kind == "fog":
        for y in range(GROUND - FOG_DEPTH, GROUND):
            density = (y - GROUND + FOG_DEPTH) / FOG_DEPTH * 9
            for x in range(COLS):
                if BAYER[y % 4][x % 4] < density:
                    art.putpixel((x, y), MID if sky.dark else LIGHT)
    if sky.kind == "thunder" and frame % 2 == 0:
        x, y = rng.randrange(60, COLS - 60), 40
        while y < 200:
            nx, ny = x + rng.randrange(-8, 9), y + rng.randrange(10, 22)
            d.line([(x, y), (nx, ny)], fill=WHITE if sky.dark else BLACK)
            x, y = nx, ny


def paint_scene(sky: Sky, frame: int, avoid: tuple[int, int, int, int] | None = None) -> Image.Image:
    """avoid: an art-pixel box (the caption) kept clear of stars."""
    art = Image.new("L", (COLS, ROWS), BLACK)
    _paint_sky(art, sky)
    d = ImageDraw.Draw(art)
    if sky.dark:
        paint_stars(art, frame, keep=1 - 0.9 * sky.cloud,
                    rows=HORIZON if sky.period == "night" else HORIZON // 3, avoid=avoid)
    _paint_moon(art, sky)
    _paint_sun(d, sky)
    _paint_clouds(art, sky)
    _paint_city(d, sky)
    _paint_weather(art, d, sky, frame)
    d.rectangle([0, GROUND, COLS - 1, ROWS - 1], fill=BLACK)
    return art
