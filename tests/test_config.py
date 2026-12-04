import json

import pytest

from dashboard.config import load_config


def test_bundled_config_loads():
    cfg = load_config()
    assert cfg.timezone.key == "Asia/Taipei"
    assert cfg.place.name == "台中"
    assert [a.key for a in cfg.stocks][:2] == ["0050.TW", "^GSPC"]


def test_entry_without_label_is_rejected(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"timezone": "UTC", "weather": {"place": "x", "latitude": 0, "longitude": 0},
                                "crypto": [{"id": "bitcoin"}]}))
    with pytest.raises(ValueError, match="label"):
        load_config(path)


def test_missing_weather_is_rejected(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"timezone": "UTC"}))
    with pytest.raises(ValueError, match="weather"):
        load_config(path)
