# Ballast: plan for the Moomoo x Qoder AI Trading Agent Challenge

> **Update 17 Nov:** the desk is now three workers plus one orchestrator. `docs/PRD.md` is the current spec;
> `docs/AGENTS.md` is the current roster and schedule. This file is kept as the 15 Nov plan, with the roster and
> schedule below updated to match.
>
> **Update 17 Nov (owner limits, D21):** the sizing in §2 is history. The book is now at most **6 open
> positions**, no position above **25% of equity**, a **stock/ETF mix** (3 stock slots + 2 plain-ETF slots
> at 15%), **idle money in cash** (no SGOV sleeve), **reward:risk 2:1** (2.5:1 leveraged), 70+ confidence
> with a recorded owner override for 55-69, and slot rotation (winner +6% first, else loser -3%) when full.
> The compliant backtest is Sharpe 0.45; see `docs/PRD.md` §8 and `SKILLS.md` D21. The SGOV numbers below
> are the original drafts, not the live desk.

Prepared 15 Nov 2026. Separate from Project Alpha: no shared code, strategy, data or accounts.

## 1. What wins this contest

Judging (per the event page, "subject to change"):

| Criterion | Weight | What it rewards | Ballast's answer |
|---|---|---|---|
| Risk-adjusted return | 25% | Return per unit of risk over 17-28 Nov | Small, steady gains with a tiny drawdown: most of the account in T-bills, small fixed slices in oversold uptrending stocks |
| Qoder & Cloud Agent usage | 30% | Multi-agent orchestration, automation, dashboards, reports, reusable skills | Three Cloud Agents plus one orchestrator on schedules, per-agent MCP permissions, five reusable skills, a live dashboard, daily reports |
| Strategy & risk design | 30% | Clear thesis, invalidation, position limits, drawdown responses, kill switches | Written thesis per sleeve, hard limits in config, soft stop / daily kill / drawdown kill / manual STOP, independent risk officer |
| Reusability & docs | 15% | Others can run and understand it | One config file, one CLI, tests, runbook, decision log in git |

**75% of the score is design, Qoder usage and documentation; 25% is risk-adjusted, not raw, return.**
Over 8 trading sessions, raw return is mostly luck. Teams that swing for big returns will get high volatility and
a poor risk-adjusted score on average, and a few will get lucky. We will not out-gamble the lucky few; we aim to
place top 10 on every criterion and win on the 75%.

The contest window has **8 US sessions**: 17, 18, 19, 20, 23, 24, 25 Nov and 27 Nov (half day, closes 13:00 ET).
Markets are closed 26 Nov (Thanksgiving); 28 Nov is a Saturday.

## 2. Strategy: buy sharp pullbacks in uptrending stocks, everything else in T-bills

*Revised 15 Nov after the 10-year research (`docs/RESEARCH.md`). The first draft (ETF trend sleeve + index IBS
dip-buy) passed the Sharpe test but missed the drawdown tests; the stock dip-buy sleeve below passed all of them and
trades often enough to show the desk working (about 25 orders per 8 sessions in simulation).*

Universe: 141 liquid US large caps (S&P 100 style) and mid caps (S&P 400 style), 14 ETFs, and SGOV (T-bills).
Long only. No options, no shorting, no margin, no pre-market trading. Full list in `config/contest.yaml`.

