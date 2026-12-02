"""Reusable interface components built on the design system."""

from __future__ import annotations

import base64

import plotly.graph_objects as go
import streamlit as st

from core.analytics import (
    ACT_THRESHOLD,
    DOMINANCE_MARGIN,
    FAVOURABLE_WIN_RATE,
    MAX_POSITION_WEIGHT,
    MIN_MEDIAN_RETURN_PCT,
    signal_strength_label,
)
from core.assets import STRIP
from ui.theme import FONT_MONO, FONT_SANS, P, esc, fmt_pct, fmt_price, render, show_chart, tone

STANCE_CLS = {"BUY": "t-up", "SELL": "t-down", "WATCH": "t-accent"}
STANCE_TAG = {"BUY": "tag-buy", "SELL": "tag-sell", "WATCH": "tag-watch"}

# --------------------------------------------------
# PAGE FURNITURE
# --------------------------------------------------


def topbar(updated: str) -> None:
    render(
        "<div class='topbar'>"
        "<div class='brand'>AI Market Analyst<span>Research terminal</span></div>"
        f"<div class='topbar-meta'>Yahoo Finance data, may be delayed &nbsp;|&nbsp; Loaded {esc(updated)}</div>"
        "</div>"
    )


def market_strip(quotes: dict) -> None:
    cells = ""

    for label, ticker, mode, invert in STRIP:
        quote = quotes.get(ticker)

        if not quote:
            value, delta, cls = "&ndash;", "", "t-flat"
        else:
            value = f"{quote['last']:,.2f}" if mode == "abs" or quote["last"] >= 10 else fmt_price(quote["last"])
            change = quote["pct"] if mode == "pct" else quote["abs"]
            cls = tone(change, invert)

            if mode == "pct":
                delta = fmt_pct(change)
            else:
                sign = "+" if change > 0 else "&minus;" if change < 0 else ""
                delta = f"{sign}{abs(change):.2f}"

        cells += (
            f"<div class='strip-item'><div class='strip-label'>{esc(label)}</div>"
            f"<div class='strip-row'><span class='strip-value'>{value}</span>"
            f"<span class='strip-delta {cls}'>{delta}</span></div></div>"
        )

    render(f"<div class='strip'>{cells}</div>")


def page_head(title: str, sub: str = "") -> None:
    render(f"<div class='page-title'>{esc(title)}</div><div class='page-sub'>{esc(sub)}</div>")


def section(title: str, note: str = "") -> None:
    render(
        f"<div class='section'><div class='section-title'>{esc(title)}</div>"
        f"<div class='section-note'>{esc(note)}</div></div>"
    )


def note(text: str, kind: str = "") -> None:
    """A quiet message box. kind: '', 'warn', 'good' or 'info'. `text` may contain HTML."""
    render(f"<div class='note {kind}'>{text}</div>")


def footer() -> None:
    render(
        "<div class='footer'>AI Market Analyst is a research and educational decision-support tool. "
        "Market data comes from Yahoo Finance and may be delayed or incomplete. AI output can be wrong. "
        "Nothing here is financial advice, and past results do not predict future returns.</div>"
    )


# --------------------------------------------------
# DATA DISPLAY
# --------------------------------------------------


def kpi_strip(items: list[dict]) -> None:
    """items: dicts with label, value (HTML), optional sub (HTML), cls and big (bool)."""
    cells = ""

    for item in items:
        big = " big" if item.get("big") else ""
        sub = f"<div class='kpi-sub'>{item['sub']}</div>" if item.get("sub") else ""
        cells += (
            f"<div class='kpi'><div class='kpi-label'>{esc(item['label'])}</div>"
            f"<div class='kpi-value{big} {item.get('cls', '')}'>{item['value']}</div>{sub}</div>"
        )

    render(f"<div class='kpis'>{cells}</div>")


def data_table(columns: list[tuple], rows: list[list[str]], highlight: set | None = None) -> None:
    """columns: (title, align 'l'|'r'|'c', optional extra cell class). rows: lists of cell HTML."""
    head = "".join(f"<th class='{col[1]}'>{esc(col[0])}</th>" for col in columns)
    body = ""

    for index, row in enumerate(rows):
        cls = " class='hl'" if highlight and index in highlight else ""
        cells = "".join(
            f"<td class='{columns[i][1]} {columns[i][2] if len(columns[i]) > 2 else ''}'>{cell}</td>"
            for i, cell in enumerate(row)
        )
        body += f"<tr{cls}>{cells}</tr>"

    render(f"<div class='table-wrap'><table class='dt'><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>")


def kv_panel(title: str, pairs: list[tuple[str, str]]) -> None:
    rows = "".join(
        f"<div class='kv-row'><span class='kv-k'>{esc(label)}</span><span class='kv-v'>{value}</span></div>"
        for label, value in pairs
    )
    render(f"<div class='panel'><div class='panel-title'>{esc(title)}</div>{rows}</div>")


def text_panel(title: str, body_html: str) -> None:
    render(f"<div class='panel'><div class='panel-title'>{esc(title)}</div>{body_html}</div>")


