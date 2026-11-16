"""16 Nov: organisers signalled returns matter more (moomoo part 55%). Test bigger, still rule-based versions.

Lab only (vectorized, close-to-close, 5 bps per side). Leveraged ETFs are synthetic: 3x the underlying's daily
return minus 1%/yr fees (daily-reset approximation; real products also have borrow/spread drag).
"""
exec(open("research/exp1.py").read().split("# benchmarks")[0])
exec("def dipbuy" + open("research/exp1.py").read().split("def dipbuy")[1].split("w_dip =")[0])

def ext(name, r):
    s = stats(r, rf); eq = (1 + r).cumprod().values
    w = np.array([eq[i + 8] / eq[i] - 1 for i in range(len(eq) - 8)])
    print(fmt(name, s, f"| 8d mean {w.mean():+.2%} p95 {np.percentile(w,95):+.2%}"), flush=True)
    return r

def run(w, cost=5):
    r, _ = simulate(w, Rx, rf, cost); return r[r.index >= start]

# synthetic 3x ETFs
lev = {"UPRO": "SPY", "TQQQ": "QQQ", "TNA": "IWM", "TECL": "XLK", "FAS": "XLF"}
Rx = R.copy()
for k, u in lev.items():
    Rx[k] = 3 * R[u] - 0.01 / 252
for k, u in lev.items():
    C[k] = C[u]; sma200[k] = sma200[u]           # signals on the underlying

print("--- benchmarks")
ext("SPY", run(pd.DataFrame({"SPY": 1.0}, index=C.index), 0))
ext("TQQQ synthetic hold", run(pd.DataFrame({"TQQQ": 1.0}, index=C.index), 0))
print("--- stock dip-buy, bigger slices (rest in T-bills)")
for slot in (0.03, 0.05, 0.08, 0.10):
    ext(f"stock dip 10x{slot:.0%}", run(dipbuy(stocks, slot, 10, 5)))
print("--- leveraged index dip-buy (signal on the underlying, RSI2<10, above 200d, SPY up)")
for slot, mx in ((0.15, 3), (0.20, 3), (0.25, 2)):
    ext(f"lev dip {mx}x{slot:.0%}", run(dipbuy(list(lev), slot, mx, 10)))
print("--- combos")
for s_slot, l_slot in ((0.05, 0.15), (0.06, 0.20), (0.08, 0.15)):
    w = dipbuy(stocks, s_slot, 10, 5).join(dipbuy(list(lev), l_slot, 2, 10))
    ext(f"stock 10x{s_slot:.0%} + lev 2x{l_slot:.0%}", run(w))

print("--- short mirror: stocks below 200d, RSI2>95, SPY below 200d (short 5%, exit close<SMA5 or 5d)")
r2 = rsi(C[stocks]); sma5 = C[stocks].rolling(5).mean()
ent = ((r2 > 95) & (C[stocks] < sma200[stocks]) & (~spy_up).values[:, None]).values
ex = (C[stocks] < sma5).values
n, m = ent.shape; pos = np.zeros(m, bool); age = np.zeros(m); W = np.zeros((n, m))
for i in range(n):
    age[pos] += 1; out = pos & (ex[i] | (age >= 5)); pos[out] = False; age[out] = 0
    free = 10 - pos.sum(); cand = np.where(ent[i] & ~pos)[0]
    if free > 0 and len(cand):
        cand = cand[np.argsort(-r2.values[i, cand])][:free]; pos[cand] = True; age[cand] = 0
    W[i, pos] = -0.05
ws = pd.DataFrame(W, index=C.index, columns=stocks)
ext("short mirror 10x5%", run(ws, 8))
print("short-mirror days active:", int((ws.abs().sum(axis=1)[ws.index >= start] > 0).sum()))
