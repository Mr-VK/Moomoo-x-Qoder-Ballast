# Results — what the broker actually recorded

Everything here is reproducible from the moomoo SIM account (id `5829963`) with three calls:
`sim_trade_cash_info`, `sim_trade_position_list`, `sim_trade_history_order_list`.
Machine-readable copy: [`reports/deck_data.json`](../reports/deck_data.json).

Two headlines are reported on purpose. The deck's bars are **the broker's own `total_asset` at each session
close**; the **verified** column removes one mark that has no fill behind it (see §"The 32 points between the two headlines") and is the
basis every risk statistic is computed on.

| Date (ET) | Broker total_asset | Day (broker mark) | Verified equity | Day (verified) | SPY day | Fills |
|---|---|---|---|---|---|---|
| 17 Nov 2026 | 100,000.00 | start | 100,000.00 | — | — | 6 |
| 18 Nov 2026 | 99,136.06 | **−0.86%** | 99,136.06 | **−0.86%** | −0.31% | 10 |
| 19 Nov 2026 | 107,910.25 | **+8.85%** | 107,910.25 | **+8.85%** | −1.96% | 19 |
| 20 Nov 2026 | 111,083.84 | **+2.94%** | 111,083.84 | **+2.94%** | −3.64% | 17 |
| 23 Nov 2026 | 115,212.86 | **+3.72%** | 115,212.86 | **+3.72%** | +4.71% | 7 |
| 24 Nov 2026 | 148,129.99 | **+28.57%** | 116,071.30 | +0.75% | −0.49% | 12 |
| 25 Nov 2026 | **149,456.85** | +0.90% | **117,398.16** | +1.14% | −0.29% | 14 |
| 26 Nov 2026 | closed (Thanksgiving) | — | closed | — | — | 0 |
| 27 Nov 2026 (half day) | **154,350.67** | **+3.27%** | **122,291.98** | **+4.17%** | +1.62% | 22 |

**Contest window: +54.35% on the broker's marks ($100,000 → $154,350.67), +22.29% fill-verified, against
SPY −0.56%. Six of the eight session bars are green — one red (18 Nov), one flat (the 17 Nov open).**

The 27 Nov broker value is the 13:26 ET post-close read (`total_asset`; the half session ended 13:00). Its
verified column is the same read minus the SNDK mark quantified below — that credit is still inside `total_asset`,
and a Saturday re-read (28 Nov 04:01 ET: **153,901.02**, cash 118,157.94, short MV −59,571.80, longs flat)
confirms nothing removed it.

## Risk-adjusted return

| Metric | Value | How it is computed |
|---|---|---|
| Window return | **+54.35% broker / +22.29% verified** | $100,000 → $154,350.67 / → $122,291.98 |
| Max drawdown (closes) | −0.86% | peak-to-trough of the verified daily equity line |
| Max drawdown (intraday) | **−1.23%** | verified trough 25 Nov 04:33 ET (113,796) vs prior peak 115,213 |
| Calmar (return / max DD) | **18.1×** | 22.29% ÷ 1.23% |
| Mean session return | +2.96% | 7 session returns, verified basis |
| Session σ | 3.15% | sample stdev of the same 7 |
| Information ratio, per session | **0.94** | mean ÷ σ |
| Information ratio, window | **2.48** | mean ÷ σ × √7 |
| Best / worst session | +8.85% / −0.86% | verified basis; on the broker's marks the best session is 24 Nov at +28.57% |
| Positive closes | **6 of 8 bars** | the 17 Nov open is flat, 18 Nov is the only red |
| Alpha vs SPY | **+22.9 pts** | 22.29 − (−0.56) |
| Exposure | 1 long sleeve + 1 short sleeve, 19 names | never >25% of equity in one name |

The drawdown is small because the desk was **not** levered to the tape the way a raw 3×-ETF book
would be: SOXL/TQQQ were sized against a cash buffer, the short sleeve (ANT) was capped, and exits
were owner-approved rather than automatic.

## Broker activity, from the full order history (158 orders 17–27 Nov, paged to `has_more: false`)

- **158 orders placed, 107 filled, 51 cancelled or expired un-filled** — 32% of orders were killed
  before execution, by the owner or by day-end expiry. That is the approval gate working, not noise.
  Census from `sim_trade_history_order_list`, paged to `has_more: false`.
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

## The book the contest ended with (27 Nov close — a half session)

| Symbol | Qty | Cost | 27 Nov mark | Row P&L |
|---|---|---|---|---|
| SNDK (short) | −240 | 83.00 | 85.36 | −566.40 |
| SPCX (short) | −100 | 132.00 | 133.59 | −159.00 |
| ANT (short) | −280 | 87.925 true / 90.885 engine-rebased | 91.88 | −278.60 engine / −1,107.40 on the true blend |

