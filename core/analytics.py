"""
Analytics engine. Pure functions only (no Streamlit, no AI), so everything here is testable.

  * indicators: RSI, MACD, Bollinger bands, ATR, moving averages
  * risk metrics: returns, volatility, Sharpe, drawdown, beta, value at risk
  * rule-based buy / sell signal and holding-period study
  * screener rows and correlation matrix
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Position sizing rules (code-controlled)
MAX_POSITION_WEIGHT = 0.10   # never more than 10% of the portfolio
TARGET_POSITION_VOL = 0.10   # each position aims to add ~10% annualised vol
CONVICTION_MULTIPLIER = {"LOW": 0.25, "MEDIUM": 0.5, "HIGH": 1.0}


def strip_tz(obj):
    """Copy of a Series/DataFrame with a timezone-naive index (so different sources can be aligned)."""
    out = obj.copy()
    if getattr(out.index, "tz", None) is not None:
        out.index = out.index.tz_localize(None)
    return out


# --------------------------------------------------
# INDICATORS
# --------------------------------------------------


def _clean(value, digits=2):
    """Convert numpy/NaN values to plain JSON-safe numbers."""
    try:
        if value is None or pd.isna(value):
            return None
        return round(float(value), digits)
    except (TypeError, ValueError):
        return None


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's RSI (the standard definition)."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def compute_indicators(df: pd.DataFrame) -> dict:
    close = df["Close"].dropna()
    if len(close) < 30:
        return {"error": "Not enough price history (need at least 30 days)."}

    returns = close.pct_change().dropna()
    last = close.iloc[-1]

    def change(days):
        return _clean((last / close.iloc[-days - 1] - 1) * 100) if len(close) > days else None

    def sma(n):
        return _clean(close.rolling(n).mean().iloc[-1]) if len(close) >= n else None

    sma20, sma50, sma200 = sma(20), sma(50), sma(200)
    drawdown = (close / close.cummax() - 1).min() * 100

    trend_flags = {}
    if sma20 and sma50:
        trend_flags["sma20_above_sma50"] = bool(sma20 > sma50)
    if sma200:
        trend_flags["price_above_sma200"] = bool(last > sma200)

    return {
        "last_close": _clean(last),
        "last_date": str(close.index[-1].date()),
        "return_1d_pct": change(1),
        "return_5d_pct": change(5),
        "return_1m_pct": change(21),
        "return_3m_pct": change(63),
        "return_1y_pct": change(252),
        "sma20": sma20,
        "sma50": sma50,
        "sma200": sma200,
        "rsi14": _clean(rsi(close).iloc[-1]),
        "volatility_30d_annualised_pct": _clean(returns.tail(30).std() * np.sqrt(252) * 100),
        "max_drawdown_in_period_pct": _clean(drawdown),
        "period_high": _clean(close.max()),
        "period_low": _clean(close.min()),
        "pct_below_period_high": _clean((last / close.max() - 1) * 100),
        "trend_flags": trend_flags,
        "observations": int(len(close)),
    }


def compute_correlations(target: str, market_data: dict, window: int = 60) -> dict:
    """Correlation of daily returns between the target and the other loaded assets."""
    if len(market_data) < 2:
        return {"note": "Select at least 2 assets in the sidebar to get correlations."}

    returns = pd.DataFrame(
        {name: df["Close"].pct_change() for name, df in market_data.items()}
    ).dropna()

    if len(returns) < 20 or target not in returns.columns:
        return {"note": "Not enough overlapping history for correlations."}

    corr = returns.tail(window).corr()[target].drop(target)
    return {
        "window_days": int(min(window, len(returns))),
        "correlation_with": {name: _clean(v) for name, v in corr.items()},
    }


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    """Return (macd line, signal line, histogram)."""
    line = close.ewm(span=fast, adjust=False).mean() - close.ewm(span=slow, adjust=False).mean()
    signal_line = line.ewm(span=signal, adjust=False).mean()
    return line, signal_line, line - signal_line


def bollinger(close: pd.Series, window: int = 20, k: float = 2.0):
    """Return (upper band, middle, lower band)."""
    middle = close.rolling(window).mean()
    spread = close.rolling(window).std()
    return middle + k * spread, middle, middle - k * spread


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average true range: the typical daily swing in price units."""
    previous = df["Close"].shift(1)
    true_range = pd.concat(
        [df["High"] - df["Low"], (df["High"] - previous).abs(), (df["Low"] - previous).abs()], axis=1
    ).max(axis=1)
    return true_range.rolling(period).mean()


