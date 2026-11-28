# Ballast research: how the strategy was chosen (15 Nov 2026)

> **Update 17 Nov:** rows that use a 70% SGOV ballast or 10 x 8% slices describe the 15 Nov profile, which
> the owner has since ruled out (D21: 6 positions, 25% ceiling, 3 stock + 2 plain-ETF slots at 15%, idle
> money in cash, R:R 2:1). The compliant re-test on the same bars is in `docs/PRD.md` §8: Sharpe 0.45,
> 49% of 2,245 step-1 eight-session windows positive, p05 -2.85%, drawdown kill in 12.4%. Desk-vs-SPY claims in the deck and `SUBMISSION.md` use this 2,245-window basis; the 502-window step-5 contest sample of the same run gives 45.8% positive and p05 -2.6%: `reports/backtest/gate_active.json`. The research method
> below still applies; the "chosen by the owner" label on the 10 x 8% row is corrected here: that sizing
> was the desk's own choice, not an owner instruction.

Question: which long-only, daily strategy gives the best **risk-adjusted** result over an 8-session contest, while
trading often enough to show the agent desk at work?

## Data
- Daily bars, dividend-adjusted, 2005 to 13 Nov 2026, from Yahoo Finance via `yfinance` (free), downloaded on the
  owner's Mac (the cloud sandbox cannot reach Yahoo).
- 14 ETFs (SPY QQQ IWM DIA GLD TLT XLK XLF XLE XLV XLP XLU XLY XLI), SGOV, BIL, SHV.
- 144 stocks: 100 S&P 100-style large caps and 44 liquid S&P 400-style mid caps (BLD, SKX, CMA had no data: 141 used).
- SGOV only exists from June 2020; before that the backtest uses BIL (1-3 month T-bills), rescaled to join.
- Test period: the last 10 years (14 Nov 2016 to 13 Nov 2026), plus a check from June 2008 (includes 2008-09).

## Biases we know about (read this before the numbers)
1. **Survivorship.** The stock list is today's large and mid caps. Stocks that collapsed or were delisted in the
   last 10 years (e.g. SVB, First Republic in 2023) are missing, and a dip-buy would have bought some of them on the
   way down. So stock results are **optimistic**. Two checks: the same dip-buy on the 14 ETFs (no survivorship
   issue) still works on its own, and the edge over T-bills, not the raw return, is what we judge.
2. **Fill price.** The desk plans about 25 minutes before the close on a near-final bar and fills at the close. A
   pessimistic check plans on the previous day's bar ("lag 1").
3. **Costs.** 3-5 bps per side assumed (large caps, marketable limits near the close, $0.99 per order). We show
   10-15 bps too.
4. **T-bill carry.** With most of the account in T-bills, raw Sharpe looks high because T-bills earned ~2.5% a year
   with almost no volatility. We report Sharpe on returns in excess of T-bills ("exSR") so nobody is fooled.
5. **Selection.** We tried about 25 variants. The pick uses textbook parameters (RSI(2) < 5, 200-day trend, exit
   above the 5-day average) rather than the best-looking ones (RSI(2) < 3 looked better; we did not take it).

## Step 1: quick lab (vectorized, `research/`), last 10 years, 5 bps per side

| Candidate | CAGR | Vol | Sharpe | exSR | Max DD | 8-session windows positive | Entries per 8 sessions |
|---|---|---|---|---|---|---|---|
| SPY buy and hold | 15.1% | 18.0% | 0.87 | 0.74 | -33.7% | 65% | 0 |
| ETF trend, 7% vol target (first plan) | 4.9% | 6.1% | 0.81 | 0.41 | -13.4% | 62% | 3 |
| Stock momentum, top 20 weekly | 7.0% | 8.4% | 0.85 | 0.56 | -15.0% | 64% | |
| Index ETF dip-buy (3 x 15%) | 3.4% | 2.8% | 1.19 | 0.33 | -5.0% | 79% | <1 |
| ETF dip-buy, 14 ETFs (5 x 6%), survivorship-free | 3.1% | 1.6% | 1.89 | 0.42 | -3.0% | 82% | 1 |
| **Stock dip-buy, 10 x 3%, RSI(2) < 5** | 4.6% | 3.5% | **1.31** | **0.62** | -4.1% | 71% | **11** |
| Stock dip-buy, 10 x 3%, next-day signal (lag 1) | 4.3% | 3.3% | 1.28 | 0.56 | -3.4% | 70% | 11 |
| Stock dip-buy, 10 x 3%, 15 bps per side | 2.7% | 3.5% | 0.78 | 0.08 | -5.8% | 67% | 11 |
| ETF trend 4% + stock dip-buy | 6.0% | 6.3% | 0.95 | 0.57 | -12.6% | 66% | 14 |

