exec(open("research/exp3.py").read().split('cands = {')[0])
def show(k, w):
    r = run(w); print(f"{k:34} {fmt('', stats(r, rf))[29:110]} || {wstats(r)} | entries/8d {entries(w):.0f}", flush=True)
show("ETF dip 14 etfs 3x10% rsi5", dipbuy(etf, 0.10, 3, 5))
show("ETF dip 14 etfs 5x6% rsi5", dipbuy(etf, 0.06, 5, 5))
show("ETF dip 14 etfs 5x6% rsi10", dipbuy(etf, 0.06, 5, 10))
sd = dipbuy(stocks, 0.03, 10, 5)
show("stockdip10x3 + ETFdip 3x10", sd.join(dipbuy(etf, 0.10, 3, 5)))
show("stockdip10x3 + ETFdip 3x6", sd.join(dipbuy(etf, 0.06, 3, 5)))
show("stockdip10x3 + trend 2%", sd.join(trend(etf, 5, 0.02, 0.3, 0.1).reindex(C.index).fillna(0)))
show("stockdip 12x3 rsi5", dipbuy(stocks, 0.03, 12, 5))
show("stockdip 10x3 rsi3", dipbuy(stocks, 0.03, 10, 3))
show("stockdip 10x3 rsi5 cost15bp", sd) if False else None
r = run(sd, 15); print("stockdip10x3 at 15bp cost", fmt('', stats(r, rf))[29:110], wstats(r))
r = run(sd, 5, 1); print("stockdip10x3 lag1       ", fmt('', stats(r, rf))[29:110], wstats(r))
# pre-2016 (more survivorship-biased) and by-year
r = simulate(sd, R, rf, 5)[0]; r = r[r.index >= "2009-01-01"]
print("by year:", ((1 + r).resample("YE").prod() - 1).round(3).to_dict())
lc = stocks[:100]; mc = stocks[100:]
show("stockdip large caps only", dipbuy(lc, 0.03, 10, 5)); show("stockdip mid caps only", dipbuy(mc, 0.03, 10, 5))