def trend_label(ind: dict) -> str:
    last, sma20, sma50 = ind.get("last_close"), ind.get("sma20"), ind.get("sma50")
    if last is None or sma20 is None or sma50 is None:
        return "n/a"
    if last > sma50 and sma20 > sma50:
        return "Uptrend"
    if last < sma50 and sma20 < sma50:
        return "Downtrend"
    return "Mixed"


# --------------------------------------------------
# RISK AND PERFORMANCE
# --------------------------------------------------


def risk_metrics(df: pd.DataFrame | None, benchmark: pd.DataFrame | None = None) -> dict:
    """Performance and risk statistics from daily data (ideally 1 year or more)."""
    if df is None or "Close" not in df:
        return {}

    close = strip_tz(df["Close"].dropna())
    if len(close) < 30:
        return {}

    returns = close.pct_change().dropna()
    last = float(close.iloc[-1])

    def change(days):
        return _clean((last / close.iloc[-days - 1] - 1) * 100) if len(close) > days else None

    this_year = close[close.index.year == close.index[-1].year]
    previous_years = close[close.index.year < close.index[-1].year]
    ytd_base = previous_years.iloc[-1] if len(previous_years) else (this_year.iloc[0] if len(this_year) else None)

    year = returns.tail(252)
    window = close.tail(253)
    drawdown = window / window.cummax() - 1
    high, low = float(window.max()), float(window.min())

    beta = None
    if benchmark is not None and "Close" in benchmark:
        bench_returns = strip_tz(benchmark["Close"].dropna()).pct_change().dropna()
        joined = pd.concat([returns, bench_returns], axis=1, join="inner").dropna().tail(252)
        if len(joined) > 60 and joined.iloc[:, 1].var() > 0:
            beta = _clean(joined.iloc[:, 0].cov(joined.iloc[:, 1]) / joined.iloc[:, 1].var())

    return {
        "last": _clean(last, 4),
        "return_1d_pct": change(1),
        "return_1w_pct": change(5),
        "return_1m_pct": change(21),
        "return_3m_pct": change(63),
        "return_6m_pct": change(126),
        "return_ytd_pct": _clean((last / ytd_base - 1) * 100) if ytd_base else None,
        "return_1y_pct": change(252),
        "volatility_30d_pct": _clean(returns.tail(30).std() * np.sqrt(252) * 100),
        "volatility_1y_pct": _clean(year.std() * np.sqrt(252) * 100),
        "sharpe_1y": _clean(year.mean() / year.std() * np.sqrt(252)) if year.std() > 0 else None,
        "max_drawdown_1y_pct": _clean(drawdown.min() * 100),
        "current_drawdown_pct": _clean(drawdown.iloc[-1] * 100),
        "var_95_1d_pct": _clean(np.percentile(year, 5) * 100) if len(year) > 20 else None,
        "beta_vs_benchmark": beta,
        "high_52w": _clean(high, 4),
        "low_52w": _clean(low, 4),
        "range_position_pct": _clean((last - low) / (high - low) * 100) if high > low else None,
    }


def key_levels(df: pd.DataFrame | None) -> list[tuple[str, float]]:
    """Reference price levels: recent highs and lows, moving averages and a volatility-based stop."""
    if df is None or "Close" not in df:
        return []

    close = df["Close"].dropna()
    if len(close) < 30:
        return []

    levels = [
        ("20-day high", close.tail(20).max()),
        ("20-day low", close.tail(20).min()),
    ]
    if len(close) >= 50:
        levels.append(("50-day average", close.tail(50).mean()))
    if len(close) >= 200:
        levels.append(("200-day average", close.tail(200).mean()))
    if len(close) >= 252:
        levels.append(("52-week high", close.tail(252).max()))
        levels.append(("52-week low", close.tail(252).min()))

    try:
        stop = float(close.iloc[-1] - 2 * atr(df).iloc[-1])
        if stop == stop:
            levels.append(("Stop (2 x ATR below)", stop))
    except Exception:
        pass

    return [(name, float(value)) for name, value in levels]


def correlation_matrix(closes: dict, window: int = 60) -> pd.DataFrame:
    """Correlation of daily returns between assets over the last `window` common trading days."""
    returns = pd.DataFrame({name: strip_tz(series.dropna()).pct_change() for name, series in closes.items()})
    returns = returns.dropna().tail(window)
    return returns.corr() if len(returns) >= 20 else pd.DataFrame()


