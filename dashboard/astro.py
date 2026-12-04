"""Moon phase and rough sun/moon paths: good enough for a picture of the sky, not for navigation."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

SYNODIC_DAYS = 29.530588853
NEW_MOON_REF = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
MOON_UP_HOURS = 6.2  # hours either side of transit that the moon is above the horizon
TWILIGHT = timedelta(minutes=40)


def moon_phase(t: datetime) -> float:
    """0 new · 0.25 first quarter · 0.5 full · 0.75 last quarter."""
    days = (t - NEW_MOON_REF).total_seconds() / 86400
    return (days / SYNODIC_DAYS) % 1.0


def moon_arc(t_local: datetime, phase: float) -> float | None:
    """Where the moon is on its arc today: 0 rising in the east … 1 setting in the west, None if down.

    The moon crosses the meridian about phase × 24 h after noon (new at noon, full at midnight).
    """
    transit = (12 + phase * 24) % 24
    hour = t_local.hour + t_local.minute / 60
    from_transit = (hour - transit + 12) % 24 - 12
    if abs(from_transit) > MOON_UP_HOURS:
        return None
    return (from_transit + MOON_UP_HOURS) / (2 * MOON_UP_HOURS)


def sun_arc(t: datetime, sunrise: datetime, sunset: datetime) -> float | None:
    """0 at sunrise … 1 at sunset; None while the sun is down."""
    if not sunrise <= t <= sunset:
        return None
    return (t - sunrise) / (sunset - sunrise)


def time_of_day(t: datetime, sunrise: datetime, sunset: datetime) -> str:
    if abs(t - sunrise) <= TWILIGHT:
        return "dawn"
    if abs(t - sunset) <= TWILIGHT:
        return "dusk"
    return "day" if sunrise < t < sunset else "night"


def arc_point(f: float, left: float, right: float, horizon: float, peak: float) -> tuple[int, int]:
    """Position on a half-sine arc from the east (left) horizon to the west (right) horizon."""
    return round(left + f * (right - left)), round(horizon - math.sin(math.pi * f) * (horizon - peak))
