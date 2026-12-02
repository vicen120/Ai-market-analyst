"""Asset catalogue. Add or remove entries here and the whole app follows."""

ASSET_CLASSES = {
    "Indices": {
        "S&P 500": "^GSPC",
        "NASDAQ": "^IXIC",
        "Dow Jones": "^DJI",
        "Russell 2000": "^RUT",
    },
    "Stocks": {
        "Apple": "AAPL",
        "Microsoft": "MSFT",
        "NVIDIA": "NVDA",
        "Amazon": "AMZN",
        "Google": "GOOGL",
        "Meta": "META",
        "Tesla": "TSLA",
        "JPMorgan": "JPM",
        "Exxon Mobil": "XOM",
        "Berkshire Hathaway": "BRK-B",
    },
    "ETFs": {
        "US Treasuries 20Y+": "TLT",
        "Emerging Markets": "EEM",
    },
    "Commodities": {
        "Gold": "GC=F",
        "Silver": "SI=F",
        "Copper": "HG=F",
        "Oil": "CL=F",
    },
    "Crypto": {
        "Bitcoin": "BTC-USD",
        "Ethereum": "ETH-USD",
        "Solana": "SOL-USD",
    },
    "Currencies": {
        "EUR/USD": "EURUSD=X",
        "GBP/USD": "GBPUSD=X",
        "USD/JPY": "JPY=X",
    },
}

ASSETS = {name: ticker for group in ASSET_CLASSES.values() for name, ticker in group.items()}
CLASS_OF = {name: cls for cls, group in ASSET_CLASSES.items() for name in group}
BENCHMARK = "S&P 500"

# Header strip: (label, ticker, how the change is shown, invert colours?)
# Rates are shown as a point change, and a rising VIX is shown as unfavourable.
STRIP = [
    ("S&P 500", "^GSPC", "pct", False),
    ("NASDAQ", "^IXIC", "pct", False),
    ("DOW", "^DJI", "pct", False),
    ("VIX", "^VIX", "pct", True),
    ("US 10Y", "^TNX", "abs", False),
    ("DXY", "DX-Y.NYB", "pct", False),
    ("GOLD", "GC=F", "pct", False),
    ("OIL", "CL=F", "pct", False),
    ("BTC", "BTC-USD", "pct", False),
    ("EUR/USD", "EURUSD=X", "pct", False),
]

# Macro readings given to the AI as context
MACRO_CONTEXT = {
    "US 10Y yield (%)": "^TNX",
    "US 3M yield (%)": "^IRX",
    "US Dollar Index": "DX-Y.NYB",
    "VIX (fear index)": "^VIX",
    "Oil WTI": "CL=F",
    "Gold": "GC=F",
}

# Defaults for the comparison widgets
DEFAULT_COMPARE = ["S&P 500", "NASDAQ", "Gold", "Oil", "Bitcoin", "NVIDIA", "US Treasuries 20Y+"]

NEWS_FEEDS = {
    "Business": (
        "https://feeds.bbci.co.uk/news/business/rss.xml",
        "https://www.cnbc.com/id/10001147/device/rss/rss.html",
        "https://feeds.finance.yahoo.com/rss/2.0/headline?s=AAPL,MSFT,NVDA,AMZN,GOOGL,META,TSLA&region=US&lang=en-US",
    ),
    "World": (
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://feeds.bbci.co.uk/news/business/economy/rss.xml",
        "https://feeds.bbci.co.uk/news/politics/rss.xml",
        "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml",
    ),
}
