"""Crypto (CoinGecko) and stock (Yahoo via yfinance) quotes with a short price history."""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import requests

from dashboard.config import Asset

COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/markets"
STOCK_PERIOD = "1mo"
HTTP_TIMEOUT = 20
RETRIES = 3
BACKOFF_SECONDS = 5
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
USER_AGENT = "kindle-dashboard/1.0"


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


def quote_from_closes(asset: Asset, closes: Sequence[float]) -> Quote:
    if not closes:
        return placeholder(asset)
    last = closes[-1]
    change = (last / closes[-2] - 1) * 100 if len(closes) > 1 and closes[-2] else None
    return Quote(asset.label, asset.note, last, change, tuple(closes))


def closes_for(frame, symbol: str) -> list[float]:
    """Daily closes for one symbol out of a yfinance multi-ticker frame (gaps dropped)."""
    try:
        series = frame[symbol]["Close"].dropna()
    except KeyError:
        return []
    return [float(v) for v in series]


def _download_closes(symbols: Sequence[str]) -> dict[str, list[float]]:
    import yfinance as yf  # heavy import, only needed here

    frame = yf.download(
        list(symbols), period=STOCK_PERIOD, interval="1d", group_by="ticker",
        auto_adjust=False, progress=False, threads=False,
    )
    return {s: closes_for(frame, s) for s in symbols}


def fetch_stocks(assets: Sequence[Asset]) -> tuple[Quote, ...]:
    """Yahoo drops a symbol now and then; retry only the missing ones after a pause."""
    if not assets:
        return ()
    closes = _download_closes([a.key for a in assets])
    for attempt in range(1, RETRIES):
        missing = [s for s, c in closes.items() if not c]
        if not missing:
            break
        time.sleep(BACKOFF_SECONDS * attempt)
        closes = {**closes, **_download_closes(missing)}
    return tuple(quote_from_closes(a, closes.get(a.key, [])) for a in assets)
