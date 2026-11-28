# Ballast

A risk-first, multi-agent **paper-trading desk** for the **Moomoo x Qoder AI Trading Agent Challenge**
(Singapore, Nov 2026). A $100,000 moomoo paper account is run by **four Qoder Cloud Agents**: a Strategist
(research and plan), an independent Risk Officer (risk and guard), an Executor (orders) and a Desk Orchestrator
(chains and reporting). A fifth, read-only Analyst answers questions in Forward mode.

Paper only. No margin, no penny stocks, no HFT, no live order tools. Past and paper results do not
predict live results. Not investment advice.

## Contest result (17–27 Nov 2026, read from the broker on 27 Nov at 13:26 ET, re-read 28 Nov 04:01 ET)

| Basis | Equity at the 27 Nov close | Window return |
|---|---|---|
| As the moomoo app reports it (the deck's bars) | $154,350.67 | **+54.35%** |
| Fill-verified (every figure in `docs/RESULTS.md`) | $122,291.98 | **+22.29%** |
| SPY, same dates | — | −0.56% |

**8 sessions run, 6 closes green** (one red, the opening bar flat), worst close **−0.86%**, worst intraday
drawdown **−1.23%** (Calmar 18.1×), across **19 symbols** in both directions with **158 orders written, 107
filled and 51 never executed**. The gap between the two headlines is one broker mark with no fill behind it,
disclosed and excluded from the verified series — see [`docs/RESULTS.md`](docs/RESULTS.md) §"The 32 points between the two headlines".
Slides: [`deck/Ballast_Submission.pdf`](deck/Ballast_Submission.pdf). Judging map:
[`SUBMISSION.md`](SUBMISSION.md). **Qoder: 4 agents, 5 skills, 14 cloud deployments, 122 tests, 1,808 credits.**

## Start here

| If you want to... | Read |
|---|---|
| Judge this submission | `SUBMISSION.md` |
| Run it for the first time | `QUICKSTART.md` |
| Check the numbers behind the deck | `docs/RESULTS.md` |
| See the shared decisions and non-negotiables | `SKILLS.md` |
| Understand the product and how it is judged | `docs/PRD.md` |
| See the build contract, data shapes and acceptance tests | `docs/SPEC.md` |
| See how a day is run, step by step | `docs/RUNBOOK.md` |
| See why a choice was made | `docs/DECISIONS.md` |
| Map the repo to Qoder | `docs/PORTING.md` |
| See the agent/tool matrix | `docs/AGENTS.md` |
| See which news, sentiment, fundamentals and backtest sources are allowed | `docs/SOURCES.md` |
| See the strategy research | `docs/RESEARCH.md` |

## What it does

- **Owner limits (hard).** At most **6 open positions** at once, no single position above **25% of
  equity**, a **mix of stocks and ETFs** (at most 3 single-stock slots), reward:risk of at least **2:1**
  (2.5:1 for leveraged names and options). Idle money stays in **cash**; there is no SGOV parking sleeve.
  When the book is full, the plan first takes profit on a winner up 6%+ and otherwise cuts a loser down
  3%+ that is running toward its stop, before it can open a seventh name.
- **Core (rule-based).** 3 stock dip slots at 15% (RSI(2) < 10, close above the 200-day average, SPY
  above its 200-day average) and 2 plain-ETF slots at 15% (SPY QQQ IWM DIA GLD TLT sectors). Exits above
  the 5-day average, after 5 sessions, or on a 3-ATR(10) stop. A +10% SPY overlay holds into 25 Nov.
- **Catalyst (agent-found, rule-scored).** The Strategist writes ideas with entry, stop, target, horizon,
  catalyst text, strength and sources. `ballast ideas` scores 0-100 (reward:risk 40, trend 20, catalyst
  20, liquidity 10, stop sanity 10); only **>= 70** trades (55-69 only with an owner override and a
  note). Risk 0.5% per trade, 2% open risk, 30% catalyst gross, 2 open, 4 new/day, <= 2 swing sessions,
  intraday flat by 15:10 (12:10 on 27 Nov). Leveraged ETFs and options need 2.5:1.
- **Attention flag.** If it is 10:00-14:00 ET, the mode is normal and nothing has scored 70, `guard`
  writes `state/attention.json` and the dashboard shows ACTION REQUIRED so the owner can decide on an
  override instead of the desk silently sitting out.
- **Risk.** Soft at -2% (half risk, no new entries), daily kill at -3%, drawdown kill at -6%: kill mode
  sells every risk position and holds cash. 40 orders/day, 3% price band, no margin. The Risk Officer
  can only shrink or veto; only the Executor places orders; the Risk Officer writes kill/exit orders
  and the Orchestrator hands them over.
- **Audit.** Every idea, score, risk verdict, order, fill, risk event and daily report is in
  `state/journal/` and `reports/`.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
python -m ballast seed-bars          # recent daily bars shipped with the repo
python -m ballast check-data
python -m ballast backtest --start 2016-01-01
python -m ballast gate
```

Then connect a paper account and run a day:

```bash
python -m ballast bind-account --account-id <ID> --market 100 --account-type 1 \
  --title "<paper title>" --equity <EQUITY> --cash <CASH> --contest
python -m ballast ingest-account --cash raw/cash.json --positions raw/positions.json --snapshot raw/quotes.json
python -m ballast account-check --require-contest
python -m ballast session-info
python -m ballast plan
python -m ballast risk-check
python -m ballast guard
python -m ballast eod
```

Full instructions, account switching, troubleshooting and safety rules: `QUICKSTART.md`.

## Live commands

```bash
python -m ballast session-info   # is today a session, when is the plan (ET)
python -m ballast plan           # Strategist -> state/plan.json, state/tickets.json
python -m ballast risk-check     # Risk Officer -> state/approved.json, state/rejected.json
python -m ballast record-fills   # Executor <- state/fills.json
python -m ballast guard          # Risk Officer -> kill/exit orders
python -m ballast eod            # Orchestrator -> reports/daily, reports/status.json, dashboard
python -m ballast dashboard      # rebuild reports/dashboard.html from status.json
python -m ballast stop | resume  # owner's manual kill switch
python -m ballast account-check  # binding + account snapshot sanity
```

## Layout

```
ballast/      strategy, risk, orders, live steps, MCP ingest, backtest, reports, CLI
config/       active.yaml (default), contest.yaml (fallback), conservative.yaml, growth.yaml
qoder/        desk.yaml (4 agents: 3 workers + orchestrator, 5 skills, 14 deployments), role skills
scripts/      qoder_deploy.py (agents), qoder_forward.py (Analyst), backtest_local.sh
state/        shared files + append-only journals (committed: the audit trail)
reports/      daily reports, status.json, dashboard, backtest output
seed/         compact recent daily bars for a cold cloud start
tests/        engine, risk, live, Qoder permissions, dashboard, Analyst
qoder/github/ status-mirror.yml: paper-only status feed to the public mirror (move to `.github/workflows/` after granting the token `workflow` scope)
```

## Docs

- `SUBMISSION.md` — the judge-facing map: deck slides to judging criteria, and every required item to a file.
- `docs/RESULTS.md` — the audit behind the headline numbers, including the broker record we excluded.
- `deck/Ballast_Submission.pdf` — the 10-slide submission deck, light theme. The timed speaker notes are transcribed per slide in `docs/DECK.md`.
- `docs/PRD.md` — product requirements, personas, judging map, risks, timeline.
- `docs/SPEC.md` — spec kit: requirements, data contracts, acceptance, reuse, change protocol.
- `SKILLS.md` — shared memory, decisions, read order, agent rules.
- `docs/RUNBOOK.md` — the daily chain, who runs what, and the operating exceptions.
- `QUICKSTART.md` — layman path from clone to paper trading.
- `docs/AGENTS.md` — agent roster, tools, schedule.
- `docs/SOURCES.md` — news, sentiment, fundamentals, backtest/simulation sources and the copy-trading decision.
- `docs/RESEARCH.md` — strategy research and backtest method.
- `docs/DECISIONS.md` — dated decision history.
