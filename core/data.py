"""
Data access: prices, intraday bars, macro readings and news. Everything is cached.

Prices come from Yahoo Finance through yfinance. Free Yahoo data is delayed for many
exchanges, so every screen that shows prices also shows when the data was loaded.
"""

from __future__ import annotations

import calendar
from datetime import datetime, timedelta, timezone

import feedparser
import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf

from core.assets import MACRO_CONTEXT

PERIOD_DAYS = {"1mo": 30, "3mo": 90, "6mo": 182, "1y": 365, "2y": 730, "5y": 1825}
MAX_CANDLES = 2000

# Yahoo has no native 4-hour or 2-day bars, so those are built by combining 1-hour and 1-day bars.
# Intraday history is limited by Yahoo: 5/15/30-minute data covers about 60 days, 1-hour about 2 years.
CANDLE_INTERVALS = {
    "5 minutes": {"base": "5m", "group": 1, "max_days": 59, "intraday": True},
    "15 minutes": {"base": "15m", "group": 1, "max_days": 59, "intraday": True},
    "30 minutes": {"base": "30m", "group": 1, "max_days": 59, "intraday": True},
    "1 hour": {"base": "1h", "group": 1, "max_days": 729, "intraday": True},
    "4 hours": {"base": "1h", "group": 4, "max_days": 729, "intraday": True},
    "1 day": {"base": "1d", "group": 1, "max_days": None, "intraday": False},
    "2 days": {"base": "1d", "group": 2, "max_days": None, "intraday": False},
}


# --------------------------------------------------
# PRICES
# --------------------------------------------------

@st.cache_data(ttl=300, show_spinner=False)
def get_history(ticker: str, period: str) -> pd.DataFrame:
    """Daily bars for one asset."""
    try:
        return yf.Ticker(ticker).history(period=period, interval="1d", auto_adjust=True)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False)
def get_batch(tickers: tuple, period: str = "1y") -> dict:
    """Daily bars for many assets in one request. Falls back to one-by-one downloads for gaps."""
    result: dict[str, pd.DataFrame] = {}

    try:
        raw = yf.download(
            list(tickers), period=period, interval="1d", auto_adjust=True,
            group_by="ticker", progress=False, threads=True,
        )
    except Exception:
        raw = None

    if raw is not None and not raw.empty:
        multi = isinstance(raw.columns, pd.MultiIndex)

        for ticker in tickers:
            try:
                if multi:
                    frame = raw[ticker]
                elif len(tickers) == 1:
                    frame = raw
                else:
                    continue

                frame = frame.dropna(how="all")

                if not frame.empty and "Close" in frame:
                    result[ticker] = frame
            except Exception:
                continue

    for ticker in tickers:
        if ticker not in result:
            frame = get_history(ticker, period)

            if frame is not None and not frame.empty:
                result[ticker] = frame

    return result


def get_quotes(tickers: tuple) -> dict:
    """Latest price and one-day change for a list of tickers."""
    quotes = {}

    for ticker, frame in get_batch(tickers, "5d").items():
        close = frame["Close"].dropna()

        if len(close) >= 2:
            last, previous = float(close.iloc[-1]), float(close.iloc[-2])
            quotes[ticker] = {
                "last": last,
                "pct": (last / previous - 1) * 100 if previous else 0.0,
                "abs": last - previous,
            }
        elif len(close) == 1:
            quotes[ticker] = {"last": float(close.iloc[-1]), "pct": 0.0, "abs": 0.0}

    return quotes


@st.cache_data(ttl=60, show_spinner=False)
def get_intraday(ticker: str, base_interval: str, days: int) -> pd.DataFrame:
    """Intraday bars. Cached for only 60 seconds so recent candles stay fresh."""
    start = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")

    try:
        return yf.Ticker(ticker).history(start=start, interval=base_interval, auto_adjust=True)
    except Exception:
        return pd.DataFrame()