**Ballast (SGOV), normally 60-90% of equity, plus a 10% cash buffer** (so a stock trade doesn't also need an SGOV trade). iShares 0-3 month Treasury ETF, 30-day SEC yield 3.82% (3 Nov 2026),
3-year standard deviation about 0.2%. It earns while the desk waits and holds whatever is not at risk.

**Stock dip-buy sleeve: up to 10 positions x 3% (30% max).** Each day ~25 minutes before the close, look for stocks
that are (a) above their 200-day average, (b) after a sharp 1-3 day pullback: RSI(2) under 5, while (c) SPY is above
its own 200-day average. Buy the most oversold first, one fixed 3% slice each. Exit at the close when the price is back
above its 5-day average (the bounce), after 5 sessions, or on a 3-ATR catastrophic stop.
- *Thesis:* in liquid stocks that are in a long-term uptrend, a sharp short pullback is usually liquidity-driven
  noise, and prices tend to snap back within days (short-horizon reversal; Connors RSI(2) work). Small fixed slices
  across many names keep any one surprise small.
- *Invalidation, per trade:* the stop or the time limit. *For the whole sleeve:* SPY below its 200-day average
  (no new entries), or the kill switches below. *For the idea:* if live hit rate and average trade over the contest
  fall well outside the backtest range (table in `docs/RESEARCH.md`), we say so in the report.

**ETF trend sleeve and ETF dip-buy sleeve: built, tested, off by default.** Both are in the code and config
(`trend.enabled`, `dip_sleeves[etf_dip]`). Each lowered the 8-session risk-adjusted results when added in the engine,
so the data says leave them off. The ETF dip-buy is our survivorship-free check that the dip-buy idea itself works
(it does on its own; see RESEARCH).

**Pre-holiday overlay, +10% SPY for one session.** Bought at the close on 24 Nov, held to the close on 25 Nov.
Our own check on SPY 2005-2025: the day before Thanksgiving averaged +0.25% and was up 15 of 21 years; the Friday
after averaged 0.0%, so we exit at the 25 Nov close. Small sample: it is a tiny, explained slice, not a pillar.

**Event scaling.** The evening before a scheduled event, risk is halved. In the config: NVDA reports after the
17 Nov close and the FOMC minutes come out at 2pm ET on 18 Nov, so the first night's plan runs at half risk.
SPY-volatility and below-200-day halving were tested and switched off: halving open dip-buys sold them near their
lows and cost more than it saved (RESEARCH).

What we took from Project Alpha: only principles (the risk engine is the authority and can only say no; a STOP file;
a decision journal; a daily dashboard). Not its intraday breakout strategy or code: it does not suit a daily,
agent-run, 8-session contest, and it stays private.

## 3. Risk design (what the judges asked for, explicitly)

| Item | Rule |
|---|---|
| Position limits | 3% per stock (fixed slice), at most 10 stock positions, 60% total at risk (normally under 30%), long only, universe enforced |
| Volatility | Comes from sizing: about 3% a year for the whole account in the 10-year backtest |
| Soft stop | Day P&L -0.75%: risk halved, no new entries that day |
| Daily kill | Day P&L -1.25%: everything to SGOV until the next session |
| Drawdown kill | -2.5% from peak: everything to SGOV, sit out 1 session, restart with a new peak |
| Manual kill | `python -m ballast stop` creates `state/STOP`: same as daily kill until `resume` |
| Order checks | Universe, whole shares, no shorting, cash available after sells, limit within 3% of last, 30 orders/day |
| Separation of duties | Only the Executor agent may place orders (Qoder MCP permission policy: always_allow for the Executor, always_deny for everyone else); the Risk Officer can only shrink or veto |
| Stops | moomoo paper orders are limit or market only (no STOP), so the Risk Officer `guard` runs every hour at :15 (10:15-15:15 ET) and at the start of the closing chain, and raises the kill |

## 4. The agent desk on Qoder

Three worker agents plus an orchestrator, each with its own system prompt, model tier, skills and moomoo MCP
permissions (`qoder/desk.yaml`; who does what and why: `docs/AGENTS.md`). The chains are Qoder multi-agent
sessions: the orchestrator delegates to Strategist -> Risk Officer -> Executor in a shared sandbox; every hand-off
is a file, committed to git at the end (that is the decision log).

| Deployment | When (ET / SGT) | Agents | Does |
|---|---|---|---|
| ballast-premarket | 08:45 / 21:45 | Orchestrator -> Strategist, Risk Officer, Executor | Bars, events, account; plan + thesis; verdict; approved LIMIT orders (sells first, one re-price) |
| ballast-open | 09:50 / 22:50 | Orchestrator -> full chain | Opening-range and news follow-through |
| ballast-midday | 12:30 / 01:30 | Orchestrator -> full chain | Midday re-plan (not 27 Nov) |
| ballast-guard | :15, 10:15-15:15 / hourly | Orchestrator -> Risk Officer, Executor | Loss, stop and target checks; the Executor flattens on a kill |
| ballast-close | 15:20 / 04:20 | Orchestrator -> full chain | Snapshot, plan, verdict, orders, fills |
| ballast-report | 16:10 / 05:10 | Orchestrator | `ballast eod`: daily report, dashboard, summary for the deck |

Half day 27 Nov: guard to 12:15, close 12:20 ET (01:20 SGT Sat), report 13:10 ET.

## 5. Gate before trading (run 15 Nov, before kickoff)

`python -m ballast gate` (10 years of daily data, 16 Nov 2016 - 13 Nov 2026). Trade the default config only if:
- full period Sharpe above 1.0 and both halves positive (one continuous backtest);
- at least 60% of simulated 8-session contests positive; 5th-percentile contest drawdown better than -1.5%;
- drawdown kill hit in under 2% of simulated contests.

A simulated contest starts a fresh $100k account, flat, and runs the full desk (plan, risk check, tickets, fills,
all kill switches) for 8 sessions; one starts every 5th session, 502 in all. If the default misses, switch to the
conservative profile (2% slices) and re-test. Result: both pass; see `docs/DECISIONS.md` and `docs/RESEARCH.md`.

## 6. What to expect, honestly

In the 502 simulated contests the default config ended positive 68% of the time, with a median result of +0.09%,
a 5%-95% range of about -0.9% to +0.8%, a median drawdown of -0.13% and about 24 orders. That will not top a
raw-return league table, and we do not promise a win: no one can. Over 8 sessions any return is mostly luck; what we
control is a small, steady risk and a clean, explainable record, which is where 75% of the marks are.
Paper results do not predict live results.

## 7. Questions to put to the organisers at kickoff (16 Nov)

Full list of 22, with why each matters: `docs/KICKOFF_QUESTIONS.md`. Judging checklist: `docs/JUDGING.md`.

1. Exact risk-adjusted return formula (Sharpe? Sortino? return / max drawdown?), the valuation dates and the data source.
2. Are positions valued at the 27 Nov close, or must they be closed?
3. Can Qoder Cloud Agents hold the moomoo MCP OAuth credential (in a Vault) and trade unattended on schedules?
4. Which order types does the paper account accept through the MCP (LIMIT DAY? STOP?) and are ETFs such as SGOV allowed?
5. Does the deck have to come from a specific Qoder product (IDE, QoderWork, Cloud Agents)?
6. Who owns submitted code?

## Sources
- Event page: https://luma.com/oezyv35j
- SGOV yield and volatility: https://www.ishares.com/us/products/314116/ishares-0-3
- Thanksgiving effect: https://hulltactical.com/?p=1777 ; https://www.cxoadvisory.com/calendar-effects/stock-returns-around-thanksgiving
- RSI(2) / IBS mean reversion: https://www.priceactionlab.com/Blog/?p=50182 ; https://quantifiedstrategies.substack.com/p/the-internal-bar-strength-ibs-indicator
- Event page text as captured 15 Nov: `docs/CONTEST.md`
- NVDA date: https://investor.nvidia.com/news/press-release-details/2026/NVIDIA-Sets-Conference-Call-for-Third-Quarter-Financial-Results/
- Fed calendar: https://www.federalreserve.gov/newsevents/2026-november.htm
- Qoder Cloud Agents docs: https://docs.qoder.com/cloud-agents/overview
- moomoo MCP: https://open.moomoo.com/mcp-docs/overview
