from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fontTools.ttLib import TTFont

from dashboard.astro import moon_arc, moon_phase, sun_arc, time_of_day
from dashboard.config import load_config
from dashboard.draw import format_pct, format_price
from dashboard.layout import HEIGHT, WEEKDAYS, WIDTH, Snapshot, _caption_box, render
from dashboard.main import INDEX_HTML, collect, is_empty
from dashboard.markets import Quote
from dashboard.pixelfont import FONT_PATH, draw_text, text_width
from dashboard.scene import COLS, GROUND, ROWS, city, dither, paint_scene, sky_state
from dashboard.sprites import ICONS, icon_rows
from dashboard.weather import CONDITIONS, Hour, Weather

TZ = ZoneInfo("Asia/Taipei")
NIGHT = datetime(2026, 12, 4, 21, 30, tzinfo=TZ)
NOON = datetime(2026, 12, 4, 12, 0, tzinfo=TZ)
Q50 = Quote("0050", "", 96.4, -2.82, ())


def _weather(t: datetime, code: int = 0, cloud: int = 10, mm: float = 0.0) -> Weather:
    hours = tuple(Hour(t + timedelta(hours=1 + 3 * i), 20.0, 10, code, i % 2 == 0) for i in range(6))
    return Weather("台中", 24.0, 25.0, code, 6 <= t.hour < 17, 19.0, 29.0, 20, hours, cloud, mm,
                   t.replace(hour=6, minute=25), t.replace(hour=17, minute=9))


def test_price_and_percent_formatting():
    assert [format_price(v) for v in (50638.4, 96.4, 0.01234, None)] == ["50,638", "96.40", "0.01234", "—"]
    assert [format_pct(v) for v in (-2.8225, 123.45, None)] == ["2.82%", "123.5%", "—"]


def test_moon_phase_matches_known_full_and_new_moons():
    assert moon_phase(datetime(2026, 12, 24, 12, tzinfo=TZ)) == pytest.approx(0.5, abs=0.03)
    assert moon_phase(datetime(2026, 12, 9, 20, tzinfo=TZ)) == pytest.approx(0.0, abs=0.03)


def test_full_moon_is_up_at_midnight_and_down_at_noon():
    assert moon_arc(datetime(2026, 12, 24, 0, 0, tzinfo=TZ), 0.5) == pytest.approx(0.5, abs=0.01)
    assert moon_arc(datetime(2026, 12, 24, 12, 0, tzinfo=TZ), 0.5) is None


def test_sun_path_and_time_of_day():
    rise, set_ = NOON.replace(hour=6, minute=25), NOON.replace(hour=17, minute=9)
    assert sun_arc(rise, rise, set_) == 0 and sun_arc(NIGHT, rise, set_) is None
    assert [time_of_day(NOON.replace(hour=h, minute=m), rise, set_) for h, m in ((6, 30), (12, 0), (17, 20), (21, 0))] \
        == ["dawn", "day", "dusk", "night"]


def test_dither_stays_on_the_five_tones():
    assert {dither(v / 10, x, y) for v in range(11) for x in range(4) for y in range(4)} <= {0, 68, 119, 187, 255}
    assert dither(0.0, 1, 1) == 0 and dither(1.0, 1, 1) == 255


def test_skyline_is_stable_and_spans_the_width():
    assert city() == city()
    x, w, *_ = city()[-1]
    assert x + w >= COLS


@pytest.mark.parametrize("hour,code,cloud,mm", [(21, 0, 5, 0), (12, 1, 30, 0), (17, 2, 60, 0),
                                                (20, 63, 95, 3), (7, 45, 70, 0), (3, 95, 90, 8), (12, 71, 80, 1)])
def test_every_kind_of_sky_paints(hour, code, cloud, mm):
    t = NOON.replace(hour=hour)
    art = paint_scene(sky_state(_weather(t, code, cloud, mm), t), frame=3)
    assert art.size == (COLS, ROWS)
    assert art.crop((0, GROUND, COLS, ROWS)).getextrema() == (0, 0)  # ground band stays black
    assert len(set(art.crop((0, 0, COLS, GROUND)).tobytes())) > 1


def test_stars_keep_out_of_the_caption():
    snap = Snapshot(NIGHT, _weather(NIGHT), (), (Q50,))
    box = _caption_box(snap)
    art = paint_scene(sky_state(snap.weather, NIGHT), frame=5, avoid=box)
    assert art.crop(box).getextrema()[1] == 0


def test_page_is_kindle_sized_and_on_the_16_levels():
    for t in (NIGHT, NOON):
        img = render(Snapshot(t, _weather(t), (), (Q50,)))
        assert (img.size, img.mode) == ((WIDTH, HEIGHT), "L")
        assert all(v % 17 == 0 for v in set(img.tobytes()))


def test_page_still_renders_when_every_source_failed():
    assert render(Snapshot(NIGHT, None, (), (Quote("0050", "", None, None, ()),))).size == (WIDTH, HEIGHT)


def test_pixel_text_is_crisp_and_measured():
    from PIL import Image

    art = Image.new("L", (80, 20), 0)
    draw_text(art, (2, 2), "台中 24°", 255, 68)
    assert set(art.tobytes()) <= {0, 68, 255}
    assert text_width("台中", 2) == 2 * text_width("台中")


def test_icons_are_rectangular_and_cover_every_condition():
    assert {kind for _, kind in CONDITIONS.values()} <= set(ICONS)
    for kind in ICONS:
        for rows in (icon_rows(kind, True), icon_rows(kind, False)):
            assert len({len(r) for r in rows}) == 1


def test_pixel_font_covers_every_string_the_page_can_show():
    cfg = load_config()
    fixed = [*WEEKDAYS, *(label for label, _ in CONDITIONS.values()), cfg.place.name,
             *(a.label for a in cfg.stocks), "月日時°~%.▲▼—0123456789"]
    cmap = TTFont(FONT_PATH).getBestCmap()
    assert not {c for c in "".join(fixed) if not c.isspace() and ord(c) not in cmap}


def test_collect_falls_back_to_placeholders(monkeypatch):
    from dashboard import main

    def boom(*_):
        raise ConnectionError("down")

    for name in ("fetch_weather", "fetch_crypto", "fetch_stocks"):
        monkeypatch.setattr(main, name, boom)
    snap = collect(load_config(), NIGHT)
    assert snap.weather is None and is_empty(snap)
    assert [q.label for q in snap.stocks] == ["0050"]
    assert not is_empty(Snapshot(NIGHT, _weather(NIGHT), (), ()))


def test_index_page_points_at_the_image():
    assert 'src="dashboard.png"' in INDEX_HTML
