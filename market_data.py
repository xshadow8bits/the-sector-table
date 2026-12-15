"""Daily closing prices from Yahoo Finance's public chart feed.

Warning: Yahoo's terms allow personal use only. Before the account earns money,
move to a data provider whose licence allows public display. Only fetch_series()
needs to change for that.
"""
import datetime as dt
import json
import time
import urllib.request

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{t}?range={r}&interval=1d"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; sector-table-bot/1.0)"}


class DataError(Exception):
    """Raised when prices are missing or look wrong. The run then posts nothing."""


def fetch_series(ticker, rng="2y", tries=3):
    """Return [(date, close), ...] oldest first. Price only, not dividend-adjusted."""
    last_err = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(URL.format(t=ticker, r=rng), headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.load(resp)
            result = payload["chart"]["result"][0]
            stamps = result["timestamp"]
            closes = result["indicators"]["quote"][0]["close"]
            series = [(dt.datetime.utcfromtimestamp(s).date(), round(c, 4))
                      for s, c in zip(stamps, closes) if c is not None]
            gaps = [(b[0] - a[0]).days for a, b in zip(series[-30:], series[-29:])]
            if gaps and max(gaps) > 7:
                raise DataError(f"{ticker}: prices are not daily (gap of {max(gaps)} days)")
            if len(series) < 30:
                raise DataError(f"{ticker}: only {len(series)} prices returned")
            return series
        except Exception as e:  # network error, bad JSON, missing fields
            last_err = e
            time.sleep(2 * (attempt + 1))
    raise DataError(f"{ticker}: could not get prices ({last_err})")


# Month-by-month history needs decades of daily prices. Do not use range "max":
# Yahoo then returns about one price every 3 months, not daily prices.
LONG_HISTORY = {"^GSPC"}


def fetch_all(tickers, optional=()):
    """Prices for every ticker, 8 at a time. A ticker in `optional` that fails is skipped;
    any other failure stops the run."""
    from concurrent.futures import ThreadPoolExecutor

    def get(t):
        try:
            return t, fetch_series(t, "40y" if t in LONG_HISTORY else "2y"), None
        except DataError as e:
            return t, None, e

    out = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for t, s, err in pool.map(get, list(dict.fromkeys(tickers))):
            if s is not None:
                out[t] = s
            elif t not in optional:
                raise err
    return out


def close_on_or_before(series, day):
    for d, c in reversed(series):
        if d <= day:
            return d, c
    raise DataError(f"no price on or before {day}")


def year_start_close(series, year):
    """The last close of the previous year: the usual start for 'since Jan 1'."""
    return close_on_or_before(series, dt.date(year - 1, 12, 31))[1]


def high_52w(series):
    return max(c for _, c in series[-252:])


def check_daily_moves(prices, max_move):
    """Stop the run if any last-day move is too large to be believable."""
    for t, s in prices.items():
        move = s[-1][1] / s[-2][1] - 1
        if abs(move) > max_move:
            raise DataError(f"{t}: {move:+.1%} in one day. Check the data before posting.")