# --------------------------------------------------
# SCREENER
# --------------------------------------------------


def screen_row(name: str, ticker: str, asset_class: str, df: pd.DataFrame | None) -> dict | None:
    """One summary row per asset for the overview screener."""
    if df is None or df.empty or "Close" not in df:
        return None

    close = df["Close"].dropna()
    if len(close) < 35:
        return None

    ind = compute_indicators(df)
    if "error" in ind:
        return None

    signal = compute_signal(ind) or {}

    def change(days):
        return float((close.iloc[-1] / close.iloc[-days - 1] - 1) * 100) if len(close) > days else None

    return {
        "name": name,
        "ticker": ticker,
        "class": asset_class,
        "price": float(close.iloc[-1]),
        "d1": change(1),
        "w1": change(5),
        "m1": change(21),
        "m3": change(63),
        "spark": [float(x) for x in close.tail(60)],
        "rsi": ind["rsi14"],
        "trend": trend_label(ind),
        "vol": ind["volatility_30d_annualised_pct"],
        "stance": signal.get("stance", "n/a"),
        "buy": signal.get("buy_strength", 0.0),
        "sell": signal.get("sell_strength", 0.0),
        "strength": max(signal.get("buy_strength", 0.0), signal.get("sell_strength", 0.0)),
    }


# --------------------------------------------------
# RULE-BASED BUY / SELL SIGNAL (computed in code, no AI)
# --------------------------------------------------
# Buy pressure and sell pressure are scored separately (0-100) from three readings:
# trend (45 points), momentum (35 points) and RSI extremes (20 points).
# Conflicting readings raise BOTH gauges, which resolves to WATCH.
# High volatility scales both gauges down, because signals are less reliable.

SIGNAL_WEIGHTS = {"trend": 45, "momentum": 35, "rsi": 20}
ACT_THRESHOLD = 40        # a side must reach this to trigger BUY or SELL
DOMINANCE_MARGIN = 15     # and must lead the other side by at least this much


def _clip(value, low=-1.0, high=1.0):
    return max(low, min(high, value))


def signal_strength_label(value: float) -> str:
    if value < 25:
        return "Weak"
    if value < 50:
        return "Moderate"
    if value < 75:
        return "Strong"
    return "Very strong"


