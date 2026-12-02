"""Paper portfolio: practise with simulated money and see the risk of your own decisions."""

from __future__ import annotations

import streamlit as st

from core.analytics import MAX_POSITION_WEIGHT
from core.assets import ASSETS
from core.data import get_batch
from core.tracker import (
    STARTING_CASH,
    execute_buy,
    execute_sell,
    load_portfolio,
    reset_portfolio,
    save_portfolio,
    valuation,
)
from ui.components import data_table, kpi_strip, note, page_head, section, tag
from ui.theme import esc, fmt_pct, fmt_price, num, tone
from ui.theme import render as html_out

ALL_TICKERS = tuple(ASSETS.values())


def _latest_prices() -> dict:
    prices = {}
    for ticker, frame in get_batch(ALL_TICKERS, "1y").items():
        close = frame["Close"].dropna()
        if len(close):
            prices[ticker] = float(close.iloc[-1])
    return prices


def _positions_table(valued: dict) -> None:
    if not valued["rows"]:
        note("No open positions. Make a paper trade below to get started.", "info")
        return

    rows = []
    for r in valued["rows"]:
        rows.append([
            f"<span class='name'>{esc(r['name'])}</span><span class='sub'>{esc(r['ticker'])}</span>",
            f"<span class='mono'>{r['shares']:,.4f}</span>",
            f"<span class='mono'>{fmt_price(r['avg_cost'])}</span>",
            f"<span class='mono'>{fmt_price(r['last'])}</span>",
            f"<span class='mono'>{r['value']:,.2f}</span>",
            num(r["pnl"], 2, sign=True),
            num(r["pnl_pct"], pct=True),
            f"<span class='bar bar-watch'><i style='width:{min(100, r['weight_pct']):.0f}%'></i></span> "
            f"<span class='mono muted'>{r['weight_pct']:.1f}%</span>",
        ])
    data_table(
        [("Asset", "l"), ("Shares", "r"), ("Avg cost", "r"), ("Last", "r"), ("Value", "r"), ("P&L", "r"),
         ("P&L %", "r"), ("Weight", "l")],
        rows,
    )


def _trade_form(portfolio: dict, valued: dict, prices: dict) -> None:
    section("Trade", "Executes at the latest available close")

    c1, c2, c3, c4 = st.columns([2.2, 1, 1.4, 1])
    action = c2.radio("Action", ["Buy", "Sell"], horizontal=True, key="pf_action")

    if action == "Buy":
        name = c1.selectbox("Asset", list(ASSETS), key="pf_buy_asset", format_func=lambda n: f"{n}  ({ASSETS[n]})")
        ticker = ASSETS[name]
        amount = c3.number_input("Amount (USD)", min_value=0.0, value=1000.0, step=500.0, key="pf_amount")
        shares = None
    else:
        held = {r["name"]: r["ticker"] for r in valued["rows"]}
        if not held:
            c1.selectbox("Asset", ["Nothing held"], key="pf_sell_none")
            note("You do not hold any assets to sell yet.")
            return
        name = c1.selectbox("Asset", list(held), key="pf_sell_asset")
        ticker = held[name]
        position = portfolio["positions"][ticker]
        shares = c3.number_input(
            "Shares to sell", min_value=0.0, max_value=float(position["shares"]),
            value=float(position["shares"]), step=1.0, key=f"pf_shares_{ticker}",
        )
        amount = None

    price = prices.get(ticker)
    with c4:
        html_out(
            "<div class='eyebrow'>Price</div>"
            f"<div class='mono' style='font-size:19px;padding-top:6px'>{fmt_price(price)}</div>"
        )

    # Risk check before buying: warn when one position would dominate the portfolio
    if action == "Buy" and price and valued["equity"] > 0 and amount:
        existing = next((r["value"] for r in valued["rows"] if r["ticker"] == ticker), 0.0)
        share_after = (existing + amount) / valued["equity"]
        if share_after > MAX_POSITION_WEIGHT:
            note(
                f"This would make {esc(name)} about <strong>{share_after * 100:.0f}%</strong> of the portfolio. "
                f"The rule-based sizing cap is {int(MAX_POSITION_WEIGHT * 100)}% per position. "
                "Concentration is the most common way a portfolio loses money.",
                "warn",
            )

    if st.button("Execute paper trade", type="primary", key="pf_execute"):
        if not price:
            st.session_state["pf_msg"] = (False, "No price is available for this asset right now.")
        elif action == "Buy":
            st.session_state["pf_msg"] = execute_buy(portfolio, name, ticker, price, amount)
        else:
            st.session_state["pf_msg"] = execute_sell(portfolio, ticker, price, shares)

        if st.session_state["pf_msg"][0]:
            save_portfolio(portfolio)

        st.rerun()


