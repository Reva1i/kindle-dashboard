import pandas as pd
import pytest

from dashboard import markets
from dashboard.config import Asset
from dashboard.markets import closes_for, crypto_quotes, fetch_stocks, quote_from_closes

BTC = Asset("bitcoin", "BTC", "Bitcoin")
GONE = Asset("nope", "NOPE", "")


def test_crypto_quotes_follow_config_order_and_fill_missing_coins():
    rows = [{"id": "bitcoin", "current_price": 50000, "price_change_percentage_24h": -9.5,
             "sparkline_in_7d": {"price": [1.0, None, 2.0]}}]
    btc, nope = crypto_quotes(rows, [BTC, GONE])
    assert (btc.price, btc.change_pct, btc.history) == (50000.0, -9.5, (1.0, 2.0))
    assert nope.price is None and nope.history == () and nope.label == "NOPE"


def test_quote_from_closes_computes_day_change():
    q = quote_from_closes(BTC, [100.0, 110.0])
    assert q.price == 110.0 and q.change_pct == pytest.approx(10.0)
    assert quote_from_closes(BTC, [5.0]).change_pct is None
    assert quote_from_closes(BTC, []).price is None


def test_closes_for_reads_one_symbol_and_drops_gaps():
    cols = pd.MultiIndex.from_product([["0050.TW", "XLF"], ["Close"]])
    frame = pd.DataFrame([[1.0, None], [2.0, 3.0]], columns=cols)
    assert closes_for(frame, "0050.TW") == [1.0, 2.0]
    assert closes_for(frame, "XLF") == [3.0]
    assert closes_for(frame, "SPCX") == []


def test_fetch_stocks_retries_only_symbols_yahoo_dropped(monkeypatch):
    calls = []

    def fake_download(symbols):
        calls.append(list(symbols))
        return {s: ([] if s == "XLF" and len(calls) == 1 else [1.0, 2.0]) for s in symbols}

    monkeypatch.setattr(markets, "_download_closes", fake_download)
    monkeypatch.setattr(markets.time, "sleep", lambda _: None)
    quotes = fetch_stocks([Asset("ANT", "ANT", ""), Asset("XLF", "XLF", "")])
    assert calls == [["ANT", "XLF"], ["XLF"]]
    assert all(q.price == 2.0 for q in quotes)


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