def bullets(items: list[str]) -> str:
    return "<ul class='plain-list'>" + "".join(f"<li>{esc(item)}</li>" for item in items) + "</ul>"


def tag(text: str, kind: str = "neutral") -> str:
    return f"<span class='tag tag-{kind}'>{esc(text)}</span>"


def stance_tag(stance: str) -> str:
    kinds = {"BUY": "buy", "SELL": "sell", "WATCH": "watch"}
    return tag(stance, kinds.get(stance, "neutral"))


def strength_bar(value: float, stance: str) -> str:
    kind = {"BUY": "buy", "SELL": "sell"}.get(stance, "watch")
    width = max(0, min(100, value))
    return f"<span class='bar bar-{kind}'><i style='width:{width:.0f}%'></i></span>"


def sparkline(values: list[float], width: int = 96, height: int = 26) -> str:
    """Inline trend line, embedded as an image so it needs no fonts or scripts."""
    if len(values) < 2:
        return ""

    low, high = min(values), max(values)
    span = (high - low) or 1.0
    step = width / (len(values) - 1)
    points = " ".join(
        f"{i * step:.1f},{height - 2 - ((v - low) / span) * (height - 4):.1f}" for i, v in enumerate(values)
    )
    colour = P["up"] if values[-1] >= values[0] else P["down"]
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' viewBox='0 0 {width} {height}'>"
        f"<polyline fill='none' stroke='{colour}' stroke-width='1.5' stroke-linejoin='round' points='{points}'/></svg>"
    )
    encoded = base64.b64encode(svg.encode()).decode()
    return f"<img class='spark' width='{width}' height='{height}' alt='' src='data:image/svg+xml;base64,{encoded}'/>"


# --------------------------------------------------
# BUY / SELL SIGNAL GAUGES
# --------------------------------------------------

BUY_STEPS = ["#dcefe5", "#b4dcc7", "#6fb894", "#0a7347"]
SELL_STEPS = ["#f6d9d5", "#eab1aa", "#d4776e", "#b42318"]


def _gauge(value: float, title: str, steps: list[str], colour: str) -> go.Figure:
    figure = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        number={"font": {"size": 38, "color": colour, "family": FONT_MONO}, "valueformat": ".0f"},
        title={"text": title, "font": {"size": 11, "color": P["muted"], "family": FONT_SANS}},
        gauge={
            "axis": {"range": [0, 100], "tickvals": [0, 25, 50, 75, 100],
                     "tickcolor": P["muted"], "tickfont": {"size": 10, "color": P["muted"]}},
            "bar": {"color": "rgba(0,0,0,0)", "thickness": 0},
            "bgcolor": P["panel"],
            "borderwidth": 0,
            "steps": [{"range": [i * 25, (i + 1) * 25], "color": c} for i, c in enumerate(steps)],
            "threshold": {"line": {"color": P["brand"], "width": 5}, "thickness": 0.85, "value": value},
        },
    ))
    figure.update_layout(
        paper_bgcolor=P["panel"], font=dict(family=FONT_SANS), height=220,
        margin=dict(l=28, r=28, t=44, b=6),
    )
    return figure


def signal_panel(sig: dict | None, key_prefix: str) -> None:
    """Two gauges (buy and sell pressure), the resulting stance and the reasoning behind it."""
    if not sig:
        note("Not enough price history for the signal gauges. Use a period of 3 months or longer.")
        return

    stance, buy, sell = sig["stance"], sig["buy_strength"], sig["sell_strength"]
    left, right = st.columns(2)

    with left:
        show_chart(_gauge(buy, "BUY PRESSURE", BUY_STEPS, P["up"]), key=f"{key_prefix}_buy")
        if stance == "BUY":
            note(
                f"<strong>{signal_strength_label(buy)}</strong> buy signal. Suggested allocation: up to "
                f"<strong>{sig['buy_allocation_pct']}%</strong> of the portfolio."
            )
        else:
            note(f"{signal_strength_label(buy)} buy pressure. No allocation suggested.")

    with right:
        show_chart(_gauge(sell, "SELL PRESSURE", SELL_STEPS, P["down"]), key=f"{key_prefix}_sell")
        if stance == "SELL":
            note(
                f"<strong>{signal_strength_label(sell)}</strong> sell signal. Consider trimming about "
                f"<strong>{sig['trim_existing_position_pct']}%</strong> of an existing position."
            )
        else:
            note(f"{signal_strength_label(sell)} sell pressure. No selling suggested.")

    st.write("")
    kpi_strip([
        {"label": "Signal", "value": stance, "cls": STANCE_CLS[stance], "big": True},
        {"label": "Buy pressure", "value": f"{buy:.0f}", "sub": signal_strength_label(buy)},
        {"label": "Sell pressure", "value": f"{sell:.0f}", "sub": signal_strength_label(sell)},
        {"label": "Volatility factor", "value": f"x{sig['volatility_factor']:.1f}", "sub": esc(sig["volatility_reading"])},
    ])
    st.caption(sig["reason"])

    with st.expander("How this signal is built"):
        rows = []
        for driver in sig["drivers"]:
            if driver["buy_points"] >= 0.5:
                effect = f"<span class='mono t-up'>+{driver['buy_points']:.0f} buy</span>"
            elif driver["sell_points"] >= 0.5:
                effect = f"<span class='mono t-down'>+{driver['sell_points']:.0f} sell</span>"
            else:
                effect = "<span class='mono t-flat'>no effect</span>"
            rows.append([f"<span class='name'>{esc(driver['name'])}</span>", esc(driver["reading"]), effect])

        data_table([("Factor", "l"), ("Reading", "l"), ("Effect", "r")], rows)
        st.caption(
            "Trend counts for 45 points, momentum 35 and RSI extremes 20. Buy and sell pressure are scored "
            "separately, so conflicting readings raise both gauges and resolve to WATCH. A side needs at least "
            f"{ACT_THRESHOLD} points and a {DOMINANCE_MARGIN}-point lead to trigger BUY or SELL. Allocation is the "
            f"volatility-scaled cap (maximum {int(MAX_POSITION_WEIGHT * 100)}%) multiplied by signal strength. "
            "Technical readings only."
        )


