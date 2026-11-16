exec(open("research/exp2.py").read().split('ra, rb = run')[0])
def wstats(r, n=8):
    a = r.values; sh = []; ret = []; rdd = []
    for i in range(len(a) - n + 1):
        seg = a[i:i + n]; e = np.cumprod(1 + seg); ret.append(e[-1] - 1)
        sd = seg.std(ddof=1); sh.append(seg.mean() / sd * ANN if sd > 0 else 0)
        dd = (e / np.maximum.accumulate(np.r_[1, e])[1:] - 1).min(); rdd.append(ret[-1] / max(-min(dd, 0), 1e-4))
    sh, ret, rdd = map(np.array, (sh, ret, rdd))
    return f"8d: pos {np.mean(ret>0):.0%} medRet {np.median(ret):+.2%} | winSharpe med {np.median(sh):5.2f} p25 {np.percentile(sh,25):5.2f} P(>2) {np.mean(sh>2):.0%} | ret/dd med {np.median(rdd):5.2f}"
def entries(w):
    e = ((w > 0) & (w.shift(1).fillna(0) == 0)).sum(axis=1); e = e[e.index >= start]
    return e.rolling(8).sum().median()
cands = {
 "SGOV only": pd.DataFrame(index=C.index),
 "SPY": pd.DataFrame({"SPY": 1.0}, index=C.index),
 "ETF trend 7%": trend(etf, 5, 0.07, 0.6, 0.2),
 "ETF trend 4%": trend(etf, 5, 0.04, 0.4, 0.15),
 "index dip 3x15%": dipbuy(["SPY","QQQ","IWM","DIA"], 0.15, 3),
 "stock dip 10x4% rsi5": dipbuy(stocks, 0.04, 10, 5),
 "stock dip 10x3% rsi5": dipbuy(stocks, 0.03, 10, 5),
 "stock dip 8x4% rsi5 h7": dipbuy(stocks, 0.04, 8, 5, 7),
}
cands["trend4 + stockdip 10x3%"] = cands["ETF trend 4%"].reindex(C.index).fillna(0).join(cands["stock dip 10x3% rsi5"])
cands["trend4 + stockdip 10x3% + idx dip"] = cands["trend4 + stockdip 10x3%"].add(cands["index dip 3x15%"].mul(0.5), fill_value=0)
for k, w in cands.items():
    r = run(w); wr = w.mul(regime, axis=0) if len(w.columns) else w
    print(f"{k:34} {fmt('', stats(r, rf))[29:110]} || {wstats(r)} | entries/8d {entries(w) if len(w.columns) else 0:.0f}", flush=True)