def combine_bars(df: pd.DataFrame, group: int, intraday: bool) -> pd.DataFrame:
    """Merge every `group` bars into one candle (used for 4-hour and 2-day candles)."""
    if group == 1 or df.empty:
        return df

    if intraday:
        # Start a new candle at the beginning of each trading day, then every `group` bars
        day = df.index.normalize()
        position = df.groupby(day).cumcount().values // group
        buckets = [day, position]
    else:
        buckets = [np.arange(len(df)) // group]

    columns = {"Open": "first", "High": "max", "Low": "min", "Close": "last"}

    if "Volume" in df.columns:
        columns["Volume"] = "sum"

    combined = df.groupby(buckets).agg(columns)
    combined.index = pd.DatetimeIndex(df.index.to_series().groupby(buckets).first())

    return combined


def load_bars(ticker: str, daily: pd.DataFrame, period: str, cfg: dict, label: str):
    """Return (bars, notes) for the chosen candle interval and history period."""
    notes = []

    if cfg["intraday"]:
        days = PERIOD_DAYS[period]

        if days > cfg["max_days"]:
            days = cfg["max_days"]
            notes.append(
                f"Yahoo Finance provides {label.lower()} data for roughly the last {cfg['max_days']} days, "
                "so the chart shows that window."
            )

        bars = get_intraday(ticker, cfg["base"], days)
    else:
        bars = daily

    if bars is None or bars.empty:
        return bars, notes

    bars = combine_bars(bars, cfg["group"], cfg["intraday"])

    if len(bars) > MAX_CANDLES:
        bars = bars.tail(MAX_CANDLES)
        notes.append(f"Showing the most recent {MAX_CANDLES:,} candles.")

    return bars, notes


def missing_days(index) -> list[str]:
    """Calendar days with no data (weekends, holidays). Hiding them removes gaps between candles."""
    days = pd.DatetimeIndex(index).tz_localize(None).normalize()
    full_range = pd.date_range(days.min(), days.max(), freq="D")
    return [day.strftime("%Y-%m-%d") for day in full_range.difference(days)]


# --------------------------------------------------
# MACRO CONTEXT FOR THE AI
# --------------------------------------------------

@st.cache_data(ttl=900, show_spinner=False)
def get_macro_snapshot() -> dict:
    snapshot = {}

    for label, ticker in MACRO_CONTEXT.items():
        try:
            close = yf.Ticker(ticker).history(period="3mo", interval="1d")["Close"].dropna()

            if len(close) > 22:
                snapshot[label] = {
                    "latest": round(float(close.iloc[-1]), 2),
                    "change_1m_pct": round(float((close.iloc[-1] / close.iloc[-22] - 1) * 100), 2),
                }
        except Exception:
            continue

    return snapshot


# --------------------------------------------------
# NEWS
# --------------------------------------------------

@st.cache_data(ttl=900, show_spinner=False)
def get_news(feed_urls: tuple) -> list:
    articles = []
    seen = set()

    for feed_url in feed_urls:
        try:
            response = requests.get(feed_url, timeout=12, headers={"User-Agent": "Mozilla/5.0"})
            response.raise_for_status()
            feed = feedparser.parse(response.content)

            for entry in feed.entries:
                link = entry.get("link", "")
                title = entry.get("title", "")

                if not link or not title or link in seen:
                    continue

                seen.add(link)
                parsed = entry.get("published_parsed") or entry.get("updated_parsed")

                articles.append({
                    "title": title,
                    "link": link,
                    "timestamp": calendar.timegm(parsed) if parsed else 0,
                    "description": entry.get("summary", entry.get("description", "")),
                    "source": feed.feed.get("title", "News source"),
                })
        except Exception:
            continue

    articles.sort(key=lambda article: article["timestamp"], reverse=True)
    return articles


def time_ago(timestamp: int) -> str:
    if not timestamp:
        return "n/a"

    seconds = max(0, int(datetime.now(timezone.utc).timestamp() - timestamp))

    if seconds < 3600:
        return f"{max(1, seconds // 60)}m ago"
    if seconds < 86400:
        return f"{seconds // 3600}h ago"

    return f"{seconds // 86400}d ago"


def clear_caches() -> None:
    for fn in (get_history, get_batch, get_intraday, get_macro_snapshot, get_news):
        fn.clear()