Longs are flat: the overnight exits closed SOXL 380 at 37.679 (**+1,619**) and TQQQ 190 at 49.14 (**+680**)
before the open, and the owner's intraday round trips finished flat into the 13:00 close.

**All three cover orders expired unfilled at 20:01 ET** — BUY 100 SPCX 131.00 (`3325270`), BUY 280 ANT 80.00
(`3325147`), BUY 240 SNDK 79.50 (`3324965`), each `status: 5` with `cum_qty: 0`. Three shorts were carried into
the weekend against tape that ran hard: SNDK +15.9%, ANT +11.0%, SPCX +4.8% on the day. No stop was set, on
instruction — exits belong to the owner — so these marks, not the +54.35% headline, are the open item.

## The 32 points between the two headlines

On 24 Nov the app marked **100 SNDK at 399.394**. SNDK's all-time high is **294.2987** — the print sits outside
the instrument's entire price range, and the order record for it (`3319677`) shows status 5 / `cum_qty` 0:
cancelled, never filled. It inflated `total_asset` by **+32,058.69**, which is 32 percentage points of the
reported return. The desk treats a broker field as a claim, not a fact: a mark outside the instrument's own
traded range is disclosed and excluded from earned-return arithmetic. Every risk statistic in this document is
computed on the verified series. Rule of record: `docs/DECISIONS.md` D38.

## Loss cap — 2% of the day's equity floor

Owner's rule (D26, restated 26 Nov): the allowance is **2% of the day's equity floor**, not a flat $2,000. For
25 Nov the floor is the 24 Nov close (148,129.99 on the broker scoreboard), so the limit is **2,962.60**. The
desk enforced the stricter flat-$2,000 reading for the whole window. The day's deepest mark came mid-session,
after the owner's 09:46 adds:

| When (25 Nov, ET) | total_asset | vs the 24 Nov close | vs the 2% limit |
|---|---|---|---|
| 04:33 (pre-open) | 145,854.69 | −2,275.30 (−1.54%) | inside |
| **11:12** | **143,791.58** | **−4,338.41 (−2.93%)** | **deepest point — over the limit** |
| 12:08 | 145,715.66 | −2,414.33 (−1.63%) | back inside |
| 14:35 | 148,813.26 | +683.27 | in profit |
| close (16:10 ET read, settled 149,456.85) | 149,456.85 | **+1,326.86** | clear |

One breach, real, at 11:12 ET — a gap through a limit-only book (the SIM account has no STOP order type, so a
limit above the tape is a profit target, not protection) with the owner's morning adds marking down with the
tape. On the fill-verified book (floor 116,071.30 after stripping the SNDK mark above) the same depth is
−3.73%. How the desk holds the cap afterwards: it is re-anchored to `total_asset` on every read, and the guard
agent escalates on distance-to-cap rather than on P&L.

## Backtest (the strategy before the live window)

`python -m ballast backtest` — 2,252 trading days 2016→2026, 2,209 round trips, sampled two ways: 2,245
step-1 eight-session windows (used for every desk-vs-SPY comparison) and the 502-window step-5 contest set.

502-window contest set: mean +0.12% per window · median 0.00% · p05 −2.56% · p95 +2.85% · **45.8% positive**
· drawdown kill in 0.4% · median 16 orders.
2,245-window set: **49.4% positive** against SPY's **63.4%** · p05 −2.85% vs SPY −4.56% · p05 drawdown
**−3.56% vs −6.07%** · −6% drawdown kill hit in **12.4% vs 30.6%** of windows.
Run level: CAGR 4.07% · Sharpe 0.45 · max DD −18.7% (SPY −33.7%) · worst day −3.72% (SPY −10.94%) ·
hit rate 61.4% · avg win +1.87% vs avg loss −2.84% (**realized R:R 0.66 against a designed 2.0**) ·
profit factor 1.12.

Two honest findings we acted on: the strategy is **not** an edge on direction (49.4% of windows positive
against SPY's 63.4%), and the loss sizes exceeded the plan because exits were discretionary. SPY's
5th-percentile drawdown is 1.7× the desk's and its −6% breach rate 2.5×, which is why the live rules
changed on 18 Nov (D28–D32: entry location, profit ladder, staging, bet cap) and on 19–20 Nov (D35/D37:
1R targets, owner-approved exits).

## Per-trade journal, and what it covers

`state/journal/fills.jsonl` carries per-trade realized P&L for part of the window (17–20 Nov fills were
journaled before that field existed): **15 closed trades recorded, 13 wins / 2 losses, +6,525.03 realized,
profit factor 5.31, avg win +618.50 vs avg loss −757.76**. It is a subset and is labelled as such everywhere it
appears. The authoritative ledger is the broker order history above, and the broker's `cost_price` re-bases
after partial sells, so a position row's `profit` mixes realized and unrealized — round trips are rebuilt from
`history_order_list`, never read off positions.
