from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fontTools.ttLib import TTFont

from dashboard.config import load_config
from dashboard.draw import FONT_PATH, fit_text, font, format_pct, format_price
from dashboard.icons import KINDS, weather_icon
from dashboard.layout import HEIGHT, WEEKDAYS, WIDTH, Snapshot, render
from dashboard.main import INDEX_HTML, collect, is_empty
from dashboard.markets import Quote
from dashboard.weather import CONDITIONS, Hour, Weather

TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 12, 4, 16, 45, tzinfo=TZ)
HOURS = tuple(Hour(NOW.replace(hour=17 + i), 20.0, 30, 2, i < 1) for i in range(6))
WEATHER = Weather("台中", 26.8, 28.2, 0, True, 19.0, 29.7, 2, HOURS)
UP = Quote("BTC", "Bitcoin", 50638.0, 3.2, (1.0, 3.0, 2.0))
DOWN = Quote("S&P 500", "美股 指數", 7406.0, -0.5, (2.0, 1.0))
BLANK = Quote("XLF", "", None, None, ())


def test_price_and_percent_formatting():
    assert [format_price(v) for v in (50638.4, 872.061, 0.01234, None)] == ["50,638", "872.06", "0.01234", "—"]
    assert [format_pct(v) for v in (-9.624, 123.45, None)] == ["9.62%", "123.5%", "—"]


def test_long_notes_are_cut_with_an_ellipsis():
    face = font(16)
    assert fit_text("short", face, 200) == "short"
    cut = fit_text("很長" * 40, face, 100)
    assert cut.endswith("…") and face.getlength(cut) <= 100


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("is_day", [True, False])
def test_every_icon_draws_something(kind, is_day):
    icon = weather_icon(kind, is_day, 40)
    assert icon.size == (40, 40) and min(icon.getextrema()) < 60


def test_page_is_kindle_sized_16_level_grayscale():
    img = render(Snapshot(NOW, WEATHER, (UP, BLANK), (DOWN,)))
    assert (img.size, img.mode) == ((WIDTH, HEIGHT), "L")
    assert all(v % 17 == 0 for v in set(img.tobytes()))


def test_page_still_renders_when_every_source_failed():
    img = render(Snapshot(NOW, None, (BLANK,), (BLANK,)))
    assert img.size == (WIDTH, HEIGHT)


def test_font_covers_every_string_the_page_can_show():
    cfg = load_config()
    names = [cfg.place.name, *(a.label + a.note for a in (*cfg.crypto, *cfg.stocks))]
    fixed = [*WEEKDAYS, *(label for label, _ in CONDITIONS.values()),
             "月日更新時降雨加密貨幣股市小時天日漲跌個月—…°–%,.0123456789"]
    cmap = TTFont(FONT_PATH).getBestCmap()
    missing = {c for c in "".join(names + fixed) if not c.isspace() and ord(c) not in cmap}
    assert not missing


def test_collect_falls_back_to_placeholders(monkeypatch):
    from dashboard import main

    def boom(*_):
        raise ConnectionError("down")

    for name in ("fetch_weather", "fetch_crypto", "fetch_stocks"):
        monkeypatch.setattr(main, name, boom)
    snap = collect(load_config(), NOW)
    assert snap.weather is None and is_empty(snap)
    assert [q.label for q in snap.crypto][:2] == ["BTC", "ETH"]
    assert not is_empty(Snapshot(NOW, WEATHER, (), ()))


def test_index_page_points_at_the_image():
    assert 'src="dashboard.png"' in INDEX_HTML
