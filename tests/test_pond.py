import json
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from dashboard.config import load_config
from dashboard.layout import Snapshot, render
from dashboard.pond import GROUND, paint_pond
from dashboard.scene import COLS, ROWS, sky_state
from dashboard.stars import LOOP_FRAMES

TPE = ZoneInfo("Asia/Taipei")
AFTERNOON = sky_state(None, datetime(2026, 12, 4, 14, tzinfo=TPE))


def _pixels(frame: float) -> np.ndarray:
    return np.asarray(paint_pond(AFTERNOON, frame))


def test_pond_fills_the_art_canvas_above_a_black_band():
    px = _pixels(3)
    assert px.shape == (ROWS, COLS)
    assert (px[GROUND:] == 0).all() and px[:GROUND].std() > 20


def test_loop_is_seamless_and_the_koi_move():
    assert (_pixels(0) == _pixels(LOOP_FRAMES)).all()
    assert (_pixels(0) != _pixels(1)).sum() > 200


def test_same_frame_renders_identically():
    assert (_pixels(7) == _pixels(7)).all()


def test_pond_lockscreen_has_white_caption_on_dark_water_and_16_levels():
    snap = Snapshot(datetime(2026, 12, 4, 14, 10, tzinfo=TPE), None, (), ())
    img = render(snap, frame=5, scene="pond")
    assert img.size == (758, 1024)
    assert set(np.unique(np.asarray(img))) <= {round(v / 17) * 17 for v in range(256)}
    date_area = np.asarray(img)[336:420, 36:300]
    assert (date_area == 255).sum() > 500  # white date digits


def _config(tmp_path, **extra):
    raw = {"timezone": "Asia/Taipei", "weather": {"place": "台中", "latitude": 24.1, "longitude": 120.7}, **extra}
    path = tmp_path / "config.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def test_scene_defaults_to_sky_and_rejects_unknown_names(tmp_path):
    assert load_config(_config(tmp_path)).scene == "sky"
    assert load_config(_config(tmp_path, scene="pond")).scene == "pond"
    with pytest.raises(ValueError, match="scene"):
        load_config(_config(tmp_path, scene="ocean"))
