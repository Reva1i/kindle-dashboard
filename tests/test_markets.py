import pytest

from dashboard import markets
from dashboard.config import Asset
from dashboard.markets import crypto_quotes, fetch_stocks

BTC = Asset("bitcoin", "BTC", "Bitcoin")
GONE = Asset("nope", "NOPE", "")


def test_crypto_quotes_follow_config_order_and_fill_missing_coins():
    rows = [{"id": "bitcoin", "current_price": 50000, "price_change_percentage_24h": -9.5,
             "sparkline_in_7d": {"price": [1.0, None, 2.0]}}]
    btc, nope = crypto_quotes(rows, [BTC, GONE])
    assert (btc.price, btc.change_pct, btc.history) == (50000.0, -9.5, (1.0, 2.0))
    assert nope.price is None and nope.history == () and nope.label == "NOPE"


def test_stocks_use_yahoo_previous_close_and_retry_only_missing(monkeypatch):
    calls = []

    def fake(symbol):
        calls.append(symbol)
        if symbol == "XLF" and calls.count("XLF") == 1:
            raise ConnectionError("blip")
        return (96.4, 99.2)

    monkeypatch.setattr(markets, "_last_and_previous", fake)
    monkeypatch.setattr(markets.time, "sleep", lambda _: None)
    q50, xlf = fetch_stocks([Asset("0050.TW", "0050", ""), Asset("XLF", "XLF", "")])
    assert calls == ["0050.TW", "XLF", "XLF"]
    assert q50.price == 96.4 and round(q50.change_pct, 2) == -2.82 and xlf.price == 96.4


def test_symbol_that_never_answers_becomes_a_placeholder(monkeypatch):
    monkeypatch.setattr(markets, "_last_and_previous", lambda s: None)
    monkeypatch.setattr(markets.time, "sleep", lambda _: None)
    [q] = fetch_stocks([Asset("NOPE", "NOPE", "")])
    assert q.price is None and q.label == "NOPE"


def test_get_json_retries_rate_limits(monkeypatch):
    class Resp:
        def __init__(self, code):
            self.status_code = code

        def raise_for_status(self):
            pass

        def json(self):
            return {"ok": True}

    codes = iter([429, 200])
    monkeypatch.setattr(markets.requests, "get", lambda *a, **k: Resp(next(codes)))
    monkeypatch.setattr(markets.time, "sleep", lambda _: None)
    assert markets.get_json("https://x", {}) == {"ok": True}
