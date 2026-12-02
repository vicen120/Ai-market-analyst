"""Overview: signal screener, movers, relative performance and correlations."""

from __future__ import annotations

from datetime import timedelta

import plotly.graph_objects as go
import streamlit as st

from core.analytics import correlation_matrix, screen_row, strip_tz
from core.assets import ASSET_CLASSES, ASSETS, CLASS_OF, DEFAULT_COMPARE
from core.data import PERIOD_DAYS, get_batch
from ui.components import data_table, note, page_head, section, sparkline, stance_tag, strength_bar
from ui.theme import P, esc, fmt_num, fmt_price, num, show_chart, style_fig

ALL_TICKERS = tuple(ASSETS.values())

SORTS = {
    "Signal strength": (lambda r: r["strength"], True),
    "Buy pressure": (lambda r: r["buy"], True),
    "Sell pressure": (lambda r: r["sell"], True),
    "1 day change": (lambda r: r["d1"] if r["d1"] is not None else -1e9, True),
    "1 month change": (lambda r: r["m1"] if r["m1"] is not None else -1e9, True),
    "Name": (lambda r: r["name"].lower(), False),
}

TREND_CLS = {"Uptrend": "t-up", "Downtrend": "t-down", "Mixed": "t-warn"}


def _asset_cell(row: dict) -> str:
    return f"<span class='name'>{esc(row['name'])}</span><span class='sub'>{esc(row['ticker'])}</span>"


def _screener(rows: list[dict]) -> None:
    columns = [
        ("Asset", "l"), ("Price", "r"), ("1D", "r"), ("1W", "r"), ("1M", "r"), ("3M", "r"),
        ("60 days", "r"), ("RSI", "r"), ("Trend", "l"), ("Vol 30D", "r"), ("Signal", "c"), ("Strength", "l"),
    ]
    body = []

    for r in rows:
        rsi_cls = "t-down" if (r["rsi"] or 0) >= 70 else "t-up" if (r["rsi"] or 100) <= 30 else ""
        vol = r["vol"]
        vol_cls = "t-flat" if vol is None else "t-up" if vol < 20 else "t-warn" if vol < 40 else "t-down"

        body.append([
            _asset_cell(r),
            f"<span class='mono'>{fmt_price(r['price'])}</span>",
            num(r["d1"], pct=True),
            num(r["w1"], pct=True),
            num(r["m1"], pct=True),
            num(r["m3"], pct=True),
            sparkline(r["spark"]),
            f"<span class='mono {rsi_cls}'>{fmt_num(r['rsi'], 0)}</span>",
            f"<span class='{TREND_CLS.get(r['trend'], 't-flat')}'>{esc(r['trend'])}</span>",
            f"<span class='mono {vol_cls}'>{fmt_num(vol, 0, '%')}</span>",
            stance_tag(r["stance"]),
            f"{strength_bar(r['strength'], r['stance'])} <span class='mono muted'>{r['strength']:.0f}</span>",
        ])

    data_table(columns, body)


def _movers(rows: list[dict]) -> None:
    movable = [r for r in rows if r["d1"] is not None]
    gainers = sorted(movable, key=lambda r: r["d1"], reverse=True)[:5]
    losers = sorted(movable, key=lambda r: r["d1"])[:5]
    columns = [("Asset", "l"), ("Price", "r"), ("1D", "r")]

    left, right = st.columns(2)

    for column, title, items in ((left, "Top gainers", gainers), (right, "Top losers", losers)):
        with column:
            section(title, "1 day")
            data_table(
                columns,
                [[_asset_cell(r), f"<span class='mono'>{fmt_price(r['price'])}</span>", num(r["d1"], pct=True)] for r in items],
            )