What we learned:
- Everything long-only and daily lands at an edge over T-bills (exSR) of roughly 0.4-0.6. Nothing honest here is a
  money machine; the difference is how smooth the ride is.
- The **stock dip-buy** has the best mix: the highest exSR, a small drawdown, 70% of 8-session windows positive and
  about 11 new positions per 8 sessions, so the desk visibly trades. It survives the lag-1 check.
- It is **cost-sensitive**: at 15 bps per side most of the edge is gone. Hence large and mid caps only, limit orders
  near the close, and a 3% slice (big enough that the $0.99 fee is under 0.04%).
- Adding the ETF trend sleeve raises return but lowers every 8-session risk-adjusted measure. Data wins: trend off.
- Stock dip-buy by year (2009-2026): positive in 17 of 18 years; the only loss was 2022 (-1.6%).

## Step 2: the real engine (`python -m ballast gate`), 10 years

Same code path the agents use: plan, risk check, whole-share tickets, fills at the close +/- 3 bps, $0.99 per order,
all kill switches. Then 502 **simulated contests**: a fresh $100k account, flat, run for 8 sessions, starting every
5th session.

| Config | Sharpe | exSR | CAGR | Max DD | Contests positive | Median contest | 5th pct contest DD | DD kill fired | Orders per contest | Gate |
|---|---|---|---|---|---|---|---|---|---|---|
| First plan (ETF trend + index IBS dip) | 1.08 | 0.61 | 5.6% | -7.2% | 62%* | +0.21%* | -1.74%* | 6.4%* | | **fail** |
| First plan, conservative profile | 1.20 | 0.52 | 4.2% | -4.8% | 63%* | +0.16%* | -1.23%* | 2.5%* | | **fail** |
| Stock dip 10 x 3%, before the cost fix | 1.14 | 0.38 | 3.6% | -4.2% | 61% | +0.06% | -1.22% | 0.2% | 26 | pass (fragile, see step 3) |
| **Default: stock dip 10 x 3%, 10% cash buffer** | **1.12** | 0.36 | 3.6% | -4.1% | **68%** | **+0.09%** | **-1.22%** | **0.2%** | 24 | **pass** |
| Conservative: stock dip 10 x 2%, 10% cash buffer | 1.46 | 0.35 | 3.2% | -3.2% | 69% | +0.07% | -0.80% | 0.0% | 24 | **pass** |

\* rolling 8-session windows of one continuous run (measured before the contest simulation existed).

Why the engine is below the lab: the engine sells whole shares, skips small rebalances, and the kill switches sometimes
sell dip-buys near their lows. We tested switching off the SPY-volatility and below-200-day "regime halving": it
improved Sharpe (0.87 -> 0.96 with the ETF dip sleeve on) because halving an open dip-buy sells it at the worst
moment; the dip sleeve already stops new entries when SPY is below its 200-day average. The kill switches also cost
a little (Sharpe 0.96 with them vs 1.06 without), but they cut the tail of bad contests, and the judges asked for
them, so they stay.

