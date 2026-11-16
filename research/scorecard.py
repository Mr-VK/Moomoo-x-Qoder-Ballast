"""Score candidate strategies with the real engine: one 10-year run + 502 simulated 8-session contests each.

Usage: python research/scorecard.py  -> reports/backtest/scorecard.json
Score (0-100), built for this contest (25% of judging is risk-adjusted return over 8 sessions):
  30% share of contests positive, 25% median in-contest Sharpe, 25% 5th-percentile contest drawdown,
  20% 10-year Sharpe over T-bills. Each metric is scaled between a floor and a ceiling (see SCALE).
"""
import copy, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ballast import config, data, gate  # noqa: E402
from ballast.config import symbols  # noqa: E402

OFF = {"dip_sleeves.0.enabled": False, "dip_sleeves.1.enabled": False}
TREND = {"trend.enabled": True, "regime.high_vol_scale": 0.5, "regime.benchmark_below_sma_scale": 0.5}
CANDS = [
    ("ETF trend, 7% vol (first plan)", "ETF", {**OFF, **TREND}),
    ("ETF trend, 5% vol, 40% max", "ETF", {**OFF, **TREND, "portfolio.target_vol_annual": 0.05, "portfolio.max_gross_risk": 0.4}),
    ("ETF dip-buy, 3 x 6%", "ETF", {"dip_sleeves.0.enabled": False, "dip_sleeves.1.enabled": True}),
    ("Stock dip-buy, 10 x 3% (DEFAULT)", "Stocks", {}),
    ("Stock dip-buy, 10 x 2% (conservative)", "Stocks", {"dip_sleeves.0.weight": 0.02}),
    ("Stock dip-buy + ETF dip-buy", "Mixed", {"dip_sleeves.1.enabled": True}),
    ("Stock dip-buy + ETF trend 4%", "Mixed", {"trend.enabled": True, "portfolio.target_vol_annual": 0.04, "portfolio.max_gross_risk": 0.5}),
    ("Stock dip-buy 10 x 3%, 10 bps costs (stress)", "Stress", {"execution.slippage_bps": 10}),
    ("Stock dip-buy 10 x 3%, next-day signal (stress)", "Stress", {"__lag": 1}),
]
SCALE = {"pos": (0.5, 0.8), "csharpe": (0.0, 4.0), "p05dd": (-0.03, -0.005), "exsr": (0.0, 1.0)}
W = {"pos": 0.30, "csharpe": 0.25, "p05dd": 0.25, "exsr": 0.20}
START = "2016-11-14"


def setp(d, path, v):
    ks = path.split(".")
    for k in ks[:-1]:
        d = d[int(k)] if k.isdigit() else d[k]
    d[ks[-1]] = v


def bars_for(cfg):
    prox = cfg.backtest.proxies
    b = data.load_all("data/bars", symbols(cfg) + list(prox.values()))
    for t, p in prox.items():
        b = data.splice(b, t, p)
    return b


def job(c):
    name, group, o = c
    cfg = copy.deepcopy(dict(config.load()))
    lag = o.get("__lag", 0)
    for k, v in o.items():
        if k != "__lag":
            setp(cfg, k, v)
    cfg = config.Cfg(cfg)
    g = gate.evaluate(cfg, bars_for(cfg), START, None, lag)
    eq = g["_res"]["curve"]["equity"]
    r = eq.pct_change().dropna()
    yr = ((1 + r).resample("YE").prod() - 1)
    mo = ((1 + r).resample("ME").prod() - 1)
    cs = g["contest_simulation"]
    rows = g["_contests"]
    return {"name": name, "group": group, "pass": g["pass"], "checks": g["checks"],
            "sharpe": g["summary"]["sharpe"], "exsr": g["summary"]["sharpe_excess"], "cagr": g["summary"]["cagr"],
            "vol": g["summary"]["ann_vol"], "mdd": g["summary"]["max_drawdown"],
            "pos": cs["pct_positive"], "cmed": cs["median_return"], "p05": cs["p05_return"], "p95": cs["p95_return"],
            "p05dd": cs["p05_max_dd"], "csharpe": cs["median_sharpe"], "kill": cs["pct_dd_kill"],
            "orders": cs["median_orders"], "months_up": float((mo > 0).mean()),
            "years": {str(k.year): round(float(v), 4) for k, v in yr.items()},
            "equity": [[str(d.date()), round(float(x), 1)] for d, x in eq.iloc[::5].items()],
            "contest_returns": [round(float(x), 5) for x in rows["ret"]]}


def score(x):
    tot = 0.0
    for k, w in W.items():
        lo, hi = SCALE[k]
        tot += w * min(max((x[k] - lo) / (hi - lo), 0), 1)
    return round(100 * tot, 1)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(job, CANDS))
    for x in res:
        x["score"] = score(x)
    out = Path("reports/backtest/scorecard.json")
    out.write_text(json.dumps({"start": START, "weights": W, "scale": SCALE, "results": res}, default=str))
    for x in sorted(res, key=lambda x: -x["score"]):
        print(f"{x['score']:5.1f} {x['name']:48} pass={x['pass']} SR {x['sharpe']:.2f} exSR {x['exsr']:.2f} "
              f"pos {x['pos']:.0%} med {x['cmed']:+.2%} p05dd {x['p05dd']:+.2%} cSR {x['csharpe']:.2f} orders {x['orders']}")
