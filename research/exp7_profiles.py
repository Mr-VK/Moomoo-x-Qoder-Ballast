exec(open("research/exp6_aggressive.py").read().split('print("--- benchmarks")')[0])
for s_slot, l_slot, lm in ((0.08, 0.15, 1), (0.10, 0.20, 2)):
    w = dipbuy(stocks, s_slot, 10, 5).join(dipbuy(list(lev), l_slot, lm, 10))
    r = ext(f"stock 10x{s_slot:.0%} + lev {lm}x{l_slot:.0%}", run(w))
    print("   2025-26 8d:", end=" ")
    rr = r[r.index >= "2025-01-01"]; eq=(1+rr).cumprod().values; ww=np.array([eq[i+8]/eq[i]-1 for i in range(len(eq)-8)])
    print(f"mean {ww.mean():+.2%} pos {(ww>0).mean():.0%} p05 {np.percentile(ww,5):+.2%} best {ww.max():+.2%}")
