"""Watchlist and place, read from config.json and validated up front."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config.json"


@dataclass(frozen=True)
class Place:
    name: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Asset:
    key: str  # CoinGecko id or Yahoo symbol
    label: str
    note: str


@dataclass(frozen=True)
class Config:
    timezone: ZoneInfo
    place: Place
    crypto: tuple[Asset, ...]
    stocks: tuple[Asset, ...]


def _assets(rows: list[dict], key_field: str) -> tuple[Asset, ...]:
    assets = []
    for row in rows:
        if not row.get(key_field) or not row.get("label"):
            raise ValueError(f"config: every entry needs '{key_field}' and 'label': {row}")
        assets.append(Asset(str(row[key_field]), str(row["label"]), str(row.get("note", ""))))
    return tuple(assets)


def load_config(path: Path = DEFAULT_PATH) -> Config:
    raw = json.loads(path.read_text(encoding="utf-8"))
    try:
        weather = raw["weather"]
        place = Place(str(weather["place"]), float(weather["latitude"]), float(weather["longitude"]))
        return Config(
            timezone=ZoneInfo(raw["timezone"]),
            place=place,
            crypto=_assets(raw.get("crypto", []), "id"),
            stocks=_assets(raw.get("stocks", []), "symbol"),
        )
    except (KeyError, TypeError) as exc:
        raise ValueError(f"config: missing or malformed field {exc}") from exc
