exec(open("research/exp1.py").read().split("# benchmarks")[0])
exec("def trend" + open("research/exp1.py").read().split("def trend")[1].split("w_etf =")[0])
exec("def dipbuy" + open("research/exp1.py").read().split("def dipbuy")[1].split("w_dip =")[0])
q = lambda *a, **k: None
def run(w, cost=5, lag=0):
    r, t = simulate(w, R, rf, cost, lag); return r[r.index >= start]
regime = pd.Series(np.where(spy_up, 1.0, 0.5), index=C.index) * pd.Series(np.where(vol20["SPY"] > 0.25, 0.5, 1.0), index=C.index)
w_etf = trend(etf, 5, 0.07, 0.6, 0.2)
w_dip = dipbuy(stocks)
ra, rb = run(w_etf), run(w_dip)
print("corr ETF trend vs stock dip", round((ra - rf).corr(rb - rf), 2))
for name, a, b in [("trend .5 + dip .5", 0.5, 0.5), ("trend .6 + dip .4", .6, .4), ("trend .4 + dip .6", .4, .6), ("trend 1 + dip .5", 1, .5)]:
    w = w_etf.reindex(C.index).fillna(0).mul(a).join(w_dip.mul(b), how="outer", rsuffix="_d").fillna(0)
    # merge duplicate columns (none: ETFs vs stocks)
    for lag in (0, 1):
        r = run(w, 5, lag); print(fmt(f"{name} lag{lag}", stats(r, rf), f"gross {w.reindex(r.index).sum(axis=1).mean():.2f}"))
    wr = w.mul(regime, axis=0); r = run(wr); print(fmt(f"{name} +regime", stats(r, rf), f"gross {wr.reindex(r.index).sum(axis=1).mean():.2f}"))
print("--- dip-buy variants")
for kw in [dict(slot=0.04, maxpos=10, rsi_in=5), dict(slot=0.05, maxpos=10, rsi_in=10, hold=3), dict(slot=0.05, maxpos=10, rsi_in=10, hold=7),
           dict(slot=0.03, maxpos=15, rsi_in=10), dict(slot=0.05, maxpos=10, rsi_in=10, trend_gate=False)]:
    w = dipbuy(stocks, **kw); print(fmt("dip " + str(kw), stats(run(w), rf)), flush=True)