def compute_signal(ind: dict) -> dict | None:
    """Turn the indicator dict into buy/sell gauge values and a BUY / SELL / WATCH stance."""
    if not ind or "error" in ind:
        return None

    vol = ind.get("volatility_30d_annualised_pct")
    vol_scale = max(vol, 5.0) if vol else 20.0

    # Trend: price vs 50-day, 20-day vs 50-day, price vs 200-day (+1 bullish, -1 bearish)
    last, sma20, sma50, sma200 = (ind.get(k) for k in ("last_close", "sma20", "sma50", "sma200"))
    def compare(x, y):
        return (x > y) - (x < y)  # +1 above, -1 below, 0 equal

    tests = []
    if last is not None and sma50 is not None:
        tests.append(compare(last, sma50))
    if sma20 is not None and sma50 is not None:
        tests.append(compare(sma20, sma50))
    if last is not None and sma200 is not None:
        tests.append(compare(last, sma200))
    trend_score = sum(tests) / len(tests) if tests else 0.0
    trend_reading = (
        f"{sum(t > 0 for t in tests)} of {len(tests)} trend tests positive" if tests else "Not enough history"
    )

    # Momentum: 1-month and 3-month returns, measured against this asset's own volatility
    parts = []
    for key, days in (("return_3m_pct", 63), ("return_1m_pct", 21)):
        ret = ind.get(key)
        if ret is not None:
            parts.append(_clip(ret / (vol_scale * (days / 252) ** 0.5)))
    momentum_score = sum(parts) / len(parts) if parts else 0.0
    momentum_reading = ", ".join(
        f"{label} {ind[key]:+.1f}%"
        for label, key in (("1m", "return_1m_pct"), ("3m", "return_3m_pct"))
        if ind.get(key) is not None
    ) or "Not enough history"

    # RSI: only the extremes count (overbought adds sell pressure, oversold adds buy pressure)
    rsi = ind.get("rsi14")
    if rsi is None:
        rsi_score, rsi_reading = 0.0, "Unavailable"
    elif rsi >= 70:
        rsi_score, rsi_reading = -_clip((rsi - 70) / 15, 0, 1), f"RSI {rsi:.0f}, overbought"
    elif rsi <= 30:
        rsi_score, rsi_reading = _clip((30 - rsi) / 15, 0, 1), f"RSI {rsi:.0f}, oversold"
    else:
        rsi_score, rsi_reading = 0.0, f"RSI {rsi:.0f}, neutral zone"

    # Volatility lowers confidence in every signal
    if vol is None or vol < 20:
        factor, vol_reading = 1.0, "Low or unknown volatility"
    elif vol < 40:
        factor, vol_reading = 0.9, f"Moderate volatility, {vol:.0f}%"
    else:
        factor, vol_reading = 0.8, f"High volatility, {vol:.0f}%"

    drivers, buy, sell = [], 0.0, 0.0
    for key, name, score, reading in (
        ("trend", "Trend", trend_score, trend_reading),
        ("momentum", "Momentum", momentum_score, momentum_reading),
        ("rsi", "RSI", rsi_score, rsi_reading),
    ):
        buy_pts = SIGNAL_WEIGHTS[key] * max(score, 0) * factor
        sell_pts = SIGNAL_WEIGHTS[key] * max(-score, 0) * factor
        buy += buy_pts
        sell += sell_pts
        drivers.append({
            "name": name,
            "reading": reading,
            "buy_points": round(buy_pts, 1),
            "sell_points": round(sell_pts, 1),
        })

    buy, sell = round(buy, 1), round(sell, 1)
    lead = buy - sell

    if buy >= ACT_THRESHOLD and lead >= DOMINANCE_MARGIN:
        stance = "BUY"
        reason = f"Buy pressure ({buy:.0f}) clearly outweighs sell pressure ({sell:.0f})."
    elif sell >= ACT_THRESHOLD and -lead >= DOMINANCE_MARGIN:
        stance = "SELL"
        reason = f"Sell pressure ({sell:.0f}) clearly outweighs buy pressure ({buy:.0f})."
    elif max(buy, sell) < ACT_THRESHOLD:
        stance = "WATCH"
        reason = f"Neither side is strong enough to act on (buy {buy:.0f}, sell {sell:.0f}). Wait for a clearer signal."
    else:
        stance = "WATCH"
        reason = f"Buy ({buy:.0f}) and sell ({sell:.0f}) pressure are too close to call. Wait for the signals to agree."

    # Illustrative sizing: only when the stance is BUY or SELL
    buy_allocation = 0.0
    trim_pct = 0
    if stance == "BUY":
        base_weight = min(MAX_POSITION_WEIGHT, TARGET_POSITION_VOL / (vol_scale / 100))
        buy_allocation = round(base_weight * (buy / 100) * 100, 1)
    elif stance == "SELL":
        trim_pct = int(min(100, round(sell / 5) * 5))

    return {
        "stance": stance,
        "reason": reason,
        "buy_strength": buy,
        "sell_strength": sell,
        "buy_allocation_pct": buy_allocation,
        "trim_existing_position_pct": trim_pct,
        "volatility_factor": factor,
        "volatility_reading": vol_reading,
        "drivers": drivers,
    }


# --------------------------------------------------
# HOLDING PERIOD STUDY (computed in code, no AI)
# --------------------------------------------------
# For every past day, what happened if you bought and held for N days?
# Reported for all days and for days that had the same trend as today.

HOLDING_HORIZONS = {
    "1 week": 7,
    "2 weeks": 14,
    "1 month": 30,
    "3 months": 91,
    "6 months": 182,
    "1 year": 365,
}
MIN_WINDOWS = 60                 # minimum historical entry days per holding period
MIN_SAME_TREND_WINDOWS = 40      # minimum for the "same trend as today" subset
MIN_INDEPENDENT_WINDOWS = 4      # windows are overlapping, so require several non-overlapping periods
FAVOURABLE_WIN_RATE = 60.0       # % of windows that ended in profit
MIN_MEDIAN_RETURN_PCT = 0.5      # median return must beat a rough trading-cost buffer
STOP_ATR_MULTIPLE = 2.0          # early-exit level = 2 x average true range below entry


def _return_stats(returns: pd.Series) -> dict:
    return {
        "windows": int(len(returns)),
        "win_rate_pct": round(float((returns > 0).mean() * 100), 1),
        "median_return_pct": round(float(returns.median() * 100), 2),
        "bad_case_return_pct": round(float(returns.quantile(0.10) * 100), 2),
    }


