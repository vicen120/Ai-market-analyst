"""Track record: how did past calls perform compared with the market?"""

from __future__ import annotations

import streamlit as st

from core.assets import ASSETS, BENCHMARK
from core.data import get_history
from core.tracker import FORWARD_DAYS, evaluate_calls, load_log, summarise
from ui.components import data_table, note, page_head, section, tag
from ui.theme import esc, fmt_pct, fmt_price, num

AGE_OPTIONS = {"Any age": 0, "At least 5 days": 5, "At least 21 days": 21, "At least 63 days": 63}
MIN_CALLS_FOR_CONCLUSIONS = 30
KINDS = {"BUY": "buy", "SELL": "sell", "WATCH": "watch", "HOLD": "warn"}


def _call_tag(label: str) -> str:
    return tag(label.replace("_", " "), KINDS.get(label, "neutral")) if label else "&ndash;"


def render() -> None:
    page_head(
        "Track record",
        "Do past calls beat the market? Every analysis is logged and scored against what the price did next.",
    )

    log = load_log()

    if log.empty:
        note(
            "No analyses have been logged yet. Run an analysis in the AI Advisor page. Each one is saved here "
            "with the price at the time, and scored as the market moves.",
            "info",
        )
        return

    with st.spinner("Scoring past calls..."):
        histories = {ticker: get_history(ticker, "2y") for ticker in sorted(set(log["ticker"]))}
        evals = evaluate_calls(log, histories, get_history(ASSETS[BENCHMARK], "2y"))

    if evals.empty:
        note("Logged calls were found, but their price history could not be loaded. Try again shortly.", "warn")
        return

    age_label = st.selectbox("Score calls that are", list(AGE_OPTIONS), key="tr_age")
    summary = summarise(evals, AGE_OPTIONS[age_label])

    section("Scorecard", f"{len(evals)} logged calls, benchmark {BENCHMARK}")
    rows = []
    for item in summary:
        if not item["calls"]:
            rows.append([f"<span class='name'>{esc(item['model'])}</span>", "0", "&ndash;", "&ndash;", "&ndash;", "&ndash;"])
            continue

        hit_cls = "t-up" if item["hit_rate"] >= 55 else "t-down" if item["hit_rate"] < 45 else "t-warn"
        rows.append([
            f"<span class='name'>{esc(item['model'])}</span>",
            f"<span class='mono'>{item['calls']}</span> <span class='muted'>({item['buys']} buy, {item['sells']} sell)</span>",
            f"<span class='mono {hit_cls}'>{item['hit_rate']:.0f}%</span>",
            num(item["avg_result"], pct=True),
            num(item["avg_vs_benchmark"], pct=True),
            f"<span class='mono muted'>{fmt_pct(item['avg_benchmark'])}</span>",
        ])

    data_table(
        [("Source of call", "l"), ("Scored calls", "l"), ("Hit rate", "r"), ("Avg result", "r"),
         (f"Avg vs {BENCHMARK}", "r"), (f"{BENCHMARK} over same windows", "r")],
        rows,
    )
    st.caption(
        "Only BUY and SELL calls are scored. Result is the price move since the call, counted in the direction of the "
        "call (a SELL is right when the price falls). Hit rate is the share of scored calls with a positive result."
    )

    most = max((s["calls"] for s in summary), default=0)
    if most < MIN_CALLS_FOR_CONCLUSIONS:
        note(
            f"Only {most} scored calls so far. With fewer than {MIN_CALLS_FOR_CONCLUSIONS}, hit rates mostly reflect "
            "luck, so do not draw conclusions yet. Keep logging analyses across many assets and several market "
            "conditions.",
            "warn",
        )

    section("Every logged call", f"Fixed-horizon results appear after {FORWARD_DAYS[0]} and {FORWARD_DAYS[1]} trading days")
    detail = []
    for _, e in evals.iterrows():
        result = e["ai_dir"] * e["ret_pct"] if e["ai_dir"] else None
        detail.append([
            f"<span class='mono'>{e['date'].strftime('%d %b %Y')}</span>",
            f"<span class='name'>{esc(e['asset'] or e['ticker'])}</span>",
            _call_tag(e["ai"]),
            _call_tag(e["signal"]),
            f"<span class='mono'>{fmt_price(e['entry'])}</span>",
            f"<span class='mono'>{fmt_price(e['last'])}</span>",
            num(e["ret_pct"], pct=True),
            num(result, pct=True) if result is not None else "<span class='muted'>not scored</span>",
            num(e.get("r5"), 1, pct=True),
            num(e.get("r21"), 1, pct=True),
            f"<span class='mono muted'>{int(e['days'])}d</span>",
        ])

    data_table(
        [("Date", "l"), ("Asset", "l"), ("AI call", "l"), ("Signal", "l"), ("Entry", "r"), ("Last", "r"),
         ("Move since", "r"), ("AI result", "r"), (f"{FORWARD_DAYS[0]} days", "r"), (f"{FORWARD_DAYS[1]} days", "r"),
         ("Age", "r")],
        detail,
    )
