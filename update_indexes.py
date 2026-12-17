"""Save the member lists of the indices used by the yearly video to indexes.json.

Run it once a year, in December, before the yearly video:
    python update_indexes.py
It reads the member tables on Wikipedia (needs pandas and lxml; the workflow does not).
"""
import io
import json
import urllib.request
from pathlib import Path

import pandas as pd

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

# name shown in the video, page with the member table, ticker column, company column, suffix.
# Wikipedia no longer lists Nasdaq-100 and Dow members, so those come from slickcharts.com.
SOURCES = [
    ("S&P 500", "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", "Symbol", "Security", ""),
    ("Nasdaq-100", "https://www.slickcharts.com/nasdaq100", "Symbol", "Company", ""),
    ("Dow Jones", "https://www.slickcharts.com/dowjones", "Symbol", "Company", ""),
    ("TSX 60", "https://en.wikipedia.org/wiki/S%26P/TSX_60", "Symbol", "Company", ".TO"),
]


def table_with(url, col):
    req = urllib.request.Request(url, headers=HEADERS)
    html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
    # keep_default_na=False: National Bank of Canada's ticker "NA" must stay text.
    for t in pd.read_html(io.StringIO(html), keep_default_na=False):
        cols = [str(c) for c in t.columns]
        if col in cols and len(t) >= 25:
            t.columns = cols
            return t
    raise SystemExit(f"No table with column '{col}' on {url}")


def main():
    out = {}
    for name, page, tcol, ncol, suffix in SOURCES:
        t = table_with(page, tcol)
        name_col = ncol if ncol in t.columns else t.columns[0]
        members = []
        for tick, comp in zip(t[tcol], t[name_col]):
            if not str(tick).strip() or not str(comp).strip():
                continue  # empty row
            tick = str(tick).strip().split()[0]
            tick = tick.replace(".", "-") if not suffix else tick.replace(".", "-") + suffix
            members.append([tick, str(comp).strip()])
        out[name] = members
        print(f"{name}: {len(members)} members")
    Path(__file__).with_name("indexes.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