# --------------------------------------------------
# HOLDING PERIOD
# --------------------------------------------------


def _rate_cls(value: float, good: float, warn: float) -> str:
    return "t-up" if value >= good else "t-warn" if value >= warn else "t-down"


def holding_panel(study: dict | None, advice: str = "") -> None:
    if not study or "rows" not in study:
        note("Not enough price history for a holding-period study (about 1 year of daily data is needed).")
        if advice:
            text_panel("AI view on holding period", f"<p class='prose'>{esc(advice)}</p>")
        return

    suggested, stats, stop = study["suggested_holding"], study["suggested_stats"], study["early_exit"]

    items = [{
        "label": "If you buy, hold for about",
        "value": esc(suggested or "No reliable period"),
        "cls": "t-up" if suggested else "t-warn",
        "big": True,
    }]
    if suggested:
        items += [
            {"label": "Historical win rate", "value": f"{stats['win_rate_pct']:.0f}%"},
            {"label": "Median return", "value": fmt_pct(stats["median_return_pct"], 1)},
        ]
    if stop:
        items.append({"label": "Early exit level", "value": f"{stop['stop_loss_pct']}% below", "sub": f"{stop['stop_price']:,}"})
    kpi_strip(items)

    if suggested:
        basis = (
            f"days when the asset was in the same trend as today ({study['current_trend']})"
            if study["suggested_basis"] == "same_trend" else "all past days"
        )
        st.caption(f"{study['verdict']} Based on {basis}, using {study['history_years']} years of daily data.")
    else:
        st.caption(study["verdict"])

    rows, picked = [], set()
    for index, row in enumerate(study["rows"]):
        same = row["same_trend"]
        same_cell = (
            f"<span class='mono {_rate_cls(same['win_rate_pct'], FAVOURABLE_WIN_RATE, 50)}'>"
            f"{fmt_pct(same['median_return_pct'], 1)} / {same['win_rate_pct']:.0f}%</span>"
            if same else "<span class='muted'>not enough data</span>"
        )
        median_cls = ("t-up" if row["median_return_pct"] >= MIN_MEDIAN_RETURN_PCT
                      else "t-warn" if row["median_return_pct"] > 0 else "t-down")
        bad = row["bad_case_return_pct"]
        bad_cls = "t-down" if bad <= -15 else "t-warn" if bad <= -5 else "t-flat"

        if row["horizon"] == suggested:
            picked.add(index)

        rows.append([
            f"<span class='name'>{esc(row['horizon'])}</span>",
            f"<span class='mono {median_cls}'>{fmt_pct(row['median_return_pct'], 1)}</span>",
            f"<span class='mono {_rate_cls(row['win_rate_pct'], FAVOURABLE_WIN_RATE, 50)}'>{row['win_rate_pct']:.0f}%</span>",
            f"<span class='mono {bad_cls}'>{fmt_pct(bad, 1)}</span>",
            same_cell,
            f"<span class='mono muted'>{row['windows']:,}</span>",
        ])

    data_table(
        [("Hold for", "l"), ("Median return", "r"), ("Win rate", "r"), ("Bad case (worst 10%)", "r"),
         (f"Same trend as today ({study['current_trend'] or 'n/a'}): median / win rate", "r"), ("Windows", "r")],
        rows, highlight=picked,
    )

    if stop:
        st.caption(
            f"Early exit: consider selling before the planned period ends if the price closes below "
            f"{stop['stop_price']:,} ({stop['rule']}) or the signal turns to SELL."
        )

    if advice:
        text_panel("AI view on holding period", f"<p class='prose'>{esc(advice)}</p>")

    st.caption(
        study["criteria"] + " Every past day counts as a possible purchase day, so windows overlap and the evidence "
        "is weaker than the counts suggest. Results use adjusted prices and ignore trading costs, taxes and "
        "slippage. Past results do not predict future returns."
    )
