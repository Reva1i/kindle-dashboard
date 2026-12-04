# Kindle dashboard

A 758×1024, 16-level grayscale pixel-art lockscreen for a jailbroken Kindle Paperwhite 2:
Taichung's sky right now (time of day, sun/moon position and moon phase, clouds, rain, fog from
Open-Meteo), a pixel skyline, the date in a pixel font, the next hours, and one line for 0050.
Or, with `"scene": "pond"` in `config.json`, a koi pond seen from above: lotus leaves and a lotus,
four koi that swim a day-long loop, glints and ripples (rain ripples when it rains), darker at night.

GitHub Actions renders it every 15 minutes and publishes `dashboard.png` on GitHub Pages;
the Kindle pulls it with [kndl-online-screensaver](https://github.com/zpetterd/kndl-online-screensaver).

## Edit the watchlist

Change `config.json` (`scene`: `sky` or `pond`; CoinGecko ids for `crypto`, Yahoo symbols for
`stocks`, `note` is the grey second line) and push. The next run picks it up.

## Run locally

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-dev.txt
    .venv/bin/python -m dashboard.main --out out   # → out/dashboard.png
    .venv/bin/python -m pytest

If a source is down its rows show "—"; if every source is down the run fails and the
previously published image stays up.

Fonts: Cubic 11 pixel font (`fonts/Cubic_11-LICENSE.txt`); Noto Sans TC, SIL OFL (`fonts/OFL.txt`).
