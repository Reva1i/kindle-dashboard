"""Compose the 758×1024 dashboard page: date + weather, two quote tables, hourly forecast."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from PIL import Image, ImageDraw

from dashboard.draw import (
    BLACK, BOLD, DARK, LIGHT, MID, PALE, WHITE, change_pill, fit_text, font, format_price, quantize, sparkline,
)
from dashboard.icons import weather_icon
from dashboard.markets import Quote
from dashboard.weather import Hour, Weather, condition

WIDTH, HEIGHT = 758, 1024
MARGIN = 36
RIGHT = WIDTH - MARGIN
WEEKDAYS = ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日")

HEADER_DATE_BASE = 98
HEADER_SUB_BASE = 140
HEADER_RULE_Y = 176
NOW_ICON = 78
NOW_ICON_TOP = 28
NOW_ICON_GAP = 10

SECTION_TITLE_BASE = 40
SECTION_HEAD_H = 52
SECTION_GAP = 14
ROW_H = 58
LABEL_BASE = 27
NOTE_BASE = 49
NOTE_MAX_W = 220
PRICE_BASE = 39
PRICE_RIGHT = 396
PILL_X, PILL_SIZE = 414, (136, 34)
SPARK_X, SPARK_SIZE = 574, (148, 40)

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


def _now_weather(img: Image.Image, d: ImageDraw.ImageDraw, w: Weather) -> None:
    label, kind = condition(w.code)
    temp = f"{round(w.temp)}°"
    temp_font = font(64, BOLD)
    d.text((RIGHT, HEADER_DATE_BASE), temp, font=temp_font, fill=BLACK, anchor="rs")
    icon_x = int(RIGHT - temp_font.getlength(temp) - NOW_ICON_GAP - NOW_ICON)
    img.paste(weather_icon(kind, w.is_day, NOW_ICON), (icon_x, NOW_ICON_TOP))
    line = f"{w.place} {label}　{round(w.low)}–{round(w.high)}°　降雨 {w.rain_pct}%"
    d.text((RIGHT, HEADER_SUB_BASE), line, font=font(22), fill=DARK, anchor="rs")


def _header(img: Image.Image, d: ImageDraw.ImageDraw, snap: Snapshot) -> int:
    t = snap.generated_at
    date = f"{t.month}月{t.day}日"
    date_font = font(64, BOLD)
    d.text((MARGIN, HEADER_DATE_BASE), date, font=date_font, fill=BLACK, anchor="ls")
    d.text((MARGIN + date_font.getlength(date) + 12, HEADER_DATE_BASE), WEEKDAYS[t.weekday()],
           font=font(28), fill=DARK, anchor="ls")
    d.text((MARGIN, HEADER_SUB_BASE), f"{t:%H:%M} 更新", font=font(22), fill=MID, anchor="ls")
    if snap.weather:
        _now_weather(img, d, snap.weather)
    _rule(d, HEADER_RULE_Y, width=3)
    return HEADER_RULE_Y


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


def render(snap: Snapshot) -> Image.Image:
    img = Image.new("L", (WIDTH, HEIGHT), WHITE)
    d = ImageDraw.Draw(img)
    y = _header(img, d, snap)
    y = _section(img, d, y, "加密貨幣", ("24 小時", "7 天"), snap.crypto)
    y = _section(img, d, y, "股市", ("日漲跌", "1 個月"), snap.stocks)
    _hourly(img, d, y, snap.weather)
    return quantize(img)
