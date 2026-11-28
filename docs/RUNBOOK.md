# Ballast runbook (times in SGT; ET + 13 h)

> **Update 17 Nov:** three workers plus one orchestrator. `docs/AGENTS.md` is the authoritative roster and
> schedule; the tables here are the operator's view of it.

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
| 21:45 | 08:45 | Orchestrator -> Strategist, Risk Officer, Executor (`ballast-premarket`) | bars, events, account; plan + thesis; verdict; orders |
| every hour from 23:15 to 04:15 | :15, 10:15-15:15 | Orchestrator -> Risk Officer (+ Executor on a kill) (`ballast-guard`) | checks; stops, targets, kills |
| 22:50, 01:30 | 09:50, 12:30 | Orchestrator -> full chain (`ballast-open`, `ballast-midday`) | re-plan and execute |
| 04:20 | 15:20 | Orchestrator -> full chain (`ballast-close`) | snapshot, plan + thesis, verdict, orders, fills |
| 05:10 | 16:10 | Orchestrator (`ballast-report`) | daily report, dashboard |

Owner check, once a day (any time after 05:15 SGT): open `reports/dashboard.html` and the latest
`reports/daily/*.md`. Anything odd: `python -m ballast stop` (commit + push), then investigate.

Special days:
- **Tue 24 Nov (plan 04:30 SGT Wed):** the plan adds the pre-holiday SPY slice. **Wed 25 Nov close:** it comes off.
- **Thu 26 Nov:** market closed; agents see `is_session: false` and stop.
- **Fri 27 Nov:** half day; guard to 12:15, chain at 01:20 SGT Sat 28 Nov, report 02:10 SGT. Positions at the close are the final book.

## After the window
| When | What |
|---|---|
| Sat 28 Nov | Final summary, deck and every judge-facing document reconciled against the broker read — done, 28 Nov. Remaining: the owner's review and the submit itself |
| Mon 30 Nov, before 23:59 SGT | Submit via the Alibaba Cloud survey link: deck, `ballast-submission.zip`, decision logs, demo |
| Tue 8 Dec | Finals presentation if shortlisted |

## Operating exceptions
| Problem | Action |
|---|---|
| A stage did not run / file stale | Downstream agents skip by design. Re-run the stage by hand (Qoder: run the deployment manually) before 15:50 ET |
| MCP auth expired | Re-authorise the vault credential in the Qoder console; re-run the stage |
| Order rejected | See `state/journal/fills.jsonl` error; Executor already moved on; fix next session |
| Big gap against us | Risk Officer acts at the next hourly guard; owner can `ballast stop` at once |
| Agent did something outside its role | `ballast stop`, pause the deployments, log it in `docs/DECISIONS.md` |
