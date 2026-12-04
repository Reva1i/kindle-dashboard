"""Tiny 1-bit weather icons for the forecast strip, drawn as pixel art ('#' = ink)."""

from __future__ import annotations

from PIL import Image

SUN = (
    "#....#....#",
    "..#.....#..",
    "....###....",
    "#..#####..#",
    "....###....",
    "..#.....#..",
    "#....#....#",
)
MOON = (
    "....####...",
    "..###......",
    ".###.......",
    ".###.......",
    ".###.......",
    "..###......",
    "....####...",
)
CLOUD = (
    "...........",
    "....###....",
    "..#######..",
    ".#########.",
    "###########",
    ".#########.",
    "...........",
)
SUN_CLOUD = (
    "#.#........",
    ".###.......",
    "#####.###..",
    ".#########.",
    "#.########.",
    ".#########.",
    "...........",
)
MOON_CLOUD = (
    "..##.......",
    ".##........",
    ".#...###...",
    ".#.#######.",
    "..########.",
    ".#########.",
    "...........",
)
FOG = (
    "...........",
    "#########..",
    "...........",
    "..#########",
    "...........",
    "#########..",
    "...........",
)
RAIN = (
    "....###....",
    "..#######..",
    ".#########.",
    "...........",
    "..#..#..#..",
    ".#..#..#...",
    "#..#..#....",
)
DRIZZLE = (
    "....###....",
    "..#######..",
    ".#########.",
    "...........",
    "..#.....#..",
    ".....#.....",
    "..#.....#..",
)
SNOW = (
    "....###....",
    "..#######..",
    ".#########.",
    "...........",
    ".#...#...#.",
    "...#...#...",
    ".#...#...#.",
)
THUNDER = (
    "....###....",
    "..#######..",
    ".#########.",
    ".....##....",
    "....##.....",
    "...#####...",
    ".....#.....",
)

ICONS = {
    "clear": (SUN, MOON), "mostly_clear": (SUN_CLOUD, MOON_CLOUD), "partly": (SUN_CLOUD, MOON_CLOUD),
    "cloudy": (CLOUD, CLOUD), "fog": (FOG, FOG), "drizzle": (DRIZZLE, DRIZZLE), "rain": (RAIN, RAIN),
    "snow": (SNOW, SNOW), "thunder": (THUNDER, THUNDER),
}
ICON_W, ICON_H = len(SUN[0]), len(SUN)


def icon_rows(kind: str, is_day: bool) -> tuple[str, ...]:
    day, night = ICONS.get(kind, ICONS["cloudy"])
    return day if is_day else night


def paint_icon(art: Image.Image, xy: tuple[int, int], kind: str, is_day: bool, fill: int) -> None:
    x0, y0 = xy
    for dy, row in enumerate(icon_rows(kind, is_day)):
        for dx, cell in enumerate(row):
            if cell == "#":
                art.putpixel((x0 + dx, y0 + dy), fill)
