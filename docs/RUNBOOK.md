# Ballast runbook (times in SGT; ET + 13 h)

> **Update 16 Nov (after kickoff):** the contest runs the Active profile with a catalyst sleeve. The current spec is
> `docs/PRD.md`; the schedule is in `docs/AGENTS.md`. This file is kept as the 15 Nov plan.

## Before the contest
| When | Who | What |
|---|---|---|
| Sun 15 Nov | Owner | Read `docs/PLAN.md`. Create the private GitHub repo and push this project. Confirm Luma approval. |
| Sun 15 Nov | Qoder | Gate run and logged (both profiles pass; `docs/DECISIONS.md`). Re-run any time with `./scripts/backtest_local.sh` |
| Mon 16 Nov, 18:00-21:00 | Owner | Kickoff. Get MCP access and the Qoder Pro plan. Ask the 6 questions (PLAN section 7). |
| Mon 16 Nov, after kickoff | Owner | `docs/LAUNCH.md` (the step-by-step launch checklist, with credit estimates) |
| Tue 17 Nov, by 21:00 SGT | Owner | Discovery and dry run done, permissions checked in the console (screenshot) |

## Each trading session (US 17-25 Nov)
| SGT | ET | Agent | Output |
|---|---|---|---|
| 22:05 | 09:05 | Researcher (`ballast-morning`) | bars, events, account |
| 23:00, 01:00, 03:00 | 10:00, 12:00, 14:00 | Guardian (`ballast-guardian`) | checks; Executor child flattens on a kill |
| 04:20 | 15:20 | Desk lead -> Researcher, Strategist, Risk Officer, Executor (`ballast-desk`) | snapshot, plan + thesis, verdict, orders, fills |
| 05:10 | 16:10 | Reporter (`ballast-report`) | daily report, dashboard |

Owner check, once a day (any time after 05:15 SGT): open `reports/dashboard.html` and the latest
`reports/daily/*.md`. Anything odd: `python -m ballast stop` (commit + push), then investigate.

Special days:
- **Tue 24 Nov (plan 04:30 SGT Wed):** the plan adds the pre-holiday SPY slice. **Wed 25 Nov close:** it comes off.
- **Thu 26 Nov:** market closed; agents see `is_session: false` and stop.
- **Fri 27 Nov:** half day; chain at 01:20 SGT Sat 28 Nov, report 02:10 SGT. Positions at the close are the final book.

## After the window
| When | What |
|---|---|
| Sat 28 - Sun 29 Nov | Reporter final summary; deck generated in Qoder from `docs/DECK.md` + `reports/summary.json`; record the demo |
| Mon 30 Nov, before 23:59 SGT | Submit via the Alibaba Cloud survey link: deck, `ballast-submission.zip`, decision logs, demo |
| Tue 8 Dec | Finals presentation if shortlisted |

## Incidents
| Problem | Action |
|---|---|
| A stage did not run / file stale | Downstream agents skip by design. Re-run the stage by hand (Qoder: run the deployment manually) before 15:50 ET |
| MCP auth expired | Re-authorise the vault credential in the Qoder console; re-run the stage |
| Order rejected | See `state/journal/fills.jsonl` error; Executor already moved on; fix next session |
| Big gap against us | Guardian will act at the next check; owner can `ballast stop` at once |
| Agent did something outside its role | `ballast stop`, pause the deployments, log it in `docs/DECISIONS.md` |
