"""Current weather + the next hours from Open-Meteo, with WMO codes mapped to 繁中 labels."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from dashboard.config import Place
from dashboard.markets import get_json

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
HOUR_STEP = 3
HOUR_SLOTS = 6

# WMO weather code → (label, icon kind)
CONDITIONS: Mapping[int, tuple[str, str]] = {
    0: ("晴", "clear"), 1: ("晴時多雲", "mostly_clear"), 2: ("多雲", "partly"), 3: ("陰", "cloudy"),
    45: ("霧", "fog"), 48: ("霧", "fog"),
    51: ("毛毛雨", "drizzle"), 53: ("毛毛雨", "drizzle"), 55: ("毛毛雨", "drizzle"),
    56: ("凍毛雨", "drizzle"), 57: ("凍毛雨", "drizzle"),
    61: ("小雨", "rain"), 63: ("中雨", "rain"), 65: ("大雨", "rain"), 66: ("凍雨", "rain"), 67: ("凍雨", "rain"),
    71: ("小雪", "snow"), 73: ("中雪", "snow"), 75: ("大雪", "snow"), 77: ("雪粒", "snow"),
    80: ("陣雨", "rain"), 81: ("強陣雨", "rain"), 82: ("豪大雨", "rain"), 85: ("陣雪", "snow"), 86: ("陣雪", "snow"),
    95: ("雷雨", "thunder"), 96: ("雷雨冰雹", "thunder"), 99: ("雷雨冰雹", "thunder"),
}
UNKNOWN_CONDITION = ("—", "cloudy")


@dataclass(frozen=True)
class Hour:
    time: datetime
    temp: float
    rain_pct: int
    code: int
    is_day: bool


@dataclass(frozen=True)
class Weather:
    place: str
    temp: float
    feels_like: float
    code: int
    is_day: bool
    low: float
    high: float
    rain_pct: int
    hours: tuple[Hour, ...]
    cloud_cover: int = 0  # %
    precipitation: float = 0.0  # mm in the last hour
    sunrise: datetime | None = None
    sunset: datetime | None = None


def condition(code: int) -> tuple[str, str]:
    return CONDITIONS.get(code, UNKNOWN_CONDITION)


def upcoming_hours(hourly: Mapping[str, list], now: datetime) -> tuple[Hour, ...]:
    tz = now.tzinfo
    rows = [
        Hour(datetime.fromisoformat(t).replace(tzinfo=tz), float(temp), int(rain or 0), int(code), bool(day))
        for t, temp, rain, code, day in zip(
            hourly["time"], hourly["temperature_2m"], hourly["precipitation_probability"],
            hourly["weather_code"], hourly["is_day"],
        )
        if temp is not None and code is not None
    ]
    future = [h for h in rows if h.time > now]
    return tuple(future[::HOUR_STEP][:HOUR_SLOTS])


def _local(stamp: str | None, now: datetime) -> datetime | None:
    return datetime.fromisoformat(stamp).replace(tzinfo=now.tzinfo) if stamp else None


def parse_weather(payload: Mapping, place: str, now: datetime) -> Weather:
    current, daily = payload["current"], payload["daily"]
    return Weather(
        place=place,
        temp=float(current["temperature_2m"]),
        feels_like=float(current["apparent_temperature"]),
        code=int(current["weather_code"]),
        is_day=bool(current["is_day"]),
        low=float(daily["temperature_2m_min"][0]),
        high=float(daily["temperature_2m_max"][0]),
        rain_pct=int(daily["precipitation_probability_max"][0] or 0),
        hours=upcoming_hours(payload["hourly"], now),
        cloud_cover=int(current.get("cloud_cover") or 0),
        precipitation=float(current.get("precipitation") or 0.0),
        sunrise=_local((daily.get("sunrise") or [None])[0], now),
        sunset=_local((daily.get("sunset") or [None])[0], now),
    )


def fetch_weather(place: Place, tz: ZoneInfo, now: datetime) -> Weather:
    payload = get_json(OPEN_METEO_URL, {
        "latitude": str(place.latitude), "longitude": str(place.longitude), "timezone": tz.key,
        "current": "temperature_2m,apparent_temperature,weather_code,is_day,cloud_cover,precipitation",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset",
        "hourly": "temperature_2m,precipitation_probability,weather_code,is_day",
        "forecast_days": "2",
    })
    if not isinstance(payload, Mapping):
        raise ValueError("Open-Meteo returned an unexpected payload")
    return parse_weather(payload, place.name, now.astimezone(tz))