## Step 3: stress checks on the default (engine)
The first stress run found a weakness: every stock entry and exit also traded SGOV, doubling the trading costs. With
the costs pushed to 10 bps, the default lost its edge (43% of contests positive). The fix: keep a 10% cash buffer
beside SGOV and only rebalance SGOV when it is 5% of equity off target (SGOV's spread is about 1 bp). Results:

| Default config | Sharpe | exSR | Contests positive | Median contest | 5th pct contest DD | Gate |
|---|---|---|---|---|---|---|
| Before fix: base | 1.14 | 0.38 | 61% | +0.06% | -1.22% | pass |
| Before fix: next-day signal (lag 1) | 1.16 | 0.40 | 59% | +0.05% | -1.05% | fail (contests) |
| Before fix: 10 bps per side | 0.51 | -0.27 | 43% | -0.03% | -1.31% | fail |
| Before fix: from June 2008 | 1.01 | 0.57 | 57% | +0.04% | -1.15% | fail (contests) |
| Before fix: with ETF dip sleeve on | 0.96 | 0.32 | 61% | +0.07% | -1.43% | fail (Sharpe) |
| **After fix: base** | **1.12** | 0.36 | **68%** | +0.09% | -1.22% | **pass** |
| After fix: next-day signal (lag 1) | 1.15 | 0.40 | 66% | +0.07% | -1.06% | pass |
| After fix: 10 bps per side | 0.66 | -0.10 | 65% | +0.06% | -1.24% | fail (Sharpe) |
| After fix: from June 2008 (incl. 2008-09) | 1.03 | 0.59 | 64% | +0.06% | -1.13% | pass |

Closed trades, default, 10 years: 3,216 round trips, 64% winners, average +0.26% per trade (median +0.75%),
average win +2.1%, average loss -3.0%. Costs remain the main risk: at 10 bps per side the edge over T-bills is gone.

## Step 4: the Active profile after the kickoff (16 Nov)
The kickoff said returns weigh about 55% and placing no orders fails, so the 3% slices were too timid. Lab
(`research/exp6_aggressive.py`, `exp7_profiles.py`), 8-session windows, last 10 years:

| Version | Mean contest | 1-in-20 good | 1-in-20 bad drawdown |
|---|---|---|---|
| 10 x 3% (old contest profile) | +0.14% | | -1.4% |
| 10 x 8% + one 3x slot at 15% (**desk choice on 16 Nov; later rejected by the owner, D21**) | +0.29% (+0.57% in 2025-26) | +3.05% | -4.85% |
| 10 x 10% + two 3x slots at 20% | +0.39% | +4.4% | -7.4% |
| Holding TQQQ | +1.8% | | -21% |

The short mirror of the dip-buy almost never fires in uptrends, so it was dropped.

**Caveat:** the 3x ETFs before their real history are synthetic (`research/make_synthetic_leveraged.py`: 3x the
daily return of QQQ, SPY, IWM, XLK or XLF, minus 1% a year). They ignore borrowing costs beyond that and intraday
path effects.

Engine variants (`python -m ballast --config config/active.yaml gate`):

| Variant | CAGR | Contests positive | Median contest | Note |
|---|---|---|---|---|
| v0: no SGOV, old kills | 5.0% | 53% | | |
| v1: SGOV on, 30% cash buffer | | 65% | +0.11% | |
| **v2: v1 + kills -2% / -3% / -6% (adopted)** | **6.0%** | **66%** | **+0.13%** | |
| v3: v2 without the 3x slot | 5.2% | | | |
| v4: v2 without kills | 8.0% | | | same bad case, so kills kept |

Adopted v2, 10 years: CAGR 6.0%, Sharpe 0.59 (0.37 over T-bills), max drawdown -18.5%. Contest simulation (502
contests of 8 sessions): 66% positive, median +0.13%, 1-in-20 good +2.66%, 1-in-20 bad -3.06%, bad-case contest
drawdown -3.9%, drawdown kill in 1.0% and daily kill in 3.8% of contests, about 27 orders per contest.

The gate's criteria were set for the conservative profile, and Active fails two of them: Sharpe over 1 and
bad-case contest drawdown better than -1.5%. That is the price of the higher return the owner chose, and it is
logged in `docs/DECISIONS.md`.

The catalyst sleeve has no backtest (no intraday data here). It is judged live: hit rate, average R and P&L per
setup in the daily report.

## What to expect in the contest, and how we will judge ourselves
- Typical 8-session outcome: a few hundredths to a few tenths of a percent, up or down; 68% of simulated contests
  ended positive. 5% lost more than about 0.9%; 5% gained more than about 0.8%.
- About 25 orders (10-15 round trips), most days with at least one entry or exit.
- Live check of the thesis (published in the daily report): hit rate and average trade of closed dip-buys versus
  the backtest's 64% winners and +0.26% average per closed trade. A clearly worse live record over 10+ trades is a failed thesis and goes in the
  "what failed" section, not under the rug.

Reproduce: `./scripts/backtest_local.sh` (downloads data, runs both gates), or `python research/exp1.py` etc. for
the lab tables.