def _history_table(portfolio: dict) -> None:
    trades = portfolio["trades"][:20]

    if not trades:
        return

    section("Trade history", f"Latest {len(trades)} trades")
    rows = []
    for t in trades:
        realised = t.get("realised")
        rows.append([
            f"<span class='mono'>{esc(t['time'].replace('T', ' ')[:16])}</span>",
            tag(t["action"], "buy" if t["action"] == "BUY" else "sell"),
            f"<span class='name'>{esc(t['name'])}</span>",
            f"<span class='mono'>{t['shares']:,.4f}</span>",
            f"<span class='mono'>{fmt_price(t['price'])}</span>",
            f"<span class='mono'>{t['amount']:,.2f}</span>",
            num(realised, 2, sign=True) if realised is not None else "&ndash;",
        ])
    data_table(
        [("Time (UTC)", "l"), ("Action", "l"), ("Asset", "l"), ("Shares", "r"), ("Price", "r"), ("Amount", "r"),
         ("Realised P&L", "r")],
        rows,
    )


def render() -> None:
    page_head("Paper portfolio", f"Practise with simulated money (start: {STARTING_CASH:,.0f} USD). Nothing here is a real trade.")

    message = st.session_state.pop("pf_msg", None)
    if message:
        note(esc(message[1]), "good" if message[0] else "warn")

    portfolio = load_portfolio()

    with st.spinner("Loading prices..."):
        prices = _latest_prices()

    valued = valuation(portfolio, prices)

    kpi_strip([
        {"label": "Equity", "value": f"{valued['equity']:,.2f}"},
        {"label": "Total return", "value": fmt_pct(valued["total_return_pct"]), "cls": tone(valued["total_return_pct"])},
        {"label": "Cash", "value": f"{valued['cash']:,.2f}", "sub": f"{valued['cash_weight_pct']:.0f}% of equity"},
        {"label": "Invested", "value": f"{valued['invested']:,.2f}"},
        {"label": "Unrealised P&L", "value": f"{valued['unrealised_pnl']:+,.2f}", "cls": tone(valued["unrealised_pnl"])},
        {"label": "Realised P&L", "value": f"{valued['realised_pnl']:+,.2f}", "cls": tone(valued["realised_pnl"])},
    ])

    section("Positions", f"{len(valued['rows'])} open")
    _positions_table(valued)

    _trade_form(portfolio, valued, prices)
    _history_table(portfolio)

    with st.expander("Reset portfolio"):
        st.caption("Deletes all positions and trade history and restores the starting cash.")
        confirm = st.checkbox("I understand this cannot be undone", key="pf_confirm")
        if st.button("Reset portfolio", key="pf_reset", disabled=not confirm):
            reset_portfolio()
            st.session_state["pf_msg"] = (True, "Portfolio reset.")
            st.rerun()

    st.caption(
        "Paper trades fill at the latest daily close, with no commissions, spread or slippage, so real results "
        "would be somewhat worse. The portfolio is saved in the data folder of this project."
    )
