"""The pre-trading gate (PLAN section 5): is the backtest good enough to trade this config?

Criteria (all must hold on the gate period, default the last 10 years):
  1. full-period Sharpe > 1.0, and both halves have a positive return            (one continuous backtest)
  2. >= 60% of simulated 8-session contests end positive                          (contest simulation)
  3. 5th-percentile contest max drawdown better than -1.5%                        (contest simulation)
  4. the drawdown kill fires in < 2% of simulated contests                        (contest simulation)

Contest simulation: start a fresh $100k account, flat, on every 5th session of the period and run the full
desk (plan -> risk check -> tickets -> fills, with all kill switches and a fresh peak) for 8 sessions, exactly
like 17-27 Nov. Criteria 2-4 use these runs, because the drawdown kill in a 10-year continuous run measures
from a years-old peak, which is not how the contest works.
Sharpe is reported two ways: on raw returns (T-bill income counts as return, the way most contest
leaderboards compute it) and on returns in excess of T-bills (the textbook definition). The gate uses raw,
as written in the plan; the excess figure is shown so nobody is fooled by the T-bill carry.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import backtest
from .config import Cfg


def kill_window_share(curve: pd.DataFrame, n: int = 8) -> float:
    k = (curve["mode"] == "kill_dd").astype(int).values
    if len(k) <= n:
        return float("nan")
    hits = [k[i + 1:i + n + 1].any() for i in range(len(k) - n)]
    return float(np.mean(hits))


def contests(cfg: Cfg, bars: dict, start: str, end: str | None = None, n: int = 8, step: int = 5,
             fill_lag: int = 0) -> dict:
    days = bars[cfg.universe.benchmark].index
    days = days[(days >= pd.Timestamp(start)) & (days <= pd.Timestamp(end or days[-1]))]
    rows = []
    for i in range(0, len(days) - n + 1, step):
        res = backtest.run(cfg, bars, str(days[i].date()), str(days[i + n - 1].date()), warmup=0, fill_lag=fill_lag)
        eq = pd.concat([pd.Series([float(cfg.account.start_equity)]), res["curve"]["equity"].reset_index(drop=True)])
        r = eq.pct_change().dropna()
        dd = float((eq / eq.cummax() - 1).min())
        rows.append({"start": str(days[i].date()), "ret": float(eq.iloc[-1] / eq.iloc[0] - 1), "max_dd": dd,
                     "sharpe": float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0,
                     "orders": res["orders"], "kill_dd": bool((res["curve"]["mode"] == "kill_dd").any()),
                     "kill_day": bool((res["curve"]["mode"] == "kill_day").any())})
    df = pd.DataFrame(rows)
    q = lambda c, p: round(float(np.percentile(df[c], p)), 5)
    return {"contests": len(df), "sessions": n, "step": step,
            "pct_positive": round(float((df.ret > 0).mean()), 3),
            "median_return": q("ret", 50), "p05_return": q("ret", 5), "p95_return": q("ret", 95),
            "median_max_dd": q("max_dd", 50), "p05_max_dd": q("max_dd", 5),
            "median_sharpe": round(float(df.sharpe.median()), 2), "p25_sharpe": round(float(df.sharpe.quantile(.25)), 2),
            "pct_dd_kill": round(float(df.kill_dd.mean()), 4), "pct_daily_kill": round(float(df.kill_day.mean()), 4),
            "median_orders": float(df.orders.median()), "_rows": df}


def evaluate(cfg: Cfg, bars: dict, start: str, end: str | None = None, fill_lag: int = 0) -> dict:
    res = backtest.run(cfg, bars, start, end, fill_lag=fill_lag)
    s, w = res["summary"], res["contest_windows"]
    kill = kill_window_share(res["curve"])
    c = contests(cfg, bars, start, end, fill_lag=fill_lag)
    checks = {
        "sharpe_gt_1": (s.get("sharpe") or 0) > 1.0,
        "both_halves_positive": res["first_half"]["total_return"] > 0 and res["second_half"]["total_return"] > 0,
        "contests_positive_ge_60pct": c["pct_positive"] >= 0.60,
        "p05_contest_dd_better_than_-1.5pct": c["p05_max_dd"] > -0.015,
        "dd_kill_in_lt_2pct_of_contests": c["pct_dd_kill"] < 0.02,
    }
    return {"start": start, "end": end or str(res["curve"].index[-1].date()), "fill_lag": fill_lag,
            "pass": all(checks.values()), "checks": checks,
            "summary": s, "first_half": res["first_half"], "second_half": res["second_half"],
            "contest_simulation": {k: v for k, v in c.items() if k != "_rows"},
            "windows": w, "dd_kill_window_share_continuous": round(kill, 4),
            "benchmark": res["benchmark_summary"], "benchmark_windows": res["benchmark_windows"],
            "avg_gross_risk": res["avg_gross_risk"], "orders": res["orders"],
            "risk_events": len(res["risk_events"]), "_res": res, "_contests": c["_rows"]}
