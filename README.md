# Kindle dashboard

A 758×1024, 16-level grayscale PNG for a jailbroken Kindle Paperwhite 2 lockscreen:
date, weather (Open-Meteo), crypto (CoinGecko) and stocks (Yahoo via yfinance).

GitHub Actions renders it every 15 minutes and publishes `dashboard.png` on GitHub Pages;
the Kindle pulls it with [kndl-online-screensaver](https://github.com/zpetterd/kndl-online-screensaver).

## Edit the watchlist

Change `config.json` (CoinGecko ids for `crypto`, Yahoo symbols for `stocks`, `note` is the grey
second line) and push. The next run picks it up.

## Run locally

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-dev.txt
    .venv/bin/python -m dashboard.main --out out   # → out/dashboard.png
    .venv/bin/python -m pytest

If a source is down its rows show "—"; if every source is down the run fails and the
previously published image stays up.

Font: Noto Sans TC, SIL Open Font License (`fonts/OFL.txt`).
