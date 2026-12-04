"""Compose the 758×1024 lockscreen: a scene (Taichung's sky, or a koi pond), a pixel caption, the next hours."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from PIL import Image

from dashboard.draw import BLACK, LIGHT, WHITE, format_pct, format_price, quantize
from dashboard.markets import Quote
from dashboard.pixelfont import draw_text, text_width
from dashboard.pond import paint_pond
from dashboard.scene import COLS, GROUND, ROWS, paint_scene, sky_state
from dashboard.sprites import ICON_W, paint_icon
from dashboard.stars import ART_PIXEL, frame_index
from dashboard.weather import Weather, condition

WIDTH, HEIGHT = 758, 1024
WEEKDAYS = ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日")

MARGIN = 12  # art px
DATE_Y, DATE_SCALE = 112, 3
LINE_Y0, LINE_GAP = 152, 16
SLOT_LABEL_Y = GROUND + 6
SLOT_ICON_Y = GROUND + 23
ICON_GAP = 2


@dataclass(frozen=True)
class Snapshot:
    generated_at: datetime  # local time
    weather: Weather | None
    crypto: tuple[Quote, ...]
    stocks: tuple[Quote, ...]


def _quote_line(q: Quote) -> str | None:
    if q.price is None:
        return None
    arrow = "" if q.change_pct is None else ("▲" if q.change_pct >= 0 else "▼")
    return f"{q.label}  {format_price(q.price)}  {arrow}{format_pct(q.change_pct)}"


def _caption_lines(snap: Snapshot) -> list[str]:
    t, w = snap.generated_at, snap.weather
    lines = [f"{WEEKDAYS[t.weekday()]}  {t:%H:%M}"]
    if w:
        lines.append(f"{w.place} {condition(w.code)[0]} {round(w.temp)}°  {round(w.low)}~{round(w.high)}°")
    lines += [line for q in snap.stocks if (line := _quote_line(q))]
    return lines


def _caption_box(snap: Snapshot) -> tuple[int, int, int, int]:
    t = snap.generated_at
    lines = _caption_lines(snap)
    right = max([text_width(f"{t.month}月{t.day}日", DATE_SCALE), *map(text_width, lines)])
    return MARGIN - 4, DATE_Y - 6, MARGIN + right + 6, LINE_Y0 + len(lines) * LINE_GAP + 2


PAINTERS = {"sky": paint_scene, "pond": paint_pond}


def _caption(art: Image.Image, snap: Snapshot, dark: bool) -> None:
    ink, halo = (WHITE, BLACK) if dark else (BLACK, WHITE)
    t = snap.generated_at
    draw_text(art, (MARGIN, DATE_Y), f"{t.month}月{t.day}日", ink, halo, scale=DATE_SCALE)
    for i, line in enumerate(_caption_lines(snap)):
        draw_text(art, (MARGIN + 1, LINE_Y0 + i * LINE_GAP), line, ink, halo, halo_width=2)


def _forecast(art: Image.Image, w: Weather | None) -> None:
    if not w or not w.hours:
        return
    slot = (COLS - 2 * MARGIN) / len(w.hours)
    for i, hour in enumerate(w.hours):
        cx = round(MARGIN + slot * (i + 0.5))
        draw_text(art, (cx, SLOT_LABEL_Y), f"{hour.time.hour}時", LIGHT, None, align="center")
        temp = f"{round(hour.temp)}°"
        left = cx - (ICON_W + ICON_GAP + text_width(temp)) // 2
        paint_icon(art, (left, SLOT_ICON_Y + 2), condition(hour.code)[1], hour.is_day, WHITE)
        draw_text(art, (left + ICON_W + ICON_GAP, SLOT_ICON_Y), temp, WHITE, None)


def render(snap: Snapshot, frame: float | None = None, scene: str = "sky") -> Image.Image:
    """frame overrides the animation frame (previews); by default it follows the clock."""
    t = snap.generated_at
    sky = sky_state(snap.weather, t)
    art = PAINTERS[scene](sky, frame_index(t) if frame is None else frame, avoid=_caption_box(snap))
    _caption(art, snap, dark=sky.dark or scene == "pond")  # the pond's water is always dark
    _forecast(art, snap.weather)
    full = art.resize((COLS * ART_PIXEL, ROWS * ART_PIXEL), Image.Resampling.NEAREST)
    return quantize(full.crop((0, 0, WIDTH, HEIGHT)))
