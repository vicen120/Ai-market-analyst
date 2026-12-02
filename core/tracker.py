"""
Track record of past recommendations and the paper-trading ledger.

The track record answers the question that matters most for this tool: do the calls
(from the AI and from the rule-based signal) actually beat doing nothing?
Everything here is plain files and pandas, with no Streamlit, so it is easy to test.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from core.analytics import strip_tz

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
LOG_PATHS = [DATA_DIR / "recommendations_log.jsonl", ROOT / "recommendations_log.jsonl"]
PORTFOLIO_FILE = DATA_DIR / "paper_portfolio.json"
STARTING_CASH = 100_000.0
FORWARD_DAYS = (5, 21)   # trading days after a call used for fixed-horizon results

DIRECTION = {"BUY": 1, "SELL": -1}


# --------------------------------------------------
# TRACK RECORD
# --------------------------------------------------

def load_log() -> pd.DataFrame:
    """All logged analyses, newest first. Bad lines are skipped."""
    rows = []

    for path in LOG_PATHS:
        if not path.exists():
            continue

        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()

            if not line:
                continue

            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    if not rows:
        return pd.DataFrame()

    log = pd.DataFrame(rows)

    if "timestamp_utc" not in log or "price_at_call" not in log:
        return pd.DataFrame()

    log["timestamp"] = pd.to_datetime(log["timestamp_utc"], utc=True, errors="coerce").dt.tz_localize(None)
    log["price_at_call"] = pd.to_numeric(log["price_at_call"], errors="coerce")
    log = log.dropna(subset=["timestamp", "price_at_call"])
    log = log.drop_duplicates(subset=["timestamp_utc", "ticker"])

    return log.sort_values("timestamp", ascending=False).reset_index(drop=True)


def _direction(label) -> int:
    return DIRECTION.get(str(label).upper(), 0)


def evaluate_calls(log: pd.DataFrame, histories: dict, benchmark: pd.DataFrame | None) -> pd.DataFrame:
    """What happened to each call: return since the call, benchmark return, fixed-horizon returns."""
    bench = None

    if benchmark is not None and not benchmark.empty and "Close" in benchmark:
        bench = strip_tz(benchmark["Close"].dropna())

    rows = []

    for _, call in log.iterrows():
        history = histories.get(call["ticker"])

        if history is None or history.empty:
            continue

        close = strip_tz(history["Close"].dropna())
        entry = float(call["price_at_call"])

        if close.empty or entry <= 0:
            continue

        call_day = call["timestamp"].normalize()
        last = float(close.iloc[-1])
        ret = (last / entry - 1) * 100

        bench_ret = None
        if bench is not None and len(bench):
            base = bench.asof(call["timestamp"])
            if base == base and base > 0:
                bench_ret = float((bench.iloc[-1] / base - 1) * 100)

        after = close[close.index > call_day]
        forward = {
            f"r{n}": float((after.iloc[n - 1] / entry - 1) * 100) if len(after) >= n else None
            for n in FORWARD_DAYS
        }

        rows.append({
            "date": call["timestamp"],
            "asset": call.get("asset"),
            "ticker": call["ticker"],
            "ai": str(call.get("recommendation", "")).upper(),
            "conviction": call.get("conviction"),
            "signal": str(call.get("signal_stance", "") or "").upper(),
            "entry": entry,
            "last": last,
            "ret_pct": ret,
            "bench_pct": bench_ret,
            "days": (close.index[-1] - call_day).days,
            "ai_dir": _direction(call.get("recommendation")),
            "sig_dir": _direction(call.get("signal_stance")),
            **forward,
        })

    return pd.DataFrame(rows)


def summarise(evals: pd.DataFrame, min_days: int = 0) -> list[dict]:
    """Hit rate and average result for the AI and for the rule-based signal."""
    summary = []

    for label, column in (("AI recommendation", "ai_dir"), ("Rule-based signal", "sig_dir")):
        scored = evals[(evals[column] != 0) & (evals["days"] >= min_days)] if not evals.empty else evals

        if scored.empty:
            summary.append({"model": label, "calls": 0})
            continue

        result = scored[column] * scored["ret_pct"]
        relative = (scored[column] * (scored["ret_pct"] - scored["bench_pct"])).dropna()

        summary.append({
            "model": label,
            "calls": int(len(scored)),
            "buys": int((scored[column] == 1).sum()),
            "sells": int((scored[column] == -1).sum()),
            "hit_rate": float((result > 0).mean() * 100),
            "avg_result": float(result.mean()),
            "avg_vs_benchmark": float(relative.mean()) if len(relative) else None,
            "avg_benchmark": float(scored["bench_pct"].dropna().mean()) if scored["bench_pct"].notna().any() else None,
        })

    return summary


# --------------------------------------------------
# PAPER PORTFOLIO
# --------------------------------------------------

def _new_portfolio() -> dict:
    return {
        "cash": STARTING_CASH,
        "positions": {},
        "trades": [],
        "realised_pnl": 0.0,
        "created": datetime.now(timezone.utc).isoformat(timespec="minutes"),
    }


def load_portfolio() -> dict:
    try:
        portfolio = json.loads(PORTFOLIO_FILE.read_text(encoding="utf-8"))
        return {**_new_portfolio(), **portfolio}
    except Exception:
        return _new_portfolio()


def save_portfolio(portfolio: dict) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    PORTFOLIO_FILE.write_text(json.dumps(portfolio, indent=2), encoding="utf-8")


def reset_portfolio() -> dict:
    portfolio = _new_portfolio()
    save_portfolio(portfolio)
    return portfolio


def _record(portfolio: dict, action: str, name: str, ticker: str, price: float, shares: float, **extra) -> None:
    portfolio["trades"].insert(0, {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "action": action,
        "name": name,
        "ticker": ticker,
        "price": price,
        "shares": shares,
        "amount": price * shares,
        **extra,
    })


def execute_buy(portfolio: dict, name: str, ticker: str, price: float, amount: float) -> tuple[bool, str]:
    if price <= 0:
        return False, "No valid price is available for this asset."
    if amount <= 0:
        return False, "Enter an amount greater than zero."
    if amount > portfolio["cash"] + 1e-9:
        return False, f"Not enough cash. Available: {portfolio['cash']:,.2f}."

    shares = amount / price
    position = portfolio["positions"].get(ticker, {"name": name, "shares": 0.0, "avg_cost": 0.0})
    total_shares = position["shares"] + shares
    position["avg_cost"] = (position["shares"] * position["avg_cost"] + amount) / total_shares
    position["shares"] = total_shares
    position["name"] = name

    portfolio["positions"][ticker] = position
    portfolio["cash"] -= amount
    _record(portfolio, "BUY", name, ticker, price, shares)

    return True, f"Bought {shares:,.4f} {name} at {price:,.2f}."


def execute_sell(portfolio: dict, ticker: str, price: float, shares: float) -> tuple[bool, str]:
    position = portfolio["positions"].get(ticker)

    if not position:
        return False, "You do not hold this asset."
    if price <= 0:
        return False, "No valid price is available for this asset."
    if shares <= 0:
        return False, "Enter a number of shares greater than zero."
    if shares > position["shares"] + 1e-9:
        return False, f"You only hold {position['shares']:,.4f} shares."

    shares = min(shares, position["shares"])
    realised = (price - position["avg_cost"]) * shares

    portfolio["cash"] += price * shares
    portfolio["realised_pnl"] += realised
    position["shares"] -= shares

    if position["shares"] < 1e-9:
        del portfolio["positions"][ticker]

    _record(portfolio, "SELL", position["name"], ticker, price, shares, realised=realised)

    return True, f"Sold {shares:,.4f} {position['name']} at {price:,.2f}. Realised P&L: {realised:+,.2f}."


def valuation(portfolio: dict, prices: dict) -> dict:
    """Mark the portfolio to the latest prices."""
    rows = []
    invested_value = 0.0

    for ticker, position in portfolio["positions"].items():
        last = prices.get(ticker) or position["avg_cost"]
        value = last * position["shares"]
        cost = position["avg_cost"] * position["shares"]
        invested_value += value
        rows.append({
            "name": position["name"],
            "ticker": ticker,
            "shares": position["shares"],
            "avg_cost": position["avg_cost"],
            "last": last,
            "value": value,
            "pnl": value - cost,
            "pnl_pct": (value / cost - 1) * 100 if cost else 0.0,
        })

    equity = portfolio["cash"] + invested_value

    for row in rows:
        row["weight_pct"] = row["value"] / equity * 100 if equity else 0.0

    rows.sort(key=lambda row: row["value"], reverse=True)
    unrealised = sum(row["pnl"] for row in rows)

    return {
        "rows": rows,
        "equity": equity,
        "cash": portfolio["cash"],
        "invested": invested_value,
        "unrealised_pnl": unrealised,
        "realised_pnl": portfolio["realised_pnl"],
        "total_return_pct": (equity / STARTING_CASH - 1) * 100,
        "cash_weight_pct": portfolio["cash"] / equity * 100 if equity else 100.0,
    }
