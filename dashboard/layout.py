"""Compose the 758×1024 dashboard page: starry banner with date + weather, two quote tables, hourly forecast."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from PIL import Image, ImageDraw, ImageOps

from dashboard.draw import (
    BLACK, BOLD, DARK, LIGHT, MID, PALE, WHITE, change_pill, fit_text, font, format_price, quantize, sparkline,
)
from dashboard.icons import weather_icon
from dashboard.markets import Quote
from dashboard.stars import frame_index, sky_image
from dashboard.weather import Hour, Weather, condition

WIDTH, HEIGHT = 758, 1024
MARGIN = 36
RIGHT = WIDTH - MARGIN
WEEKDAYS = ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日")

BANNER_H = 260
BANNER_DATE_BASE = 196
BANNER_SUB_BASE = 236
HALO = 4  # black outline that clears stars from behind text
NOW_ICON = 72
NOW_ICON_TOP = 136
NOW_ICON_GAP = 8

SECTION_TITLE_BASE = 34
SECTION_HEAD_H = 44
SECTION_GAP = 6
ROW_H = 54
LABEL_BASE = 26
NOTE_BASE = 47
NOTE_MAX_W = 220
PRICE_BASE = 37
PRICE_RIGHT = 396
PILL_X, PILL_SIZE = 414, (136, 32)
SPARK_X, SPARK_SIZE = 574, (148, 38)

HOURLY_TIME_BASE = 36
HOURLY_ICON = 38
HOURLY_ICON_TOP = 46
HOURLY_TEMP_BASE = 76
HOURLY_RAIN_BASE = 102


@dataclass(frozen=True)
class Snapshot:
    generated_at: datetime  # local time
    weather: Weather | None
    crypto: tuple[Quote, ...]
    stocks: tuple[Quote, ...]


def _rule(d: ImageDraw.ImageDraw, y: int, fill: int = BLACK, width: int = 2) -> None:
    d.line([(MARGIN, y), (RIGHT, y)], fill=fill, width=width)


def _say(d: ImageDraw.ImageDraw, xy: tuple[float, float], text: str, size: int, fill: int,
         anchor: str, weight: int = 400) -> None:
    d.text(xy, text, font=font(size, weight), fill=fill, anchor=anchor, stroke_width=HALO, stroke_fill=BLACK)


def _now_weather(img: Image.Image, d: ImageDraw.ImageDraw, w: Weather) -> None:
    label, kind = condition(w.code)
    temp = f"{round(w.temp)}°"
    _say(d, (RIGHT, BANNER_DATE_BASE), temp, 60, WHITE, "rs", BOLD)
    icon_x = int(RIGHT - font(60, BOLD).getlength(temp) - NOW_ICON_GAP - NOW_ICON)
    img.paste(ImageOps.invert(weather_icon(kind, w.is_day, NOW_ICON)), (icon_x, NOW_ICON_TOP))
    line = f"{w.place} {label}　{round(w.low)}–{round(w.high)}°　降雨 {w.rain_pct}%"
    _say(d, (RIGHT, BANNER_SUB_BASE), line, 21, LIGHT, "rs")


def _banner(img: Image.Image, d: ImageDraw.ImageDraw, snap: Snapshot, frame: int | None) -> int:
    t = snap.generated_at
    img.paste(sky_image(WIDTH, BANNER_H, frame_index(t) if frame is None else frame), (0, 0))
    date = f"{t.month}月{t.day}日"
    _say(d, (MARGIN, BANNER_DATE_BASE), date, 60, WHITE, "ls", BOLD)
    _say(d, (MARGIN + font(60, BOLD).getlength(date) + 12, BANNER_DATE_BASE), WEEKDAYS[t.weekday()],
         26, LIGHT, "ls")
    _say(d, (MARGIN, BANNER_SUB_BASE), f"{t:%H:%M} 更新", 21, LIGHT, "ls")
    if snap.weather:
        _now_weather(img, d, snap.weather)
    return BANNER_H


def _row(img: Image.Image, d: ImageDraw.ImageDraw, top: int, q: Quote) -> None:
    d.text((MARGIN, top + LABEL_BASE), q.label, font=font(28, BOLD), fill=BLACK, anchor="ls")
    if q.note:
        note_font = font(16)
        d.text((MARGIN, top + NOTE_BASE), fit_text(q.note, note_font, NOTE_MAX_W), font=note_font,
               fill=MID, anchor="ls")
    d.text((PRICE_RIGHT, top + PRICE_BASE), format_price(q.price), font=font(30, BOLD),
           fill=BLACK if q.price is not None else LIGHT, anchor="rs")
    img.paste(change_pill(q.change_pct, PILL_SIZE), (PILL_X, top + (ROW_H - PILL_SIZE[1]) // 2))
    spark = sparkline(q.history, SPARK_SIZE)
    if spark:
        img.paste(spark, (SPARK_X, top + (ROW_H - SPARK_SIZE[1]) // 2))


def _section(img: Image.Image, d: ImageDraw.ImageDraw, top: int, title: str,
             hints: tuple[str, str], quotes: Sequence[Quote]) -> int:
    base = top + SECTION_TITLE_BASE
    d.text((MARGIN, base), title, font=font(22, BOLD), fill=DARK, anchor="ls")
    hint_font = font(16)
    d.text((PILL_X + PILL_SIZE[0] // 2, base), hints[0], font=hint_font, fill=MID, anchor="ms")
    d.text((SPARK_X + SPARK_SIZE[0] // 2, base), hints[1], font=hint_font, fill=MID, anchor="ms")
    y = top + SECTION_HEAD_H
    for i, quote in enumerate(quotes):
        if i:
            _rule(d, y, fill=PALE, width=1)
        _row(img, d, y, quote)
        y += ROW_H
    return y + SECTION_GAP


def _hourly(img: Image.Image, d: ImageDraw.ImageDraw, top: int, w: Weather | None) -> None:
    _rule(d, top, width=3)
    if not w or not w.hours:
        return
    slot = (RIGHT - MARGIN) / len(w.hours)
    for i, hour in enumerate(w.hours):
        _hour_slot(img, d, int(MARGIN + slot * (i + 0.5)), top, hour)


def _hour_slot(img: Image.Image, d: ImageDraw.ImageDraw, cx: int, top: int, h: Hour) -> None:
    d.text((cx, top + HOURLY_TIME_BASE), f"{h.time.hour}時", font=font(18), fill=MID, anchor="ms")
    temp = f"{round(h.temp)}°"
    temp_font = font(26, BOLD)
    group = HOURLY_ICON + 4 + temp_font.getlength(temp)
    left = int(cx - group / 2)
    img.paste(weather_icon(condition(h.code)[1], h.is_day, HOURLY_ICON), (left, top + HOURLY_ICON_TOP))
    d.text((left + HOURLY_ICON + 4, top + HOURLY_TEMP_BASE), temp, font=temp_font, fill=BLACK, anchor="ls")
    d.text((cx, top + HOURLY_RAIN_BASE), f"降雨 {h.rain_pct}%", font=font(16),
           fill=DARK if h.rain_pct >= 30 else MID, anchor="ms")


def render(snap: Snapshot, frame: int | None = None) -> Image.Image:
    """frame overrides the sky frame (previews); by default it follows the clock."""
    img = Image.new("L", (WIDTH, HEIGHT), WHITE)
    d = ImageDraw.Draw(img)
    y = _banner(img, d, snap, frame)
    y = _section(img, d, y, "加密貨幣", ("24 小時", "7 天"), snap.crypto)
    y = _section(img, d, y, "股市", ("日漲跌", "1 個月"), snap.stocks)
    _hourly(img, d, y, snap.weather)
    return quantize(img)
