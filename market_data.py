"""Daily closing prices from Yahoo Finance's public chart feed.

Warning: Yahoo's terms allow personal use only. Before the account earns money,
move to a data provider whose licence allows public display. Only fetch_series()
needs to change for that.
"""
import datetime as dt
import json
import time
import urllib.parse
import urllib.request

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{t}?range={r}&interval=1d"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; sector-table-bot/1.0)"}


class DataError(Exception):
    """Raised when prices are missing or look wrong. The run then posts nothing."""


def _fill_last_close(stamps, closes, meta, now=None):
    """In the evening Yahoo sometimes leaves the newest close empty for US stocks (Dec 18, 2026)
    while the official close is already in the header of the same answer. Use that one, but only
    when the market has closed and the header price is from that same day's close."""
    if not stamps or not closes or closes[-1] is not None:
        return closes
    price, at = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
    end = ((meta.get("currentTradingPeriod") or {}).get("regular") or {}).get("end")
    if not (price and at and end) or (now or time.time()) < end or at < end - 120:
        return closes
    if dt.datetime.utcfromtimestamp(at).date() != dt.datetime.utcfromtimestamp(stamps[-1]).date():
        return closes
    return closes[:-1] + [price]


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
            closes = _fill_last_close(stamps, result["indicators"]["quote"][0]["close"], result.get("meta") or {})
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


SPARK = "https://query1.finance.yahoo.com/v7/finance/spark?symbols={s}&range={r}&interval=1d"


def _clean(ticker, stamps, closes):
    series = [(dt.datetime.utcfromtimestamp(s).date(), round(c, 4))
              for s, c in zip(stamps or [], closes or []) if c is not None]
    gaps = [(b[0] - a[0]).days for a, b in zip(series[-30:], series[-29:])]
    if len(series) < 30 or (gaps and max(gaps) > 7):
        return None
    return series


def fetch_many(tickers, rng="2y", chunk=20):
    """Prices for many tickers with one request per 20 tickers (Yahoo 'spark').
    One request per ticker from GitHub's servers gets blocked (Dec 17, 2026: 1 of 503).
    Returns {ticker: series} for the tickers that worked."""
    out = {}
    tickers = list(dict.fromkeys(tickers))
    for i in range(0, len(tickers), chunk):
        part = tickers[i:i + chunk]
        for attempt in range(4):
            try:
                url = SPARK.format(s=urllib.parse.quote(",".join(part)), r=rng)
                req = urllib.request.Request(url, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=30) as resp:
                    payload = json.load(resp)
                for item in payload["spark"]["result"]:
                    q = (item.get("response") or [{}])[0]
                    closes = ((q.get("indicators") or {}).get("quote") or [{}])[0].get("close")
                    closes = _fill_last_close(q.get("timestamp"), closes, q.get("meta") or {})
                    s = _clean(item["symbol"], q.get("timestamp"), closes)
                    if s:
                        out[item["symbol"]] = s
                break
            except Exception:
                time.sleep(3 * (attempt + 1))
        time.sleep(0.4)  # be gentle with the feed
    # A few single requests for what the batch missed (often a renamed ticker).
    missed = [t for t in tickers if t not in out]
    if len(missed) <= 25:
        for t in missed:
            try:
                out[t] = fetch_series(t, rng, tries=2)
            except DataError:
                pass
            time.sleep(0.4)
    return out


def fetch_all(tickers, optional=()):
    """Prices for every ticker. A ticker in `optional` that fails is skipped;
    any other failure stops the run."""
    tickers = list(dict.fromkeys(tickers))
    out = {t: fetch_series(t, "40y") for t in tickers if t in LONG_HISTORY}
    out.update(fetch_many([t for t in tickers if t not in LONG_HISTORY]))
    for t in tickers:
        if t not in out and t not in optional:
            out[t] = fetch_series(t)  # raises DataError with the reason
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