def compute_holding_study(df: pd.DataFrame | None) -> dict | None:
    """Historical results of buying and holding for different periods."""
    if df is None or "Close" not in df:
        return None

    close = df["Close"].dropna()
    if len(close) < 250:
        return None

    span_days = (close.index[-1] - close.index[0]).days
    if span_days < 300:
        return None
    bars_per_day = len(close) / span_days

    # Trend regime on each past day: +1 uptrend, -1 downtrend, 0 mixed
    sma20 = close.rolling(20).mean()
    sma50 = close.rolling(50).mean()
    valid = sma50.notna()
    regime = pd.Series(np.nan, index=close.index)
    regime[valid] = 0.0
    regime[valid & (close > sma50) & (sma20 > sma50)] = 1.0
    regime[valid & (close < sma50) & (sma20 < sma50)] = -1.0
    current_regime = regime.dropna().iloc[-1] if regime.notna().any() else None
    trend_name = {1.0: "uptrend", -1.0: "downtrend", 0.0: "mixed trend"}.get(
        float(current_regime) if current_regime is not None else None
    )

    rows = []
    for label, days in HOLDING_HORIZONS.items():
        bars = max(1, round(days * bars_per_day))
        forward = (close.shift(-bars) / close - 1).dropna()

        if len(forward) < MIN_WINDOWS or len(forward) / bars < MIN_INDEPENDENT_WINDOWS:
            continue

        row = {"horizon": label, "calendar_days": days, **_return_stats(forward), "same_trend": None}

        if current_regime is not None:
            same = forward[regime.reindex(forward.index) == current_regime]
            if len(same) >= MIN_SAME_TREND_WINDOWS:
                row["same_trend"] = _return_stats(same)

        rows.append(row)

    if not rows:
        return None

    # Suggestion: the SHORTEST holding period with a favourable record
    # (uses the same-trend subset when there is enough data for it).
    picked, picked_stats, basis = None, None, None
    for row in rows:
        stats = row["same_trend"] or row
        if stats["win_rate_pct"] >= FAVOURABLE_WIN_RATE and stats["median_return_pct"] >= MIN_MEDIAN_RETURN_PCT:
            picked, picked_stats = row, stats
            basis = "same_trend" if row["same_trend"] else "all_days"
            break

    if picked:
        verdict = (
            f"Historically, about {picked['horizon']} was the shortest holding period with a favourable record: "
            f"{picked_stats['win_rate_pct']:.0f}% of windows ended in profit, with a median return of "
            f"{picked_stats['median_return_pct']:+.1f}%."
        )
    else:
        verdict = (
            "No holding period tested has a reliably favourable record for this asset, "
            "so holding after a purchase has not been clearly beneficial."
        )

    # Early-exit level from the average true range (typical daily swing)
    early_exit = None
    try:
        previous = df["Close"].shift(1)
        true_range = pd.concat(
            [df["High"] - df["Low"], (df["High"] - previous).abs(), (df["Low"] - previous).abs()], axis=1
        ).max(axis=1)
        atr = float(true_range.rolling(14).mean().iloc[-1])
        last = float(df["Close"].iloc[-1])
        if atr == atr and last > 0:
            early_exit = {
                "stop_loss_pct": round(STOP_ATR_MULTIPLE * atr / last * 100, 1),
                "stop_price": round(last - STOP_ATR_MULTIPLE * atr, 2),
                "rule": f"{STOP_ATR_MULTIPLE:g} x the 14-day average true range below the latest close",
            }
    except Exception:
        early_exit = None

    return {
        "history_years": round(span_days / 365.25, 1),
        "current_trend": trend_name,
        "rows": rows,
        "suggested_holding": picked["horizon"] if picked else None,
        "suggested_basis": basis,
        "suggested_stats": picked_stats,
        "verdict": verdict,
        "early_exit": early_exit,
        "criteria": (
            f"Favourable means at least {FAVOURABLE_WIN_RATE:.0f}% of windows ended in profit and the median "
            f"return was at least {MIN_MEDIAN_RETURN_PCT}%. The suggestion is the shortest favourable period."
        ),
    }


# --------------------------------------------------
# POSITION SIZING (rule-based, not AI)
# --------------------------------------------------


def position_size_pct(recommendation: str, conviction: str, volatility_pct) -> float:
    """Suggested % of portfolio. Scales down for volatile assets and low conviction."""
    if recommendation != "BUY" or not volatility_pct:
        return 0.0
    raw_weight = TARGET_POSITION_VOL / (volatility_pct / 100)
    weight = min(MAX_POSITION_WEIGHT, raw_weight) * CONVICTION_MULTIPLIER[conviction]
    return round(weight * 100, 1)
