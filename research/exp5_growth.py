"""Growth ("fund") profile research: can a rules-based, long-only, unleveraged desk match or beat SPY over 5 and 10
years with smaller drawdowns? Lab simulator, 5 bps per side. Stock lists are today's names (survivorship bias)."""
exec(open("research/exp3.py").read().split('cands = {')[0])
def yearly(r): return (1 + r).resample("YE").prod() - 1
def show(k, w, cost=5):
    r = run(w, cost); s = stats(r, rf); y = yearly(r); spy = yearly(run(pd.DataFrame({"SPY": 1.0}, index=C.index), 0))
    beat = (y.values[1:-1] > spy.reindex(y.index).values[1:-1]).mean()
    l5 = (1 + r[r.index >= "2021-11-13"]).prod() ** (1/5) - 1
    print(f"{k:42} 10y {s['cagr']:6.1%}/yr 5y {l5:6.1%}/yr vol {s['vol']:5.1%} SR {s['sharpe']:.2f} mdd {s['mdd']:6.1%} worstY {s['worst_y']:+.1%} beatSPY yrs {beat:.0%} gross {w.reindex(r.index).sum(axis=1).mean():.2f}", flush=True)
    return r
up = lambda s: (C[s] > sma200[s]).astype(float)
show("SPY buy&hold", pd.DataFrame({"SPY": 1.0}, index=C.index), 0)
show("QQQ buy&hold", pd.DataFrame({"QQQ": 1.0}, index=C.index), 0)
show("SPY trend (200d) else T-bills", pd.DataFrame({"SPY": up("SPY")}))
show("QQQ trend (200d) else T-bills", pd.DataFrame({"QQQ": up("QQQ")}))
show("50/50 SPY+QQQ trend", pd.DataFrame({"SPY": 0.5 * up("SPY"), "QQQ": 0.5 * up("QQQ")}))
dip = dipbuy(stocks, 0.03, 10, 5)
core = pd.DataFrame({"SPY": 0.35 * up("SPY"), "QQQ": 0.35 * up("QQQ")})
show("core 70% SPY/QQQ trend + dip 10x3", core.join(dip).fillna(0))
core2 = pd.DataFrame({"SPY": 0.4 * up("SPY"), "QQQ": 0.4 * up("QQQ")})
show("core 80% SPY/QQQ trend + dip 10x2", core2.join(dipbuy(stocks, 0.02, 10, 5)).fillna(0))
mom = trend(stocks, 20, 0.15, 1.0, 0.08, 126, 5).reindex(C.index).fillna(0)
show("stock momentum top20, 15% vol, 100% max", mom)
show("momentum top20 50% + core 50% + dip", (mom * 0.5).join(core * (0.5/0.7)).fillna(0).join(dipbuy(stocks, 0.02, 10, 5), rsuffix="_d").fillna(0))
