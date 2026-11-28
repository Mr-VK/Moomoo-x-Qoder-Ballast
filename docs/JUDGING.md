# Judging checklist (current)

_Source of truth: `docs/PRD.md` v3 and `config/active.yaml`. This page is the one-screen evidence map; the
PRD has the full requirements, and `docs/SPEC.md` has the acceptance tests. Status as submitted, 28 Nov 2026 —
the contest window closed 27 Nov, so every "Contest" row below is now backed by live broker evidence in
`docs/RESULTS.md`._

## How to read this

- **Done:** the evidence exists in this repo and, where it is a trading figure, it is reproducible from the
  broker (`docs/RESULTS.md` lists the three calls that regenerate it).
- **Open:** needs the owner, and is flagged as open rather than smoothed over.

## Risk-adjusted return (25%)

| What is asked | Our proof | Status |
|---|---|---|
| Return relative to risk | Live: **+54.35% on the broker's marks / +22.29% fill-verified** over 8 sessions against SPY -0.56%, worst session -0.86%, worst intraday drawdown -1.23%, Calmar 18.1x. Owner limits: 6 positions, 25% per position, 3 stock + 2 ETF dip slots at 15%, catalyst sleeve at 70+ confidence and 2:1 reward:risk. Backtest of the same rules over 10 years: 49.4% of 2,245 eight-session windows positive (SPY 63.4%), bad case -2.8% (SPY -4.6%), drawdown kill in 12.4% (SPY 30.6%), CAGR 4.1%, max drawdown -18.7%, Sharpe 0.45 | Done |
| Know the metric | Return, Calmar, max drawdown (closes and intraday), mean session return, session sigma, information ratio, hit rate and positive-close count, on both bases, in `reports/summary.json` and `reports/deck_data.json`; the dashboard shows equity, drawdown and kill state live | Done |
| Honest limits | The gate fails the old Sharpe > 1 and bad-case drawdown > -1.5% tests; this is the accepted cost of the Active choice. Disclosed in the PRD | Done |

## Qoder and Qoder Cloud Agent usage (30%)

| What is asked | Our proof | Status |
|---|---|---|
| Agent engineering | 4 agents with one job each: Orchestrator (chains, git, reports), Strategist (research + plan), Risk Officer (independent check + hourly guard), Executor (orders) | Done |
| Multi-agent orchestration | Orchestrator -> Strategist -> Risk Officer -> Executor in one shared sandbox; on a guard, Risk Officer -> Executor only if orders exist | Done |
| Automation | 9 scheduled + 5 manual = 14 deployments, explicit contest dates, 26 Nov skipped, 27 Nov half day | Done |
| Permissions as a control | `sim_trade_input/modify/cancel_order` only for the Executor; live `trading_order_*` disabled everywhere; tested | Done |
| Skills | 5 skills: desk, risk, moomoo, report, catalyst | Done |
| Forward/A2A Analyst | Read-only Q&A, cites status/journal/PRD, refuses order requests | **Created 17 Nov**: template `tmpl_557015631c344a28784da2a1`, identity `idn_99b0e38c786705e65c3af3b7`, env `env_00vrmr58yf37ltjxge3j` (`qoder/analyst.json`) |
| Visible Qoder use | Built and iterated in Qoder; the deck and every document in this package were written in Qoder sessions; 14 cloud deployments, 9 on a schedule | Done |

## Strategy and risk design (30%)

| What is asked | Our proof | Status |
|---|---|---|
| Clear thesis and edge | Core: short-horizon mean reversion in liquid uptrends; catalyst: dated news/opening-range setups; backtest and research in `docs/RESEARCH.md` | Done |
| Invalidation | Per trade: 3-ATR stop, 5-session limit or catalyst stop/target. Sleeve: SPY below its 200-day average stops new core entries. Catalyst: drop a setup after 5 losing trades | Done |
| Position limits | 6 positions max, 25% per position, 3 stock + 2 ETF core slots at 15%, rotation when full, 95% core gross, 98% total gross, 5% hard cash floor, 30% catalyst gross, 40 orders/day, 3% price band | Done (`risk.py`, tests) |
| Drawdown response | Soft -2% (halve, no new entries), daily kill -3%, drawdown kill -6% with a 1-session cool-off | Done |
| Kill switches | Above + manual `ballast stop` / `ballast-kill-now`; paper has no STOP orders, so the Risk Officer guard runs hourly at :15 and at the start of the closing chain | Done |
| Independent risk check | Risk Officer can only approve, shrink or veto; never add | Done |
| Pre-trading gate | 10-year backtest + 502 simulated contests, criteria set before looking; the first plan failed and was replaced | Done |

## Reusability and documentation (15%)

| What is asked | Our proof | Status |
|---|---|---|
| Reference-ready templates | `qoder/desk.yaml` + deploy script; one config file (`config/active.yaml`) | Done |
| Reusable skills and scripts | 5 skills; one CLI with JSON output; `scripts/backtest_local.sh`; `QUICKSTART.md` | Done |
| Slides or report | `deck/Ballast_Submission.pdf` - 10 slides, generated in Qoder from the `docs/DECK.md` outline, speaker notes timed for a five-minute talk and transcribed in that same file | Done |
| Runnable package | `pip install -r requirements.txt`; 122 tests (`python -m pytest -q`); `QUICKSTART.md`; `seed/` bars so it plans with no broker connection | Done |
| Log of decisions, fills, results | `docs/DECISIONS.md`, `state/journal/*.jsonl`, daily reports | Done |
| Demo of what worked and what did not | `docs/RESULTS.md` (both bases, the order census, the one loss-cap breach), `docs/DECK.md` slide map, daily desk notes in `reports/daily/`, vetoed and expired orders in `state/journal/` | Done |

## What strengthens the story

- **The control plane:** `SKILLS.md` (memory/decisions), `docs/PRD.md` (product), `docs/SPEC.md` (build
  contract), `docs/RUNBOOK.md` (operations), `docs/DECISIONS.md` (dated rule changes), `QUICKSTART.md` (layman path).
- **Account portability:** one `bind-account` command switches the paper account and archives the old journal.
- **What we disclose rather than claim:** the pre-trading gate is not a pass — `reports/backtest/gate_active.json`
  records `"pass": false`, and three of its five criteria fail (Sharpe > 1, 60% of contests positive, bad-case
  drawdown better than -1.5%); the catalyst sleeve is untested on history; the stock list carries survivorship
  bias; one loss-cap breach happened on 25 Nov. All of it is on the deck, not just in the repo.

## Pre-launch checklist, as it ended

- [x] Contest account bound (`5829963`, `market=100`) and `account-check --require-contest` passes.
- [x] Seed bars installed; `check-data` green, so the desk plans with no broker connection.
- [x] Dashboard rebuilt after every session from the broker read, with the freshness banner working.
- [x] Forward-mode Analyst answers with a citation and refuses order requests (read-only by permission, not by prompt).
- [x] Orders tagged with their id and reconciled against `sim_trade_history_order_list`.
- [x] Credit usage recorded and reported as it is: 1,808 against a pre-launch estimate of 1,350, the gap
  explained in `SKILLS.md` D14.
