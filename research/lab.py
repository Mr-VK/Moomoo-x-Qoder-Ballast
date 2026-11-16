"""Fast vectorized research lab (not the live engine). Weights decided at close t earn returns of t+1.

Used to compare candidate sleeves quickly on 10 years of daily data; the winner is then implemented in the
engine (ballast/strategy.py) and re-tested with the full plan -> risk -> tickets backtest.
"""
from __future__ import annotations

import glob
import os

import numpy as np
import pandas as pd

ANN = np.sqrt(252)


def load_panel(folders: list[str], field="close", min_rows=300) -> pd.DataFrame:
    out = {}
    for f in folders:
        for p in glob.glob(os.path.join(f, "*.csv")):
            s = os.path.basename(p)[:-4]
            df = pd.read_csv(p, parse_dates=["date"]).set_index("date")
            if len(df) >= min_rows:
                out[s] = df[field]
    return pd.DataFrame(out).sort_index()


def cash_series(closes: pd.DataFrame) -> pd.Series:
    sg, bil = closes["SGOV"], closes["BIL"]
    r = bil.pct_change()
    r[sg.notna()] = sg.pct_change()[sg.notna()]
    return r.fillna(0)


def simulate(w: pd.DataFrame, rets: pd.DataFrame, rf: pd.Series, cost_bps: float | pd.Series = 5, lag: int = 0):
    """w: target risk weights at close t (rows sum <= 1); remainder earns rf. Returns daily portfolio returns."""
    w = w.reindex(rets.index).fillna(0)
    if lag:
        w = w.shift(lag).fillna(0)
    held = w.shift(1).fillna(0)                      # weights held over day t (set at t-1 close)
    gross = (held * rets.fillna(0)).sum(axis=1) + (1 - held.sum(axis=1)) * rf
    turn = (w - w.shift(1).fillna(0)).abs()
    c = cost_bps / 1e4
    cost = (turn * c).sum(axis=1) if np.isscalar(cost_bps) else (turn * c).sum(axis=1)
    return gross - cost, turn.sum(axis=1)


def stats(r: pd.Series, rf: pd.Series, n=8) -> dict:
    r = r.dropna()
    eq = (1 + r).cumprod()
    dd = eq / eq.cummax() - 1
    x = r - rf.reindex(r.index).fillna(0)
    half = len(r) // 2
    win_ret, win_dd = [], []
    e = eq.values
    for i in range(len(e) - n):
        seg = e[i:i + n + 1] / e[i]
        win_ret.append(seg[-1] - 1)
        win_dd.append((seg / np.maximum.accumulate(seg) - 1).min())
    win_ret, win_dd = np.array(win_ret), np.array(win_dd)
    m = (1 + r).resample("ME").prod() - 1
    y = (1 + r).resample("YE").prod() - 1
    return {"cagr": eq.iloc[-1] ** (252 / len(r)) - 1, "vol": r.std() * ANN,
            "sharpe": r.mean() / r.std() * ANN, "sh_ex": x.mean() / x.std() * ANN,
            "mdd": dd.min(), "h1": (1 + r.iloc[:half]).prod() - 1, "h2": (1 + r.iloc[half:]).prod() - 1,
            "w_pos": (win_ret > 0).mean(), "w_med": np.median(win_ret), "w_p05": np.percentile(win_ret, 5),
            "w_p05dd": np.percentile(win_dd, 5), "w_kill": (win_dd <= -0.025).mean(),
            "m_pos": (m > 0).mean(), "y_pos": (y > 0).mean(), "worst_m": m.min(), "worst_y": y.min()}


def fmt(name, s, extra=""):
    return (f"{name:28} cagr {s['cagr']:6.2%} vol {s['vol']:5.2%} SR {s['sharpe']:4.2f} exSR {s['sh_ex']:4.2f} "
            f"mdd {s['mdd']:6.2%} | 8d pos {s['w_pos']:.0%} med {s['w_med']:+.2%} p05 {s['w_p05']:+.2%} "
            f"p05dd {s['w_p05dd']:+.2%} kill {s['w_kill']:.1%} | mon+ {s['m_pos']:.0%} yr+ {s['y_pos']:.0%} "
            f"worstM {s['worst_m']:+.1%} {extra}")


# ---------- signals ----------
def rsi(c: pd.DataFrame, n=2):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def vol_target(w: pd.DataFrame, rets: pd.DataFrame, target: float, cap_gross: float, lb=60):
    """Scale each day's weights so ex-ante portfolio vol (lb-day covariance) hits target; cap gross."""
    out = w.copy() * 0.0
    R = rets.fillna(0)
    for i, d in enumerate(w.index):
        row = w.loc[d]
        nz = row[row > 0]
        if nz.empty or i < lb:
            continue
        cov = R.iloc[i - lb + 1:i + 1][nz.index].cov().values * 252
        pv = np.sqrt(max(nz.values @ cov @ nz.values, 1e-12))
        k = min(target / pv, cap_gross / nz.sum())
        out.loc[d, nz.index] = nz * k
    return out
