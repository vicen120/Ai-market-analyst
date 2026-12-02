"""Single-asset analysis: chart, risk statistics, signal gauges and holding-period study."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from core.analytics import (
    bollinger,
    compute_holding_study,
    compute_indicators,
    compute_signal,
    key_levels,
    macd,
    risk_metrics,
    rsi,
)
from core.assets import ASSETS, BENCHMARK, CLASS_OF
from core.data import CANDLE_INTERVALS, get_history, load_bars, missing_days
from ui.components import holding_panel, kpi_strip, kv_panel, note, page_head, section, signal_panel
from ui.theme import P, fmt_num, fmt_pct, fmt_price, show_chart, style_fig, tone

UP, DOWN = P["up"], P["down"]
INDICATOR_OPTIONS = ["SMA 20", "SMA 50", "SMA 200", "Bollinger bands", "Volume", "RSI", "MACD"]
DEFAULT_INDICATORS = ["SMA 20", "SMA 50", "Volume", "RSI"]
SMA_STYLE = {"SMA 20": ("#c9822b", 20), "SMA 50": (P["accent"], 50), "SMA 200": ("#8a4f9e", 200)}
PERIODS = ["1mo", "3mo", "6mo", "1y", "2y", "5y"]


def build_chart(bars, cfg: dict, candles: bool, indicators: list[str]) -> go.Figure:
    """Price panel plus optional volume, RSI and MACD panels sharing one time axis."""
    close = bars["Close"]
    use_category = cfg["intraday"] or cfg["group"] > 1
    label_format = "%d %b %Y %H:%M" if cfg["intraday"] else "%d %b %Y"
    x = list(bars.index.strftime(label_format)) if use_category else bars.index

    has_volume = "Volume" in bars and bars["Volume"].fillna(0).sum() > 0
    panels = [p for p in ("Volume", "RSI", "MACD") if p in indicators and (p != "Volume" or has_volume)]
    row_of = {name: 2 + i for i, name in enumerate(panels)}
    heights = ([0.62] + [0.38 / len(panels)] * len(panels)) if panels else [1.0]

    fig = make_subplots(rows=1 + len(panels), cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=heights)

    # --- price panel ---
    if candles:
        fig.add_trace(go.Candlestick(
            x=x, open=bars["Open"], high=bars["High"], low=bars["Low"], close=close, name="Price",
            increasing_line_color=UP, increasing_fillcolor=UP,
            decreasing_line_color=DOWN, decreasing_fillcolor=DOWN, showlegend=False,
        ), row=1, col=1)
    else:
        fig.add_trace(go.Scatter(
            x=x, y=close, name="Price", mode="lines", line=dict(width=1.8, color=P["brand"]), showlegend=False,
        ), row=1, col=1)

    for name, (colour, window) in SMA_STYLE.items():
        if name in indicators:
            fig.add_trace(go.Scatter(
                x=x, y=close.rolling(window).mean(), name=name, mode="lines", line=dict(width=1.3, color=colour),
            ), row=1, col=1)

    if "Bollinger bands" in indicators:
        upper, _, lower = bollinger(close)
        fig.add_trace(go.Scatter(
            x=x, y=lower, mode="lines", line=dict(width=0.8, color="#8fa3ba"), showlegend=False, hoverinfo="skip",
        ), row=1, col=1)
        fig.add_trace(go.Scatter(
            x=x, y=upper, mode="lines", name="Bollinger (20, 2)", line=dict(width=0.8, color="#8fa3ba"),
            fill="tonexty", fillcolor="rgba(143,163,186,0.16)", hoverinfo="skip",
        ), row=1, col=1)

    # --- volume ---
    if "Volume" in row_of:
        r = row_of["Volume"]
        colours = [UP if c >= o else DOWN for c, o in zip(close, bars["Open"])]
        fig.add_trace(go.Bar(
            x=x, y=bars["Volume"], marker_color=colours, marker_line_width=0, opacity=0.65,
            name="Volume", showlegend=False,
        ), row=r, col=1)
        fig.update_yaxes(title_text="Volume", row=r, col=1)

    # --- RSI ---
    if "RSI" in row_of:
        r = row_of["RSI"]
        fig.add_hrect(y0=70, y1=100, fillcolor=DOWN, opacity=0.07, line_width=0, row=r, col=1)
        fig.add_hrect(y0=0, y1=30, fillcolor=UP, opacity=0.07, line_width=0, row=r, col=1)
        fig.add_trace(go.Scatter(
            x=x, y=rsi(close), name="RSI (14)", mode="lines", line=dict(width=1.5, color=P["brand"]), showlegend=False,
        ), row=r, col=1)
        fig.add_hline(y=70, line_dash="dash", line_color=DOWN, line_width=1, row=r, col=1)
        fig.add_hline(y=30, line_dash="dash", line_color=UP, line_width=1, row=r, col=1)
        fig.update_yaxes(title_text="RSI", range=[0, 100], row=r, col=1)

    # --- MACD ---
    if "MACD" in row_of:
        r = row_of["MACD"]
        line, signal_line, histogram = macd(close)
        fig.add_trace(go.Bar(
            x=x, y=histogram, marker_color=[UP if v >= 0 else DOWN for v in histogram.fillna(0)],
            marker_line_width=0, opacity=0.55, name="Histogram", showlegend=False,
        ), row=r, col=1)
        fig.add_trace(go.Scatter(
            x=x, y=line, name="MACD", mode="lines", line=dict(width=1.3, color=P["brand"]), showlegend=False,
        ), row=r, col=1)
        fig.add_trace(go.Scatter(
            x=x, y=signal_line, name="Signal", mode="lines", line=dict(width=1.3, color="#c9822b"), showlegend=False,
        ), row=r, col=1)
        fig.update_yaxes(title_text="MACD", row=r, col=1)

    style_fig(fig, 440 + 125 * len(panels), hovermode="x unified")

    if use_category:
        fig.update_xaxes(type="category", nticks=10, rangeslider_visible=False)
    else:
        fig.update_xaxes(rangeslider_visible=False)
        if candles:
            fig.update_xaxes(rangebreaks=[dict(values=missing_days(bars.index))])

    return fig


def _headline_figures(name: str, ticker: str, risk: dict) -> None:
    def pct(label, key):
        value = risk.get(key)
        return {"label": label, "value": fmt_pct(value), "cls": tone(value)}

    position = risk.get("range_position_pct")
    kpi_strip([
        {"label": "Last", "value": fmt_price(risk.get("last")), "sub": f"{CLASS_OF[name]} | {ticker}"},
        pct("1 day", "return_1d_pct"), pct("1 week", "return_1w_pct"), pct("1 month", "return_1m_pct"),
        pct("3 months", "return_3m_pct"), pct("Year to date", "return_ytd_pct"), pct("1 year", "return_1y_pct"),
        {
            "label": "52-week range",
            "value": f"{position:.0f}%" if position is not None else "&ndash;",
            "sub": f"{fmt_price(risk.get('low_52w'))} to {fmt_price(risk.get('high_52w'))}",
        },
    ])


def render() -> None:
    page_head("Asset analysis", "Price action, risk statistics, signals and holding-period evidence for one asset.")

    intervals = list(CANDLE_INTERVALS)
    c1, c2, c3, c4 = st.columns([2.2, 1, 1, 1.1])
    name = c1.selectbox("Asset", list(ASSETS), key="an_asset", format_func=lambda n: f"{n}  ({ASSETS[n]})")
    period = c2.selectbox("History", PERIODS, index=3, key="an_period")
    interval = c3.selectbox("Interval", intervals, index=intervals.index("1 day"), key="an_interval")
    chart_type = c4.radio("Chart", ["Candles", "Line"], horizontal=True, key="an_type")
    indicators = st.multiselect("Indicators", INDICATOR_OPTIONS, default=DEFAULT_INDICATORS, key="an_ind")

    ticker = ASSETS[name]

    with st.spinner("Loading price history..."):
        year = get_history(ticker, "2y")
        benchmark = get_history(ASSETS[BENCHMARK], "2y")

    if year is None or year.empty:
        note("No price data could be loaded for this asset. Yahoo Finance may be limiting requests. Try again shortly.", "warn")
        return

    risk = risk_metrics(year, benchmark if name != BENCHMARK else None)

    if risk:
        _headline_figures(name, ticker, risk)

    # ---------- chart and side panels ----------
    cfg = CANDLE_INTERVALS[interval]
    candles = chart_type == "Candles"
    section("Price chart", f"{interval} {'candles' if candles else 'closing prices'}")

    left, right = st.columns([3.7, 1.3])

    with left:
        bars, notes = load_bars(ticker, get_history(ticker, period), period, cfg, interval)

        if bars is None or bars.empty or "Close" not in bars:
            note(
                f"No {interval.lower()} data was returned for {name}. The market may be closed, or Yahoo Finance "
                "may not offer this interval for this asset. Try a longer interval.",
                "warn",
            )
        else:
            show_chart(build_chart(bars, cfg, candles, indicators), key="an_chart")

            for text in notes:
                st.caption(text)

            last_bar = bars.index[-1]
            st.caption(
                f"Latest {interval.lower()} bar starts {last_bar.strftime('%d %b %Y %H:%M')} {last_bar.tzname() or ''}. "
                "The newest bar is still forming. Yahoo Finance data can be delayed, and intraday data is cached "
                "for 60 seconds (use Refresh data in the sidebar)."
            )

    with right:
        if risk:
            kv_panel("Risk and performance", [
                ("Volatility, 30 days", fmt_num(risk.get("volatility_30d_pct"), 1, "%")),
                ("Volatility, 1 year", fmt_num(risk.get("volatility_1y_pct"), 1, "%")),
                ("Sharpe ratio, 1 year", fmt_num(risk.get("sharpe_1y"), 2)),
                ("Max drawdown, 1 year", fmt_pct(risk.get("max_drawdown_1y_pct"), 1)),
                ("Current drawdown", fmt_pct(risk.get("current_drawdown_pct"), 1)),
                ("1-day VaR (95%)", fmt_pct(risk.get("var_95_1d_pct"), 2)),
                (f"Beta vs {BENCHMARK}", fmt_num(risk.get("beta_vs_benchmark"), 2) if name != BENCHMARK else "&ndash;"),
            ])

        levels = key_levels(year)
        if levels:
            kv_panel("Key levels", [(label, fmt_price(value)) for label, value in levels])

        st.caption(
            "Volatility is annualised. Sharpe ignores the risk-free rate. VaR is the 1-day loss exceeded on 5% of "
            "days over the past year. Statistics use daily data and adjusted prices."
        )

    # ---------- signal ----------
    section("Buy and sell signal", "Rule-based, from daily data")
    signal_panel(compute_signal(compute_indicators(year)), key_prefix="analysis")

    # ---------- holding period ----------
    section("Holding period", "What history says about holding after a purchase")

    with st.spinner("Loading 10 years of history..."):
        long_history = get_history(ticker, "10y")

    holding_panel(compute_holding_study(long_history))
