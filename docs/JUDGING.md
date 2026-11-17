# Judging checklist (current)

_Source of truth: `docs/PRD.md` v3 and `config/active.yaml`. This page is the one-screen evidence map; the
PRD has the full requirements, and `docs/SPEC.md` has the acceptance tests. The 15 Nov plan is historical._

## How to read this

- **Done:** code/docs exist and tests pass.
- **Contest:** evidence is produced by running the desk 17-27 Nov.
- **After:** final report, deck and post-mortem, 28-30 Nov.
- **Open:** needs the owner or a launch-night check.

## Risk-adjusted return (25%)

| What is asked | Our proof | Status |
|---|---|---|
| Return relative to risk | Owner limits: 6 positions, 25% per position, 3 stock + 2 ETF dip slots at 15%, catalyst sleeve at 70+ confidence and 2:1 reward:risk. Compliant 10-year backtest: 49% of 2,245 eight-session windows positive, median 0.0%, bad case -2.8% (SPY -4.6%), drawdown kill in 12%, CAGR 4.1%, max drawdown -18.7%, Sharpe 0.45 | Done (backtest); Contest (live) |
| Know the metric | Report return, Sharpe/Sortino/Calmar, max drawdown, hit rate and average R daily in `reports/summary.json` and the dashboard | Done (format); Contest (data) |
| Honest limits | The gate fails the old Sharpe > 1 and bad-case drawdown > -1.5% tests; this is the accepted cost of the Active choice. Disclosed in the PRD | Done |

## Qoder and Qoder Cloud Agent usage (30%)

| What is asked | Our proof | Status |
|---|---|---|
| Agent engineering | 4 agents with one job each: Orchestrator (chains, git, reports), Strategist (research + plan), Risk Officer (independent check + hourly guard), Executor (orders) | Done (spec); Contest (deploy) |
| Multi-agent orchestration | Orchestrator -> Strategist -> Risk Officer -> Executor in one shared sandbox; on a guard, Risk Officer -> Executor only if tickets exist | Done (spec); Contest (deploy) |
| Automation | 9 scheduled + 5 manual = 14 deployments, explicit contest dates, 26 Nov skipped, 27 Nov half day | Done (script); Contest (run) |
| Permissions as a control | `sim_trade_input/modify/cancel_order` only for the Executor; live `trading_order_*` disabled everywhere; tested | Done (test); Launch (console screenshot) |
| Skills | 5 skills: desk, risk, moomoo, report, catalyst | Done |
| Forward/A2A Analyst | Read-only Q&A, cites status/journal/PRD, refuses order requests | **Created 17 Nov**: template `tmpl_557015631c344a28784da2a1`, identity `idn_99b0e38c786705e65c3af3b7`, env `env_00vrmr58yf37ltjxge3j` (`qoder/analyst.json`) |
| Visible Qoder use | Build/iterate in the Qoder IDE; keep session logs; generate the deck in Qoder | Contest / After |

## Strategy and risk design (30%)

| What is asked | Our proof | Status |
|---|---|---|
| Clear thesis and edge | Core: short-horizon mean reversion in liquid uptrends; catalyst: dated news/opening-range setups; backtest and research in `docs/RESEARCH.md` | Done |
| Invalidation | Per trade: 3-ATR stop, 5-session limit or catalyst stop/target. Sleeve: SPY below its 200-day average stops new core entries. Catalyst: drop a setup after 5 losing trades | Done (rules); Contest (tracking) |
| Position limits | 6 positions max, 25% per position, 3 stock + 2 ETF core slots at 15%, rotation when full, 95% core gross, 98% total gross, 5% hard cash floor, 30% catalyst gross, 40 orders/day, 3% price band | Done (`risk.py`, tests) |
| Drawdown response | Soft -2% (halve, no new entries), daily kill -3%, drawdown kill -6% with a 1-session cool-off | Done |
| Kill switches | Above + manual `ballast stop` / `ballast-kill-now`; paper has no STOP orders, so the Risk Officer guard runs hourly at :15 and at the start of the closing chain | Done; Launch (drill) |
| Independent risk check | Risk Officer can only approve, shrink or veto; never add | Done |
| Pre-trading gate | 10-year backtest + 502 simulated contests, criteria set before looking; the first plan failed and was replaced | Done |

## Reusability and documentation (15%)

| What is asked | Our proof | Status |
|---|---|---|
| Reference-ready templates | `qoder/desk.yaml` + deploy script; one config file (`config/active.yaml`) | Done |
| Reusable skills and scripts | 5 skills; one CLI with JSON output; `scripts/backtest_local.sh`; `QUICKSTART.md` | Done |
| Slides or report | `docs/DECK.md` outline; deck generated in Qoder from it and `reports/summary.json` | After |
| Runnable package | `pip install -r requirements.txt`; 48 tests; `QUICKSTART.md`; seed bars | Done; seed archive pending |
| Log of decisions, fills, results | `docs/DECISIONS.md`, `state/journal/*.jsonl`, daily reports | Done (format); Contest (content) |
| Demo of what worked/failed/why | Daily desk notes + final post-mortem; research failures documented | After |

## What strengthens the story

- **The control plane:** `SKILLS.md` (memory/decisions), `docs/PRD.md` (product), `docs/SPEC.md` (build
  contract), `HANDOFF.md` (coordination), `QUICKSTART.md` (layman path).
- **Account portability:** one `bind-account` command switches the paper account and archives the old journal.
- **Honest failures:** the gate failed two criteria; the catalyst sleeve is untested on history; the stock
  list has survivorship bias. Say so in the deck.

## Open items before the deck

- [ ] Contest account bound and `account-check --require-contest` passes.
- [ ] Seed bars installed; `check-data` green.
- [ ] Dashboard public/private choice made; freshness banner works.
- [ ] Analyst answers a question with a citation and refuses an order request.
- [ ] First 1-share paper order tagged and reconciled.
- [ ] Credit usage after the dry run is inside the budget.
