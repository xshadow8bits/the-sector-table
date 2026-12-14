"""Everything you can change without touching the code."""

BRAND = {
    "name": "The Sector Table",
    "letter": "T",            # letter in the small logo square
    "handle": "@thesectortable",
    "theme": "paper",         # "paper" (light) or "dark"
}

# The daily market weather post: "glass" (frosted cards on a lit backdrop) or "theme"
# (the brand theme above). Glass suits glanceable cards only, so the ranked lists
# and tables keep the brand theme.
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

# ---------------------------------------------------------------- posting plan
# Times are New York time (ET). Days: 0 = Monday ... 4 = Friday.
# Each post runs only on days the US market was open.
# "kind": feed = normal post, story = 24-hour story, carousel = several images.
SCHEDULE = [
    {"job": "weather",  "days": [0, 1, 2, 3, 4], "time": "16:30", "kind": ["feed", "story"]},
    {"job": "distance", "days": [0],             "time": "19:00", "kind": ["feed"]},
    {"job": "cart",     "days": [1],             "time": "19:00", "kind": ["feed"]},
    {"job": "scoreboard", "days": [2],           "time": "19:00", "kind": ["feed"]},
    {"job": "squares",  "days": [3],             "time": "19:00", "kind": ["feed"]},
    {"job": "league",   "days": [4],             "time": "19:00", "kind": ["feed"]},
]
# A due post is still sent if the scheduled run starts late, up to this many minutes.
LATE_WINDOW_MIN = 120

# ---------------------------------------------------------------- safety checks
# The run stops and posts nothing if a single-day move is bigger than this.
# A move this big is more often a data error than a real move.
MAX_DAILY_MOVE = 0.15