def _performance_and_correlation(batch: dict) -> None:
    section("Relative performance and correlation", "Indexed to 100 at the start of the period")

    c1, c2 = st.columns([4, 1])
    chosen = c1.multiselect(
        "Compare assets", list(ASSETS), default=[n for n in DEFAULT_COMPARE if n in ASSETS], key="ov_compare"
    )
    period = c2.selectbox("Period", ["1mo", "3mo", "6mo", "1y"], index=2, key="ov_period")

    if not chosen:
        note("Select at least one asset to compare.")
        return

    figure = go.Figure()
    closes = {}

    for name in chosen:
        frame = batch.get(ASSETS[name])

        if frame is None or "Close" not in frame:
            continue

        close = strip_tz(frame["Close"].dropna())
        closes[name] = close
        window = close[close.index >= close.index[-1] - timedelta(days=PERIOD_DAYS[period])]

        if len(window) < 2:
            continue

        figure.add_trace(go.Scatter(
            x=window.index, y=window / window.iloc[0] * 100, mode="lines", name=name,
            line=dict(width=1.8), hovertemplate="%{y:.1f}",
        ))

    figure.add_hline(y=100, line_dash="dot", line_color=P["line"])
    style_fig(figure, 400, hovermode="x unified")

    left, right = st.columns([3, 2])

    with left:
        show_chart(figure, key="ov_perf")

    with right:
        corr = correlation_matrix(closes, 60) if len(closes) >= 2 else None

        if corr is None or corr.empty:
            note("Select at least two assets to see how they move together.")
        else:
            labels = list(corr.columns)
            heat = go.Figure(go.Heatmap(
                z=corr.values, x=labels, y=labels, zmin=-1, zmax=1,
                colorscale=[[0, "#0f8b8d"], [0.5, P["panel"]], [1, P["brand"]]],
                text=[[f"{v:.2f}" for v in row] for row in corr.values], texttemplate="%{text}",
                textfont=dict(size=11), showscale=False,
                hovertemplate="%{y} / %{x}: %{z:.2f}<extra></extra>",
            ))
            heat.update_yaxes(autorange="reversed")
            heat.update_xaxes(tickangle=-40)
            style_fig(heat, 400, margin=dict(l=8, r=8, t=8, b=8))
            show_chart(heat, key="ov_corr")

    st.caption(
        "Left: each line starts at 100, so you compare growth rather than price. Right: correlation of daily "
        "returns over the last 60 common trading days. Values near +1 move together (concentration risk), "
        "values near 0 or below diversify."
    )


def render(watchlist: list[str]) -> None:
    page_head("Market overview", "Signals, movers and relative performance across your watchlist.")

    with st.spinner("Loading market data..."):
        batch = get_batch(ALL_TICKERS, "1y")

    rows, missing = [], []

    for name in watchlist:
        row = screen_row(name, ASSETS[name], CLASS_OF[name], batch.get(ASSETS[name]))

        if row:
            rows.append(row)
        else:
            missing.append(name)

    if not rows:
        note(
            "No market data could be loaded. Yahoo Finance may be limiting requests or your watchlist is empty. "
            "Wait a minute and use Refresh data in the sidebar.",
            "warn",
        )
        return

    section("Signal screener", f"{len(rows)} assets, daily data")

    classes = ["All"] + [c for c in ASSET_CLASSES if any(r["class"] == c for r in rows)]
    c1, c2 = st.columns([3, 1.2])
    chosen_class = c1.radio("Asset class", classes, horizontal=True, key="ov_class")
    sort_label = c2.selectbox("Sort by", list(SORTS), key="ov_sort")

    shown = [r for r in rows if chosen_class == "All" or r["class"] == chosen_class]
    key, descending = SORTS[sort_label]
    shown.sort(key=key, reverse=descending)

    _screener(shown)
    st.caption(
        "Signal columns come from fixed rules on trend, momentum and RSI (see Analysis for the full breakdown). "
        "Green and red mark gains, losses and favourable or unfavourable readings. Open an asset in the Analysis "
        "page for charts and holding-period evidence."
    )

    if missing:
        st.caption(f"Not loaded ({len(missing)}): {', '.join(missing)}. Not enough data or the download failed.")

    _movers(rows)
    _performance_and_correlation(batch)
