"""Fetch everything, render the page, write out/dashboard.png (+ a tiny index.html for phones).

    .venv/bin/python -m dashboard.main            # → out/dashboard.png
    .venv/bin/python -m dashboard.main --out dir
"""

from __future__ import annotations

import argparse
import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import TypeVar

from dashboard.config import Config, load_config
from dashboard.layout import Snapshot, render
from dashboard.markets import fetch_crypto, fetch_stocks, placeholder
from dashboard.weather import fetch_weather

log = logging.getLogger("dashboard")
T = TypeVar("T")

INDEX_HTML = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="refresh" content="900"><title>Kindle dashboard</title>
<body style="margin:0;background:#888"><img src="dashboard.png" style="display:block;margin:auto;max-width:100%">
"""


def _attempt(name: str, fetch: Callable[[], T], fallback: T) -> T:
    try:
        return fetch()
    except Exception:  # one dead source must not blank the whole screen
        log.exception("%s failed; showing placeholders", name)
        return fallback


def collect(config: Config, now: datetime) -> Snapshot:
    return Snapshot(
        generated_at=now,
        weather=_attempt("weather", lambda: fetch_weather(config.place, config.timezone, now), None),
        crypto=_attempt("crypto", lambda: fetch_crypto(config.crypto), tuple(map(placeholder, config.crypto))),
        stocks=_attempt("stocks", lambda: fetch_stocks(config.stocks), tuple(map(placeholder, config.stocks))),
    )


def is_empty(snap: Snapshot) -> bool:
    return snap.weather is None and all(q.price is None for q in (*snap.crypto, *snap.stocks))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--config", type=Path, default=None)
    args = parser.parse_args()
    config = load_config(args.config) if args.config else load_config()
    snap = collect(config, datetime.now(config.timezone))
    if is_empty(snap):
        raise SystemExit("every source failed; keeping the previously published image")
    args.out.mkdir(parents=True, exist_ok=True)
    render(snap, scene=config.scene).save(args.out / "dashboard.png", "PNG", optimize=True)
    (args.out / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    log.info("rendered %s", args.out / "dashboard.png")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
