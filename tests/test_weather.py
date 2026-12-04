from datetime import datetime
from zoneinfo import ZoneInfo

from dashboard.weather import condition, parse_weather

TZ = ZoneInfo("Asia/Taipei")
HOURS = [f"2026-12-04T{h:02d}:00" for h in range(24)] + [f"2026-12-05T{h:02d}:00" for h in range(24)]
PAYLOAD = {
    "current": {"temperature_2m": 26.8, "apparent_temperature": 28.2, "weather_code": 0, "is_day": 1},
    "daily": {"temperature_2m_min": [19.0], "temperature_2m_max": [29.7], "precipitation_probability_max": [None]},
    "hourly": {
        "time": HOURS, "temperature_2m": [20.0 + i % 5 for i in range(48)],
        "precipitation_probability": [10] * 48, "weather_code": [61] * 48, "is_day": [1] * 48,
    },
}


def test_codes_map_to_label_and_icon():
    assert condition(0) == ("晴", "clear")
    assert condition(95) == ("雷雨", "thunder")
    assert condition(12345) == ("—", "cloudy")


def test_parse_weather_takes_every_third_future_hour():
    w = parse_weather(PAYLOAD, "台中", datetime(2026, 12, 4, 16, 45, tzinfo=TZ))
    assert (w.temp, w.low, w.high, w.rain_pct) == (26.8, 19.0, 29.7, 0)
    assert [h.time.hour for h in w.hours] == [17, 20, 23, 2, 5, 8]
    assert w.hours[0].time.tzinfo is TZ
