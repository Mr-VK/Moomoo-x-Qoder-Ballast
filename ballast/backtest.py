"""Daily backtest: the same plan -> risk check -> tickets path the live agents use, filled at the close.

Fill model: the live plan runs about 25 minutes before the close with marketable limit orders, so the test
fills at the close plus/minus `slippage_bps`, with `fee_per_order`. Signals at day t use data up to t only.
"""
from __future__ import annotations

import pandas as pd

from . import metrics, risk
from .config import Cfg
from .orders import apply_fills, make_tickets
from .strategy import build_plan


def run(cfg: Cfg, bars: dict[str, pd.DataFrame], start: str | None = None, end: str | None = None,
        warmup: int = 260, fill_lag: int = 0) -> dict:
    """fill_lag=0: plan on day t's bar, fill at t's close (the live desk plans ~25 min before the close on a
    near-final bar). fill_lag=1: plan on t-1's bar, fill at t's close: a pessimistic check that the edge does not
    depend on knowing the exact close."""
    bench = cfg.universe.benchmark
    dates = bars[bench].index[warmup:]
    if start:
        dates = dates[dates >= pd.Timestamp(start)]
    if end:
        dates = dates[dates <= pd.Timestamp(end)]
    closes = pd.DataFrame({s: df["close"] for s, df in bars.items()}).ffill()
    slip = cfg.execution.slippage_bps / 1e4
    bslip = cfg.execution.get("ballast_slippage_bps", cfg.execution.slippage_bps) / 1e4
    ballast = cfg.universe.ballast
    fee = cfg.execution.fee_per_order

    state = risk.new_state(cfg)
    cash, pos = float(cfg.account.start_equity), {}
    eq_rows, trades, modes = [], [], []
    prev_eq = cash
    all_days = bars[bench].index
    for d in dates:
        px = {s: float(closes.at[d, s]) for s in closes.columns if pd.notna(closes.at[d, s])}
        eq = cash + sum(q * px.get(s, 0) for s, q in pos.items())
        mode, state, notes = risk.update_mode(cfg, state, eq, d, prev_close_equity=prev_eq)
        sig_day = d if not fill_lag else all_days[all_days.get_loc(d) - fill_lag]
        plan = build_plan(cfg, bars, sig_day, mode=mode, mr_state=state["mr"])
        state["mr"] = plan.mr_state
        tickets = make_tickets(cfg, str(d.date()), plan.weights, pos, cash, px, plan.reasons)
        ok, _ = risk.check_orders(cfg, tickets, pos, cash, px, mode)
        sl = lambda s: bslip if s == ballast else slip
        fills = [{"symbol": t["symbol"], "side": t["side"], "qty": t["qty"],
                  "price": px[t["symbol"]] * (1 + sl(t["symbol"]) if t["side"] == "BUY" else 1 - sl(t["symbol"]))}
                 for t in ok]
        pos, cash = apply_fills(pos, cash, fills, fee)
        trades += [{**f, "day": str(d.date())} for f in fills]
        eq = cash + sum(q * px.get(s, 0) for s, q in pos.items())
        gross = sum(q * px.get(s, 0) for s, q in pos.items() if s != cfg.universe.ballast) / eq
        eq_rows.append({"date": d, "equity": eq, "gross_risk": gross, "mode": mode})
        if mode != "normal":
            modes.append({"day": str(d.date()), "mode": mode, "notes": notes})
        prev_eq = eq

    curve = pd.DataFrame(eq_rows).set_index("date")
    b = closes.loc[curve.index, bench]
    bench_curve = cfg.account.start_equity * b / b.iloc[0]
    half = len(curve) // 2
    cash_px = closes.loc[curve.index, cfg.universe.ballast] if cfg.universe.ballast in closes else None
    S = lambda e: metrics.summary(e, cash_px)
    return {
        "curve": curve, "benchmark": bench_curve, "trades": trades, "risk_events": modes,
        "summary": S(curve["equity"]),
        "first_half": S(curve["equity"].iloc[:half + 1]),
        "second_half": S(curve["equity"].iloc[half:]),
        "benchmark_summary": S(bench_curve),
        "contest_windows": metrics.windows(curve["equity"], 8),
        "benchmark_windows": metrics.windows(bench_curve, 8),
        "avg_gross_risk": round(float(curve["gross_risk"].mean()), 3),
        "orders": len(trades),
    }
