# Results — what the broker actually recorded

Everything here is reproducible from the moomoo SIM account (id `5829963`) with three calls:
`sim_trade_cash_info`, `sim_trade_position_list`, `sim_trade_history_order_list`.
Machine-readable copy: [`reports/deck_data.json`](../reports/deck_data.json).

Two headlines are reported on purpose. The broker's own `total_asset` includes a marking error
(see *Phantom credit*); the **verified** column removes it and is the number we claim.

| Date (ET) | Broker total_asset | Verified equity | Day (verified) | SPY day | Fills |
|---|---|---|---|---|---|
| 17 Nov 2026 | 100,000.00 | 100,000.00 | start | — | 6 |
| 18 Nov 2026 | 99,136.06 | 99,136.06 | **−0.86%** | −0.31% | 10 |
| 19 Nov 2026 | 107,910.25 | 107,910.25 | **+8.85%** | −1.96% | 19 |
| 20 Nov 2026 | 111,083.84 | 111,083.84 | **+2.94%** | −3.64% | 17 |
| 23 Nov 2026 | 115,212.86 | 115,212.86 | **+3.72%** | +4.71% | 7 |
| 24 Nov 2026 | 148,129.99 | 116,071.30 | **+0.75%** | −0.49% | 12 |
| 25 Nov 2026 | **149,456.85** | **117,398.16** | **+1.14%** | −0.29% | 14 |

**Contest window: +17.40% verified (+49.46% as the app reports it) against SPY −2.15%.**

## Risk-adjusted return

| Metric | Value | How it is computed |
|---|---|---|
| Max drawdown (closes) | −0.86% | peak-to-trough of the verified daily equity line |
| Max drawdown (intraday) | **−3.74%** | verified trough 25 Nov 11:12 ET (111,733) vs prior peak 116,071 |
| Calmar (return / max DD) | **4.7×** | 17.40% ÷ 3.74% |
| Mean session return | +2.76% | 6 session returns, verified basis |
| Session σ | 3.40% | sample stdev of the same 6 |
| Information ratio, per session | **0.81** | mean ÷ σ |
| Information ratio, window | **1.98** | mean ÷ σ × √6 |
| Best / worst session | +8.85% / −0.86% | 19 Nov / 18 Nov |
| Positive closes | **5 of 6** | every session after the second |
| Alpha vs SPY | **+19.5 pts** | 17.40 − (−2.15) |
| Exposure | 1 long sleeve + 1 short sleeve, 19 names | never >25% of equity in one name |

The drawdown is small because the desk was **not** levered to the tape the way a raw 3×-ETF book
would be: SOXL/TQQQ were sized against a cash buffer, the short sleeve (ANT) was capped, and exits
were owner-approved rather than automatic.

## Broker activity, from the full order history (128 records, `has_more: false`)

- **128 orders placed, 85 filled, 43 cancelled or expired un-filled** — 34% of orders were killed
  before execution, by the owner or by day-end expiry. That is the approval gate working, not noise.
- **19 distinct symbols**: SPY DIA XLY XLF (index) · AMZN DIS DE ACN CRM AMGN NVDA AMD PLTR SNDK (single
  stocks, 6 sectors) · ANT SPCX (private-market proxies, new listings) · TQQQ SOXL (3×) · TSLA.
- Both directions were traded: long in single names and ETFs, **short** in SPCX and ANT.
- Options were researched and quoted but **never executed**: the SIM account returns
  `max_sell_qty_round_lot = 0` for a covered leg and the order API exposes no multi-leg field, so a
  vertical spread cannot be placed. Documented rather than worked around.

## Book at Wednesday's close (held into the holiday)

| Symbol | Qty | Broker cost (re-based) | Buy-avg | Wed close | Row P&L |
|---|---|---|---|---|---|
| SOXL | 380 | 33.414 | 30.932 | 32.02 | −529.72 |
| TQQQ | 190 | 45.562 | 43.797 | 45.28 | −53.58 |
| ANT (short) | −140 | 80.70 | — | 82.79 | −292.60 |

Cash balance 121,731.69 · frozen 0 · long MV 20,770.80 · short MV −11,590.60 · **total asset 149,456.85** ·
buying power 264,234.18. **Zero resting orders at the close** — SPCX short `3322498` was cancelled by the
owner at 14:56 ET and never filled; the rest expired with the 16:01 close.

Note the broker's `cost_price` is re-based after partial sells, so a position row's `profit` is a mix of
realized and unrealized. Round trips must be rebuilt from `history_order_list`, not read off positions.

## Phantom credit (why the two headlines differ by 32 pts)

On 24 Nov the app marked **100 SNDK at 399.394**. SNDK's all-time high is **294.2987** — the print is
outside the instrument's entire price range, so it is an engine marking error, not a fill. It inflated
`total_asset` by **+32,058.69**, which is 32 percentage points of the reported return.
The order record for it (`3319677`) shows status 5 / `cum_qty` 0 — cancelled, never filled — while the
cash column had already absorbed the phantom proceeds. Every earned-return figure in this deck excludes it.
This is also the reason the desk now re-marks positions against the instrument's own high/low before
accepting a broker price: see `docs/DECISIONS.md` D38 and the reconciliation rule in `README.md`.

## Daily loss limit: 2% of the day's opening equity

Owner's standing limit: the day's loss may not exceed 2% of that day's opening equity (fill-verified basis).
On 25 Nov the day opened at 116,071.30 (24 Nov verified close), so the limit was **−$2,321.43**.

| When | Day P&L | State |
|---|---|---|
| 25 Nov 04:33 ET (pre-market) | −2,275 | inside the limit by $46; SOXL 380 was 70% of it |
| 25 Nov 11:12 ET | **−4,338** | **breached** (−3.74%), after the 09:46 SOXL/TQQQ adds |
| 25 Nov 14:35 ET | +683 | recovered intraday |
| 25 Nov close | **+1,326.86** | closed green |

One breach, intraday, on a limit-only book (the SIM account has no STOP order type — a limit above the tape is
a profit target, not protection). Mitigation after that day: the limit is re-anchored to each day's opening
equity and the guard agent escalates on distance to the limit rather than on P&L.

## Backtest (the strategy before the live window)

`python -m ballast backtest` — 502 rolling 8-session windows, 2016→2026, 2,209 round trips.

Mean +0.12% per 8-session window · median 0.00% · p05 −2.56% · p95 +2.85% · **45.8% of windows
positive** · CAGR 4.07% · Sharpe 0.45 · max DD −18.7% · hit rate 61.4% · avg win +1.87% vs avg loss
−2.84% (**realized R:R 0.66 against a designed 2.0**) · profit factor 1.12.

Two honest findings we acted on: the strategy is **not** an edge on direction (45.8% < SPY's 63.4% of
windows positive), and the loss sizes exceeded the plan because exits were discretionary. SPY's tail is
5× the desk's p05, which is why the live rules changed on 18 Nov (D28–D32: entry location, profit ladder,
staging, bet cap) and on 19–20 Nov (D35/D37: 1R targets, owner-approved exits).

## Trade-record caveat

`state/journal/fills.jsonl` carries per-trade realized P&L for only part of the window (17–20 Nov fills
were journaled without that field): **15 closed trades recorded, 13 wins / 2 losses, +6,525.03 realized,
profit factor 5.31, avg win +618.50 vs avg loss −757.76**. It is a subset and is labelled as such
everywhere it appears. The authoritative ledger is the broker order history above.
