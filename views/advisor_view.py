"""AI advisor: run a Gemini analysis and review the result (results persist while you browse)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import streamlit as st

from core.advisor import analyse, build_context, build_report, log_recommendation
from core.assets import ASSETS, BENCHMARK
from core.data import get_history
from core.tracker import load_log
from ui.components import (
    STANCE_CLS,
    bullets,
    data_table,
    holding_panel,
    kpi_strip,
    note,
    page_head,
    section,
    signal_panel,
    tag,
    text_panel,
)
from ui.theme import esc, fmt_price
from ui.theme import render as html_out

REC_CLS = {"BUY": "t-up", "SELL": "t-down", "HOLD": "t-warn", "WATCH": "t-accent", "DO_NOTHING": "t-flat"}
REC_TAG = {"BUY": "buy", "SELL": "sell", "HOLD": "warn", "WATCH": "watch", "DO_NOTHING": "neutral"}
SUPPORT_ASSETS = ("S&P 500", "Gold", "Bitcoin")


def _run(asset: str, articles: list) -> dict | None:
    ticker = ASSETS[asset]

    with st.spinner("Collecting prices, risk statistics, macro data and news..."):
        primary = get_history(ticker, "2y")

        if primary is None or primary.empty:
            st.error("Could not download price data for this asset.")
            return None

        market_data = {asset: primary}
        for name in SUPPORT_ASSETS:
            if name != asset:
                frame = get_history(ASSETS[name], "1y")
                if frame is not None and not frame.empty:
                    market_data[name] = frame

        context = build_context(
            asset, ticker, market_data, articles,
            history=get_history(ticker, "10y"), benchmark=get_history(ASSETS[BENCHMARK], "2y"),
        )

    with st.spinner("Gemini is analysing..."):
        try:
            result = analyse(context)
        except Exception as exc:  # shown to the user, never hidden
            st.error(f"Analysis failed: {exc}")
            return None

    log_recommendation(context, result)

    return {"context": context, "result": result, "at": datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC")}


def _agreement(rec: str, stance: str) -> None:
    ai_view = rec if rec in ("BUY", "SELL") else "WATCH"

    if ai_view == stance:
        note("The AI recommendation and the rule-based signal agree.", "good")
    else:
        note(
            f"The AI says <strong>{esc(rec.replace('_', ' '))}</strong> but the rule-based signal says "
            f"<strong>{esc(stance)}</strong>. Read the reasoning below and treat the disagreement as a reason for caution.",
            "warn",
        )


def _show(saved: dict, asset: str) -> None:
    context, result = saved["context"], saved["result"]
    data = context["data"]
    sig = data["SIGNAL"] if "stance" in data["SIGNAL"] else None
    rec, size = result["recommendation"], result["position_size_pct"]

    section("Recommendation", f"Analysed {saved['at']}")
    kpi_strip([
        {"label": "Recommendation", "value": esc(rec.replace("_", " ")), "cls": REC_CLS[rec], "big": True},
        {"label": "Conviction", "value": esc(result["conviction"].title())},
        {"label": "Time horizon", "value": esc(result["time_horizon"].title())},
        {"label": "Suggested position", "value": f"{size}%" if size > 0 else "None", "sub": "of portfolio, rule-based"},
        {"label": "Rule-based signal", "value": sig["stance"] if sig else "n/a",
         "cls": STANCE_CLS.get(sig["stance"], "") if sig else "t-flat", "big": True},
    ])

    if sig:
        _agreement(rec, sig["stance"])

    text_panel("Reasoning", f"<p class='prose'>{esc(result['reasoning'])}</p>")

    section("Evidence", "Every item cites data that was sent to the model")
    data_table(
        [("Source", "l"), ("Finding", "l", "wrap")],
        [[tag(e["source_id"], "neutral"), esc(e["claim"])] for e in result["evidence"]],
    )
    if result["removed_invalid_citations"]:
        st.caption(f"Removed citations to unknown sources: {result['removed_invalid_citations']}")

    left, right = st.columns(2)
    with left:
        text_panel("Risks", bullets(result["risks"]))
    with right:
        text_panel("Invalidation conditions", bullets(result["invalidation_conditions"]))

    section("Buy and sell signal", "Rule-based gauges that anchor the AI")
    signal_panel(sig, key_prefix="advisor")

    section("Holding period", "How long to hold after buying, if at all")
    holding_panel(data["HOLDING"] if "rows" in data["HOLDING"] else None, result.get("holding_period_advice", ""))

    if result.get("data_gaps"):
        text_panel("Data gaps", bullets(result["data_gaps"]))

    c1, c2 = st.columns([1, 3])
    c1.download_button(
        "Download report", data=build_report(context, result), file_name=f"{asset.replace(' ', '_')}_analysis.md",
        mime="text/markdown", key=f"dl_{asset}",
    )
    with st.expander("Show exactly what data was sent to Gemini"):
        st.code(json.dumps(context, indent=1, default=str), language="json")


def _previous_calls(asset: str) -> None:
    log = load_log()

    if log.empty or "asset" not in log:
        return

    mine = log[log["asset"] == asset].head(6)

    if mine.empty:
        return

    section("Previous calls", f"Logged analyses for {asset}")
    rows = []
    for _, call in mine.iterrows():
        rec = str(call.get("recommendation", "")).upper()
        stance = str(call.get("signal_stance", "") or "").upper()
        rows.append([
            f"<span class='mono'>{call['timestamp'].strftime('%d %b %Y %H:%M')}</span>",
            tag(rec.replace("_", " "), REC_TAG.get(rec, "neutral")),
            tag(stance, {"BUY": "buy", "SELL": "sell", "WATCH": "watch"}.get(stance, "neutral")) if stance else "&ndash;",
            f"<span class='mono'>{fmt_price(call['price_at_call'])}</span>",
            esc(str(call.get("time_horizon", "") or "").title()),
        ])
    data_table([("When", "l"), ("AI call", "l"), ("Signal", "l"), ("Price at call", "r"), ("Horizon", "l")], rows)
    st.caption("See the Track Record page for how these calls performed.")


def render(articles: list) -> None:
    page_head("AI advisor", "Gemini interprets prices, risk, signals, macro data and news. Python computes every number.")

    saved_results = st.session_state.setdefault("advisor_results", {})

    c1, c2 = st.columns([3, 1])
    asset = c1.selectbox("Asset to analyse", list(ASSETS), key="adv_asset", format_func=lambda n: f"{n}  ({ASSETS[n]})")
    with c2:
        html_out("<div style='height:25px'></div>")
        run = st.button("Run analysis", type="primary", key="adv_run")

    note(
        "Research and paper-trading mode only. This is not financial advice, no trades are executed and AI output "
        "can be wrong. Treat the result as one input among several.",
        "warn",
    )

    if run:
        saved = _run(asset, articles)
        if saved:
            saved_results[asset] = saved

    if asset in saved_results:
        _show(saved_results[asset], asset)
    else:
        note("Choose an asset and press Run analysis. Results stay on screen while you browse other pages.", "info")

    _previous_calls(asset)
