"""Everything you can change without touching the code."""
import json
from pathlib import Path


BRAND = {
    "name": "The Sector Table",
    "letter": "T",            # letter in the small logo square
    "handle": "@thesectortable",
    "theme": "glass3d",       # "glass3d" (3D glass tubes, studio/), "glass" (frosted panels on a lit backdrop), "paper" or "dark"
}

# The daily market weather post: "glass" (frosted cards, one per sector) or "theme"
# (drawn with the brand theme above, like the other posts).
WEATHER_STYLE = "glass"

# Hashtags added to every caption. Instagram allows 30 at most; 5 to 8 is enough.
HASHTAGS = "#stockmarket #investing #stocks #sp500 #marketupdate #personalfinance"

DISCLAIMER = "For information only. Not investment advice."

# ---------------------------------------------------------------- what we track
# Plain names are for beginners. The fund ticker is printed in small text.
SECTORS = [
    ("Tech", "XLK"),
    ("Banks and finance", "XLF"),
    ("Oil and gas", "XLE"),
    ("Health care", "XLV"),
    ("Factories and transport", "XLI"),
    ("Shopping and cars", "XLY"),
    ("Everyday goods", "XLP"),
    ("Power and water", "XLU"),
    ("Mining and materials", "XLB"),
    ("Real estate", "XLRE"),
    ("Media and telecom", "XLC"),
]
MARKET = ("S&P 500", "SPY")

# $1,000 scoreboard. Baskets split the $1,000 equally on Jan 1.
SCOREBOARD = [
    ("AI stocks", ["NVDA", "MSFT", "GOOGL", "AVGO", "AMD", "META"]),
    ("Canadian banks", ["RY.TO", "TD.TO", "BMO.TO", "BNS.TO", "CM.TO"]),
    ("Oil and gas stocks", ["XLE"]),
    ("Everyday goods stocks", ["XLP"]),
    ("S&P 500", ["SPY"]),
    ("Gold", ["GLD"]),
]
SCOREBOARD_FOCUS = None  # e.g. ["Oil and gas stocks", "AI stocks"]; None = best vs worst

# Shopping cart index: brands people buy from every day.
SHOPPING_CART = [
    ("Costco", "COST"),
    ("Walmart", "WMT"),
    ("Amazon", "AMZN"),
    ("Netflix", "NFLX"),
    ("McDonald's", "MCD"),
    ("Starbucks", "SBUX"),
    ("Coca-Cola", "KO"),
    ("Nike", "NKE"),
    ("Lululemon", "LULU"),
    ("Disney", "DIS"),
]

# Podium of the day: 50 large US companies. A ticker that the price feed cannot
# find is skipped, so one renamed company does not stop the post.
BIG_COMPANIES = [
    ("Apple", "AAPL"), ("Microsoft", "MSFT"), ("Nvidia", "NVDA"), ("Amazon", "AMZN"),
    ("Alphabet (Google)", "GOOGL"), ("Meta", "META"), ("Broadcom", "AVGO"), ("Tesla", "TSLA"),
    ("Berkshire Hathaway", "BRK-B"), ("JPMorgan", "JPM"), ("Eli Lilly", "LLY"), ("Visa", "V"),
    ("Mastercard", "MA"), ("UnitedHealth", "UNH"), ("Exxon Mobil", "XOM"), ("Costco", "COST"),
    ("Walmart", "WMT"), ("Home Depot", "HD"), ("Procter & Gamble", "PG"),
    ("Johnson & Johnson", "JNJ"), ("Netflix", "NFLX"), ("Oracle", "ORCL"), ("AbbVie", "ABBV"),
    ("Bank of America", "BAC"), ("Coca-Cola", "KO"), ("Salesforce", "CRM"), ("Chevron", "CVX"),
    ("AMD", "AMD"), ("PepsiCo", "PEP"), ("Merck", "MRK"), ("Adobe", "ADBE"),
    ("Thermo Fisher", "TMO"), ("Cisco", "CSCO"), ("McDonald's", "MCD"), ("Accenture", "ACN"),
    ("Wells Fargo", "WFC"), ("Disney", "DIS"), ("IBM", "IBM"), ("GE Aerospace", "GE"),
    ("Qualcomm", "QCOM"), ("Intuit", "INTU"), ("Caterpillar", "CAT"), ("Amgen", "AMGN"),
    ("Texas Instruments", "TXN"), ("Philip Morris", "PM"), ("ServiceNow", "NOW"),
    ("Goldman Sachs", "GS"), ("Uber", "UBER"), ("Pfizer", "PFE"), ("Nike", "NKE"),
]

# The everything board: (name, ticker, unit). Unit picks the number format.
EVERYTHING = [
    ("S&P 500", "^GSPC", "index"),
    ("10-year US yield", "^TNX", "yield"),
    ("Gold", "GC=F", "usd_oz"),
    ("Oil (WTI)", "CL=F", "usd_bbl"),
    ("Bitcoin", "BTC-USD", "usd"),
    ("US dollar index", "DX-Y.NYB", "index"),
]
VIX = "^VIX"          # the "fear index": expected S&P 500 swings over the next 30 days
INDEX = "^GSPC"       # S&P 500 index, with history back to 1927, for streaks and months

