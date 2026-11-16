import sys; sys.path.insert(0, 'research')
from lab import *
C = load_panel(["data/bars", "data/stocks"])
H = load_panel(["data/bars", "data/stocks"], "high"); L = load_panel(["data/bars", "data/stocks"], "low")
C = C[C.index >= "2007-06-01"]; H = H.reindex_like(C); L = L.reindex_like(C)
R = C.pct_change(fill_method=None)
rf = cash_series(C)
etf = "SPY QQQ IWM DIA GLD TLT XLK XLF XLE XLV XLP XLU XLY XLI".split()
stocks = [s for s in C.columns if s not in etf + ["SGOV", "BIL", "SHV"]]
start = "2016-11-14"
sma200 = C.rolling(200).mean(); vol20 = np.log(C).diff().rolling(20).std() * ANN
spy_up = (C["SPY"] > sma200["SPY"])

def report(name, w, cost=5, lag=0):
    r, t = simulate(w, R, rf, cost, lag)
    r = r[r.index >= start]
    s = stats(r, rf)
    print(fmt(name, s, f"turn/day {t[t.index>=start].mean():.2f} avg_gross {w.reindex(r.index).sum(axis=1).mean():.2f}"), flush=True)
    return r

# benchmarks
report("SPY buy&hold", pd.DataFrame({"SPY": 1.0}, index=C.index), 0)
ew = (C[stocks].notna()).astype(float); ew = ew.div(ew.sum(axis=1), axis=0)
report("EW 144 stocks (biased)", ew, 0)

# 1. ETF trend approx (daily)
def trend(universe, top, target, gross, cap, mom_lb=63, reb=1):
    mom = C[universe] / C[universe].shift(mom_lb) - 1
    elig = (C[universe] > sma200[universe]) & (mom > 0)
    score = (mom / vol20[universe]).where(elig)
    rank = score.rank(axis=1, ascending=False)
    pick = (rank <= top)
    w = (1 / vol20[universe]).where(pick).fillna(0)
    w = w.div(w.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    if reb > 1:
        mask = np.arange(len(w)) % reb == 0
        w = w.where(pd.Series(mask, index=w.index), np.nan).ffill()
    w = vol_target(w[w.index >= "2016-01-01"], R, target, gross)
    return w.clip(upper=cap)
w_etf = trend(etf, 5, 0.07, 0.6, 0.2); report("ETF trend 7%", w_etf)
w_stk = trend(stocks, 10, 0.07, 0.6, 0.1, 126, 5); report("Stock mom top10 wkly 7%", w_stk)
w_stk2 = trend(stocks, 20, 0.07, 0.6, 0.06, 126, 5); report("Stock mom top20 wkly 7%", w_stk2)
w_mix = trend(etf + stocks, 10, 0.07, 0.6, 0.12, 126, 5); report("ETF+stock mom top10 wkly", w_mix)

# 2. stock dip-buy, RSI2<10 above 200d, exit close > 5d SMA or 5 days
def dipbuy(universe, slot=0.05, maxpos=10, rsi_in=10, hold=5, trend_gate=True):
    r2 = rsi(C[universe]); sma5 = C[universe].rolling(5).mean()
    entry = (r2 < rsi_in) & (C[universe] > sma200[universe])
    if trend_gate: entry = entry & spy_up.values[:, None]
    ent = entry.values; ex = (C[universe] > sma5).values
    n, m = ent.shape; pos = np.zeros(m, bool); age = np.zeros(m); W = np.zeros((n, m))
    score = r2.values
    for i in range(n):
        age[pos] += 1
        out = pos & (ex[i] | (age >= hold))
        pos[out] = False; age[out] = 0
        free = maxpos - pos.sum()
        if free > 0:
            cand = np.where(ent[i] & ~pos)[0]
            if len(cand):
                cand = cand[np.argsort(score[i, cand])][:free]
                pos[cand] = True; age[cand] = 0
        W[i, pos] = slot
    return pd.DataFrame(W, index=C.index, columns=universe)
w_dip = dipbuy(stocks); report("Stock dip-buy 10x5%", w_dip, 5); report("Stock dip-buy 10x5% lag1", w_dip, 5, 1)
w_dip_e = dipbuy(["SPY","QQQ","IWM","DIA"], 0.15, 3); report("Index dip-buy 3x15%", w_dip_e)
