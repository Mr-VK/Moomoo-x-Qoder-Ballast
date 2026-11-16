"""Performance metrics on a daily equity series."""
from __future__ import annotations

import numpy as np
import pandas as pd


def summary(equity: pd.Series, cash: pd.Series | None = None) -> dict:
    """`cash`: price series of the T-bill ETF; when given, also report Sharpe on returns in excess of cash."""
    equity = equity.dropna()
    r = equity.pct_change().dropna()
    if len(r) < 2:
        return {"days": len(r)}
    ann = np.sqrt(252)
    dd = equity / equity.cummax() - 1
    vol = r.std() * ann
    down = r[r < 0].std() * ann if (r < 0).sum() > 1 else np.nan
    total = equity.iloc[-1] / equity.iloc[0] - 1
    cagr = (1 + total) ** (252 / len(r)) - 1
    ex = None
    if cash is not None:
        rf = cash.reindex(equity.index).ffill().pct_change().reindex(r.index).fillna(0)
        x = r - rf
        ex = round(float(x.mean() / x.std() * ann), 3) if x.std() > 0 else None
    return {
        "days": int(len(r)),
        "total_return": round(float(total), 5),
        "cagr": round(float(cagr), 5),
        "ann_vol": round(float(vol), 5),
        "sharpe": round(float(r.mean() / r.std() * ann), 3) if r.std() > 0 else None,
        "sharpe_excess": ex,
        "sortino": round(float(r.mean() * 252 / down), 3) if down and down > 0 else None,
        "max_drawdown": round(float(dd.min()), 5),
        "calmar": round(float(cagr / abs(dd.min())), 3) if dd.min() < 0 else None,
        "pct_days_up": round(float((r > 0).mean()), 3),
        "worst_day": round(float(r.min()), 5),
        "best_day": round(float(r.max()), 5),
    }


def windows(equity: pd.Series, n: int = 8) -> dict:
    """Every n-session window in history: how often it ended up, and how bad it got. n=8 = contest length."""
    equity = equity.dropna()
    rets, dds = [], []
    for i in range(len(equity) - n):
        w = equity.iloc[i:i + n + 1]
        rets.append(w.iloc[-1] / w.iloc[0] - 1)
        dds.append((w / w.cummax() - 1).min())
    if not rets:
        return {}
    rets, dds = np.array(rets), np.array(dds)
    return {"windows": len(rets), "sessions": n,
            "pct_positive": round(float((rets > 0).mean()), 3),
            "median_return": round(float(np.median(rets)), 5),
            "p05_return": round(float(np.percentile(rets, 5)), 5),
            "p95_return": round(float(np.percentile(rets, 95)), 5),
            "median_max_dd": round(float(np.median(dds)), 5),
            "p05_max_dd": round(float(np.percentile(dds, 5)), 5),
            "pct_hit_drawdown_kill": round(float((dds <= -0.025).mean()), 4)}
