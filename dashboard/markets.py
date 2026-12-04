"""Crypto (CoinGecko) and stock (Yahoo via yfinance) quotes with a short price history."""

from __future__ import annotations

import logging
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import requests

from dashboard.config import Asset

COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/markets"
HTTP_TIMEOUT = 20
RETRIES = 3
BACKOFF_SECONDS = 5
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
USER_AGENT = "kindle-dashboard/1.0"
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Quote:
    label: str
    note: str
    price: float | None
    change_pct: float | None
    history: tuple[float, ...]


def placeholder(asset: Asset) -> Quote:
    return Quote(asset.label, asset.note, None, None, ())


def get_json(url: str, params: Mapping[str, str]) -> object:
    for attempt in range(1, RETRIES + 1):
        resp = requests.get(url, params=params, timeout=HTTP_TIMEOUT, headers={"User-Agent": USER_AGENT})
        if resp.status_code not in RETRY_STATUSES or attempt == RETRIES:
            resp.raise_for_status()
            return resp.json()
        time.sleep(BACKOFF_SECONDS * attempt)
    raise RuntimeError("unreachable")


def crypto_quotes(rows: Sequence[Mapping], assets: Sequence[Asset]) -> tuple[Quote, ...]:
    by_id = {row.get("id"): row for row in rows}
    quotes = []
    for asset in assets:
        row = by_id.get(asset.key)
        if not row or row.get("current_price") is None:
            quotes.append(placeholder(asset))
            continue
        history = (row.get("sparkline_in_7d") or {}).get("price") or []
        quotes.append(Quote(
            asset.label, asset.note, float(row["current_price"]),
            row.get("price_change_percentage_24h"),
            tuple(float(p) for p in history if p is not None),
        ))
    return tuple(quotes)


def fetch_crypto(assets: Sequence[Asset]) -> tuple[Quote, ...]:
    if not assets:
        return ()
    rows = get_json(COINGECKO_URL, {
        "vs_currency": "usd", "ids": ",".join(a.key for a in assets),
        "sparkline": "true", "price_change_percentage": "24h",
    })
    if not isinstance(rows, list):
        raise ValueError(f"CoinGecko returned {type(rows).__name__}, expected a list")
    return crypto_quotes(rows, assets)


def _last_and_previous(symbol: str) -> tuple[float, float] | None:
    """Yahoo's own last price and previous close (daily bars sometimes miss a day)."""
    import yfinance as yf  # heavy import, only needed here

    info = yf.Ticker(symbol).fast_info
    last, previous = info["lastPrice"], info["previousClose"]
    return (float(last), float(previous)) if last and previous else None


def _try(symbol: str) -> tuple[float, float] | None:
    try:
        return _last_and_previous(symbol)
    except Exception as exc:  # retried below; a symbol still missing shows "—"
        log.warning("quote for %s failed: %s", symbol, exc)
        return None


def fetch_stocks(assets: Sequence[Asset]) -> tuple[Quote, ...]:
    found: dict[str, tuple[float, float]] = {}
    for attempt in range(1, RETRIES + 1):
        for asset in assets:
            if asset.key not in found and (result := _try(asset.key)):
                found[asset.key] = result
        if len(found) == len(assets) or attempt == RETRIES:
            break
        time.sleep(BACKOFF_SECONDS * attempt)
    quotes = []
    for asset in assets:
        if asset.key not in found:
            quotes.append(placeholder(asset))
            continue
        last, previous = found[asset.key]
        quotes.append(Quote(asset.label, asset.note, last, (last / previous - 1) * 100, ()))
    return tuple(quotes)
