# Judging checklist

> **Update 16 Nov (after kickoff):** the contest runs the Active profile with a catalyst sleeve. The current spec is
> `docs/PRD.md`; the schedule is in `docs/AGENTS.md`. This file is kept as the 15 Nov plan.

Each judging criterion from the event page (`docs/CONTEST.md`, "subject to change"), what it asks for, our proof,
and what is left. Status: **done**, **kickoff** (needs Qoder / moomoo access from 16 Nov), **contest** (made by
running the desk 17-27 Nov), **after** (28-30 Nov).

## Risk-adjusted return (25%)
| Asked for | Our proof | Status |
|---|---|---|
| Performance relative to risk taken | Contest profile: 3% stock dip-buy slices, rest in T-bills. 502 simulated contests: 68% positive, bad-case drawdown -1.2% (`docs/RESEARCH.md`, scorecard) | done (backtest), contest (live) |
| Know the metric | Ask at kickoff: Sharpe, Sortino or return/drawdown; valuation dates; must positions be closed | kickoff |

## Qoder and Qoder Cloud Agent usage (30%)
| Asked for | Our proof | Status |
|---|---|---|
| Agent engineering | Six agents with one job each (`qoder/desk.yaml`): Researcher, Strategist, Risk Officer, Executor, Guardian, Reporter | done (spec), kickoff (deploy) |
| Multi-agent orchestration | Qoder multiagent: desk lead coordinates Researcher -> Strategist -> Risk Officer -> Executor in one session (15:20 ET); Guardian coordinates its Executor child on a kill; hand-offs are files, committed to git (`docs/AGENTS.md`) | done (spec), kickoff (deploy) |
| Automation | 7 cron deployments (America/New_York, explicit contest dates incl. half day 27 Nov) + 4 manual ones (discovery, dry run, kill-now, final); `scripts/qoder_deploy.py` creates, updates, pauses them by API | done (script), kickoff (run) |
| Permissions as a control | moomoo `sim_trade_input/modify/cancel_order`: always_allow for the Executor only, disabled for every other agent; live-account order tools disabled for all; tested in `tests/test_qoder.py` | done (spec + test), kickoff (verify in console, screenshot) |
| Dashboards | `python -m ballast eod` writes `reports/dashboard.html` daily; strategy scorecard artifact | done, contest (daily) |
| Reports | Daily report per session, desk notes with thesis/invalidation, final summary JSON | done (code), contest |
| Reusable skills | 4 Qoder skills: ballast-desk, ballast-risk, ballast-moomoo, ballast-report | done (files), kickoff (upload) |
| Visible use of Qoder itself | Build/iterate in Qoder IDE during the window; keep its session logs; generate the deck in Qoder | contest, after |

## Strategy and risk design (30%)
| Asked for | Our proof | Status |
|---|---|---|
| Clear thesis and edge | PLAN section 2 per sleeve; RESEARCH shows the edge over T-bills (Sharpe 0.36 excess) and its limits | done |
| Conditions that invalidate it | Per trade: 3-ATR stop, 5-session limit. Sleeve: SPY below 200-day stops entries. Idea: live hit rate vs backtest 64% reported daily | done (rules), contest (tracking) |
| Position limits | 3% per stock, 10 positions, 60% gross cap, universe whitelist, whole shares, 30 orders/day, price band 3% (`ballast/risk.py`, tested) | done |
| Drawdown responses | Soft stop -0.75% day (halve, no entries), daily kill -1.25%, drawdown kill -2.5% with cool-off | done |
| Kill switches | Above + manual `ballast stop` / `ballast-kill-now` deployment; moomoo paper has no STOP orders, so the Guardian checks 3 times a day plus at the start of the chain | done; kickoff (dry-run a kill and record it for the demo) |
| Independent risk check | Risk Officer can only approve, shrink or veto; never add | done |
| Pre-trading gate | 10-year backtest + 502 contests, criteria set before looking; first plan failed it and was replaced | done |

## Reusability and documentation (15%)
| Asked for | Our proof | Status |
|---|---|---|
| Reference-ready agent templates | `qoder/desk.yaml` + deploy script; one config file per profile (contest, conservative, growth) | done |
| Reusable skills and scripts | 4 skills; one CLI (`python -m ballast ...`, JSON out); `scripts/backtest_local.sh` | done |
| Slides or report explaining it | `docs/DECK.md` outline; deck generated in Qoder from it and `reports/summary.json` | after |
| Runnable package | `pip install -r requirements.txt`, 17 tests, synthetic mode needs no data | done |
| Log of decisions, fills, results | `docs/DECISIONS.md`, `state/journal/*.jsonl`, daily reports | done (format), contest (content) |
| Demo of what worked, what failed, why | Daily desk notes + final post-mortem section; RESEARCH already documents what failed in research | after |

## Extra that strengthens the story
- **Growth profile "Ballast Core"** (`config/growth.yaml`): same desk, 80% index core with a trend filter + dip-buy.
  10 years: 12.6%/yr vs SPY 15.1%, max drawdown -17% vs -34%, Sharpe 1.03 vs 0.87. Shadow book only.
- **Pre-registered gate and honest failures** in the deck: judges asked for "what failed and why".

## Kickoff-night list (16 Nov)
1. Ask: metric, valuation, order types, ETF/SGOV allowed, history quota, deck product, code ownership.
2. Qoder: environment, vault (moomoo OAuth), upload skills, `qoder_deploy.py --apply`, discovery run.
3. Check MCP permissions in the console (screenshot). Dry-run the chain with the market closed.
4. Dry-run a manual kill (`ballast stop` -> Guardian -> Executor) and keep the log for the demo.
