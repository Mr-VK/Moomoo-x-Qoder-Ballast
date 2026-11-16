"""Growth profile in the real engine vs SPY and QQQ: 10 years, 5 years, 1 year, by calendar year, and from 2008."""
import json, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ballast import config, data, backtest, metrics
from ballast.config import symbols

cfg = config.load("config/growth.yaml")
b = data.load_all("data/bars", symbols(cfg) + ["BIL"]); b = data.splice(b, "SGOV", "BIL")
out = {}
for label, start in (("10y", "2016-11-14"), ("since_2008", "2008-06-02")):
    res = backtest.run(cfg, b, start)
    eq = res["curve"]["equity"]
    px = pd.DataFrame({s: b[s]["close"] for s in ("SPY", "QQQ", "SGOV")}).reindex(eq.index).ffill()
    curves = {"Ballast Core": eq, "SPY": px.SPY / px.SPY.iloc[0] * 1e5, "QQQ": px.QQQ / px.QQQ.iloc[0] * 1e5}
    row = {}
    for k, c in curves.items():
        s = metrics.summary(c, px.SGOV)
        r = c.pct_change().dropna()
        cagr = lambda n: float((c.iloc[-1] / c[c.index >= c.index[-1] - pd.DateOffset(years=n)].iloc[0]) ** (1 / n) - 1)
        row[k] = {"cagr": s["cagr"], "vol": s["ann_vol"], "sharpe": s["sharpe"], "mdd": s["max_drawdown"],
                  "cagr_5y": cagr(5), "ret_1y": cagr(1), "years": {str(i.year): round(float(v), 4) for i, v in ((1 + r).resample("YE").prod() - 1).items()}}
        if label == "10y":
            row[k]["equity"] = [[str(d.date()), round(float(v), 1)] for d, v in c.iloc[::5].items()]
    row["Ballast Core"]["orders"] = res["orders"]; row["Ballast Core"]["avg_invested"] = res["avg_gross_risk"]
    out[label] = row
    for k, v in row.items():
        print(label, f"{k:13} {v['cagr']:6.1%}/yr 5y {v['cagr_5y']:6.1%} 1y {v['ret_1y']:+6.1%} vol {v['vol']:5.1%} SR {v['sharpe']:.2f} mdd {v['mdd']:6.1%}")
    print(label, "years Core vs SPY:", {y: (row['Ballast Core']['years'][y], row['SPY']['years'][y]) for y in row['SPY']['years']})
Path("reports/backtest/growth.json").write_text(json.dumps(out))