# ---------------------------------------------------------------- posting plan
# Times are New York time (ET). Days: 0 = Monday ... 4 = Friday.
# Each post runs only on days the US market was open.
# "kind": feed = normal post, story = 24-hour story, carousel = several images.
# Every post of the day is built at BUILD_AT, so the owner can review it on the schedule page.
# It goes out on the first run after its "time" unless the owner holds it (see review.py).
# Timer runs: 4:32, 4:50, 5:32, 5:50, 6:17, 6:35, 7:02 and 7:20 PM ET.
BUILD_AT = "16:30"
LIVE_SINCE = "2026-12-18"   # the schedule page shows nothing older
POST_NAMES = {
    "pick": ("Chart of the day", "The script picks the most unusual chart after the close"),
    "daily": ("Weekday chart", "Two charts take turns, week by week"),
    "list": ("Top-25 list", "The index whose ranking moved the most this week"),
    "weather": ("Market weather", "How each sector did today"),
    "everything": ("Everything board", "Stocks, gold, oil, Bitcoin and the dollar"),
    "podium": ("Podium of the day", "The biggest gains and drops"),
    "mood": ("Mood meter", "How nervous Wall Street is"),
    "streak": ("Streak counter", "Days up or down in a row"),
    "season": ("Is this month usually good?", "30 years of this month"),
    "distance": ("Distance from the top", "How far each sector is below its high"),
    "cart": ("Shopping cart index", "10 brands you buy from"),
    "scoreboard": ("The $1,000 scoreboard", "What $1,000 from Jan 1 is worth"),
    "squares": ("The year in squares", "Every trading day of the year"),
    "league": ("Sector league", "Sectors ranked since Jan 1"),
    "top25_sp500": ("S&P 500 top 25", "The best stocks of the year"),
    "top25_nasdaq": ("Nasdaq-100 top 25", "The best stocks of the year"),
    "top25_dow": ("Dow top 25", "The best stocks of the year"),
    "top25_tsx": ("TSX 60 top 25", "The best Canadian stocks of the year"),
}

# 4 posts a day. "pick", "daily" and "list" are filled at build time by choose.py.
SCHEDULE = [
    {"job": "weather", "days": [0, 1, 2, 3, 4], "time": "17:00", "kind": ["feed", "story"]},
    {"job": "pick",    "days": [0, 1, 2, 3, 4], "time": "17:45", "kind": ["feed"], "since": "2026-12-21"},
    {"job": "list",    "days": [0, 1, 2, 3, 4], "time": "18:15", "kind": ["feed"], "since": "2026-12-21"},
    {"job": "daily",   "days": [0, 1, 2, 3, 4], "time": "19:00", "kind": ["feed"], "since": "2026-12-21"},
]
SLOTS = ("pick", "daily", "list")
# The two charts of each weekday, Monday first. They take turns, week by week.
WEEKDAY_CHARTS = [("everything", "distance"), ("podium", "cart"), ("mood", "scoreboard"),
                  ("streak", "squares"), ("season", "league")]
# The index of the top-25 list, Monday first. None = the index whose ranking moved the most.
WEEKDAY_LISTS = ["sp500", "nasdaq", "dow", "tsx", None]

# The 4 indices used by the daily top-25 posts and the period videos:
# key -> (name in indexes.json, index ticker, label of the index bar)
INDEXES = {
    "sp500": ("S&P 500", "^GSPC", "S&P 500 index"),
    "nasdaq": ("Nasdaq-100", "^NDX", "Nasdaq-100 index"),
    "dow": ("Dow Jones", "^DJI", "Dow Jones index"),
    "tsx": ("TSX 60", "^GSPTSE", "TSX index"),
}

# Period videos (Reels + Facebook videos), 4 per period, on the last trading day of the
# period at 7:00 PM ET. When periods end on the same day, all of them are posted
# (Dec 31: month, quarter, half-year and year = 16 videos).
# Period videos are on hold since Dec 18, 2026 (old light style). Set True to post them again.
POST_VIDEOS = False
PERIODS = ["month", "quarter", "half", "year"]
if POST_VIDEOS:
    SCHEDULE += [{"job": f"{p}_{k}", "days": [0, 1, 2, 3, 4], "time": "19:00", "kind": ["reel"],
                  "when": f"end_of_{p}"} for p in PERIODS for k in INDEXES]
# Finished videos with a fixed date, any day of the week: videos.json. One per day, job name "video".
# "file" is the name of docs/videos/NAME.mp4 and NAME.jpg (cover). They are served by GitHub Pages,
# because Pages sends them as video/mp4 (raw.githubusercontent.com does not).
VIDEOS = json.loads(Path(__file__).with_name("videos.json").read_text(encoding="utf-8"))
VIDEO_BASE = "https://xshadow8bits.github.io/the-sector-table/videos/"
# A due post is still sent if the scheduled run starts late, up to this many minutes.
LATE_WINDOW_MIN = 120

# ---------------------------------------------------------------- safety checks
# The run stops and posts nothing if a single-day move is bigger than this.
# A move this big is more often a data error than a real move.
MAX_DAILY_MOVE = 0.15
