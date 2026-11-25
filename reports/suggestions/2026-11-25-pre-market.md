# Ballast strategist — pre-market, 2026-11-25

Session: pre-market 08:45–09:25 ET. Open 09:30 ET. **26 Nov closed (Thanksgiving), 27 Nov half day — close 13:00 ET, plan run 12:20, no new intraday entries after 12:10.**
Account 5829963 (contest, market 100), broker equity **$145,325.20**, cash **$125,403.82**, long MV $19,917.00 (as of 2026-11-25T13:49Z / 08:49 ET).
Desk placed nothing, approved nothing, modified nothing. Every entry stays owner-gated (`execution.require_owner_approval: true`, approvals.json stale at day 2026-11-20).

## Data freshness

`python -m ballast check-data`: 165 symbols present, 0 missing — **40 files reach 2026-11-24 (39 scorable; PFE has only 6 rows), 125 files stale at 2026-11-16.**

Fresh and scorable (39): AAPL, AMD, AMZN, AVGO, BURL, COST, CVS, DE, DIA, DKS, ELV, GILD, GLD, GOOGL, HD, IWM, LLY, LOW, META, MRK, MSFT, MU, NVDA, QQQ, SPY, TJX, TLT, TQQQ, TSLA, UNH, WMT, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY.

Stale at 2026-11-16 (125): everything else in the universe — all leveraged except TQQQ (UPRO, TNA, TECL, FAS), and the names that matter for today: **MDT, ADBE, T, SCHW, CASY, UBER, AAON, MCD, EMR, GM, ITT**, plus the rest of the S&P 100/400 list.

**No idea, ticket or size in this run depends on a stale bar.** Consequences stated plainly:
- 9 of the 12 `put-scan` rows are stale-bar candidates (ADBE, T, SCHW, CASY, UBER, AAON, MCD, TLT, DIA) → not certifiable.
- MDT reported FY27Q2 on 24 Nov and sold 4.6% to 96.13 on 20.0M shares, but its bars stop at 16 Nov, so it is **excluded, not rejected**.
- The 7 sector/index ETFs that had 17 Nov missing were re-merged; DIA/GLD/IWM/QQQ/TLT/XLE/XLF/XLK have 505 rows and the 17 Nov gap is closed for the ones used today.

Evidence: `raw/*_klines_20261125.json` (44 files), `raw/quotes_20261125_0855.json`, `raw/cash_20261125_0850.json`, `raw/positions_20261125_0850.json`, `raw/trading_days_20261125.json`, `raw/orders_20261124_25_extract.json`.

## Tape

08:30 ET macro printed **hot**: core PCE YoY 3.3% vs 3.2% est (3.1% prior), Q3 GDP 4.3% vs 3.4% est, initial claims 189K vs 201K. Nasdaq was already on an 8-session losing streak; AI/semis gap down for a second day. Pre-market vs the 24 Nov close:

| | pre | gap |
|---|---|---|
| SOXL | 27.67 | −15.1% |
| TECL | 93.76 | −11.2% |
| MU | 580.78 | −7.8% |
| SNDK | 72.45 | −7.1% |
| AMD | 385.86 | −6.6% |
| TQQQ | 41.94 | −9.2% |
| NVDA | 146.23 | −5.9% |
| AVGO | 286.64 | −4.8% |
| XLK | 151.13 | −3.8% |
| QQQ | 618.69 | −3.0% |
| SPY | 704.45 | −2.0% |
| XLV | 184.30 | −0.2% |
| XLP / WMT / COST | 92.38 / 132.88 / 1095.50 | +0.5% / +0.4% / +0.4% |

Overhang: USTR report on 16 trade partners paving the way for tariffs; Nikkei −2.78%, Shanghai tech −5%. After the close: DELL (≈±12.7% implied), HPQ, WDAY, ADSK, NTNX, URBN. Full note in `state/events.json["2026-11-25"]` (which also carries a correction to the 24 Nov "no macro print" line).

SPY closed 718.78, **0.67 ATR BELOW its 200-day (730.62)**, 20-day under 50-day → both rule-based dip sleeves gated off. Pre-holiday tape: thin volume, gaps that do not retest, wide spreads.

## Ideas: 2 submitted, both ≥70, both taken

`python -m ballast ideas` (no override — `state/override.json` is the expired 17 Nov NVDA note, not today's).

| Symbol | Side | Playbook | Entry | Stop | Target | R:R | stop (ATR) | Score | Parts |
|---|---|---|---|---|---|---|---|---|---|
| DE | SHORT | catalyst_momentum (pre, intraday) | 590.00 | 602.00 | 572.60 | 1.45 | 0.55 | **96** | rr 40, trend 20, catalyst 20, liquidity 6, sanity 10 |
| XLV | BUY | trend_continuation (pre, swing) | 184.40 | 180.76 | 189.86 | 1.50 | 0.91 | **78** | rr 40, trend 10, catalyst 8, liquidity 10, sanity 10 |

- **DE short, 61 sh, $35,990, $732 at risk (0.50% of reported equity).** Q4 before the open: EPS 3.89 vs 4.07 est, net sales 10.51B vs 10.38B est but down YoY. Pre-market 591.37 (−3.7% vs the 613.76 close), pre range 581.60–612.50, bid 588 / ask 592.90. The close already sits ON its 200-day (613.18) with the 20/50-day falling (659.22/661.46) → dated miss into a broken trend; short side, so the long location gate does not apply. Liquidity 6 not 10 because DE ADV is $835M.
- **XLV long, 197 sh, $36,326.80, $717 at risk (0.49%).** +2.95% on 24 Nov to 184.72, exactly on its 20-day inside a rising 50/200-day (177.08/160.30), 6.1 ATR above the 200-day; flat pre-market while QQQ is −3.0%. Trend scores 10 not 20 only because the close equals the 20-day.

Both tickets are in `state/catalyst_tickets.json`. **They are HELD**: approvals.json is day 2026-11-20 (TSLA/SPCX/NVDA/ANT/TQQQ) and not one of its symbols is DE or XLV. Owner action is spelled out in `state/owner_suggestions.json`.

Rejected, not padded in: MU (−7.8% pre after −11.8%, below the 200-day — long is a hard reject, short is chasing two-day capitulation), DKS (+14.3% on 24 Nov, spent, no fresh catalyst), COST/WMT/TJX/LOW/HD (theme, RSI stretched), MDT (stale bars).

## Plan output: 0 core tickets

`python -m ballast plan` → `weights {}`, `tickets []`, `mode normal`, risk_scale 1.0, missing_data `[]`.
Reasons: SPY is below its 200-day (`require_benchmark_uptrend: true` on both dip sleeves); SPY 20-day vol 32% > 25% but `high_vol_scale` is 1.0; next session is the Black Friday half day.
The `calendar.sessions: ["2026-11-25"]` SPY overlay **was an entry for 24 Nov** (hold into the 25 Nov close), so there is no fresh overlay ticket today — and the 24 Nov overlay ticket was never approved either.
`put-scan`: 12 names (ADBE, T, TJX, DKS, SCHW, CASY, UBER, XLU, DIA, AAON, MCD, TLT); **not actionable** — 9 stale, and a 5–9 DTE put has no expiry (27 Nov = 3 DTE, 4 Dec = 10 DTE).
`watchlist`: 24 rows, 3 armed on stale bars. Detail in `state/watchlist.json`, `state/watchlist_notes.json`.

## Owner book (read-only, from the broker)

| Symbol | Qty | Cost | Mark (24 Nov) | Unrealized | Working owner order |
|---|---|---|---|---|---|
| SOXL | 380 | 35.522 | 27.64 | −$2,995.16 (−22.2%) | 3320607 SELL 380 @37.00 |
| TQQQ | 190 | 46.778 | 41.92 | −$923.02 (−10.4%) | 3320606 SELL 190 @47.50 |
| SNDK | 20 | 79.00 | 72.45 | — | 3320619 SELL 20 @80.50 |

All three are `qty_avbl 0` (the owner's sells reserve them). ANT and NVDA are flat after owner round trips on 24 Nov. None of these sells can fill into this gap: TQQQ's limit is 13% above the 24 Nov close and SOXL's 34% above the pre-market. The desk never sizes, exits or duplicates any of it.

## Two things that stop the chain

1. **Unreconciled money.** Cash was 87,167.01 at the 24 Nov close (21:13 UTC) and is 125,403.82 now (+38,236.81) while SNDK only went 100 → 20 shares and **no order row exists for those 80 shares** (25 Nov order window returned 0 rows). Two SNDK order rows carry impossible fills (399.394 on a $72 stock; position `cost_price` −1522.976). Equity 145,325.20 is therefore treated as inflated: the two tickets above are sized on it (24.8% / 25.0% of reported equity), so at the last tied-out equity (~116,000) they should be ~49 DE and ~157 XLV. **Do not add risk until the owner or the broker explains the credit.**
2. **Approval gate is stale.** approvals.json still reads day 2026-11-20. Nothing — entry, exit or kill — can be placed until the owner writes day 2026-11-25.

## Files written this run

`state/account.json`, `state/snapshot.json` (46 symbols, `_day 2026-11-25`), `state/calendar.json` (8 days, 27 Nov MORNING 12,600s, 26 Nov absent), `state/events.json` (+`2026-11-25`), `data/bars/*` (165 files, 17–24 Nov appended), `state/ideas.json` → scored → emptied by the runner, `state/catalyst_tickets.json` (2 held tickets), `state/plan.json`, `state/put_candidates.json`, `state/watchlist.json`, `state/watchlist_notes.json`, `state/owner_book.json`, `state/owner_suggestions.json`, this report, `state/journal/notes.jsonl` (one strategist row), `state/journal/ideas.jsonl` (2 scored rows).
