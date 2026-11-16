# Ballast

A risk-first, multi-agent trading desk for the **Moomoo x Qoder AI Trading Agent Challenge** (Singapore, Nov 2026).
Six Qoder Cloud Agents run a moomoo paper account: Researcher, Strategist, Risk Officer, Executor, Guardian, Reporter.

- Plan and reasoning: `docs/PLAN.md`
- Day-by-day operations (SGT): `docs/RUNBOOK.md`
- Setting it up in Qoder: `docs/PORTING.md`
- Decision log: `docs/DECISIONS.md`; trading log: `state/journal/*.jsonl`
- Growth profile for the fund-manager comparison: `config/growth.yaml` (backtest/shadow only)
- Judging checklist: `docs/JUDGING.md`; kickoff questions: `docs/KICKOFF_QUESTIONS.md`
- How the strategy was chosen (data, biases, results): `docs/RESEARCH.md`; research code: `research/`

## Strategy in brief
Most of the account sits in SGOV (T-bills) plus a 10% cash buffer. Each day near the close the desk buys a fixed 3%
slice of up to 10 liquid large/mid-cap stocks that are in a long-term uptrend but just had a sharp 1-3 day pullback
(RSI(2) < 5), and sells each one on the bounce (close above its 5-day average), after 5 sessions, or on a 3-ATR stop.
A one-day pre-holiday SPY slice into 25 Nov. Four kill switches move everything to SGOV. Long only, no leverage.

Backtest gate (10 years, 502 simulated 8-session contests): passed. 68% of contests positive, median +0.09%,
5th-percentile drawdown -1.22%, Sharpe 1.12 (0.36 over T-bills). Method, biases and stress tests: `docs/RESEARCH.md`.

## Quick start
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q                         # 16 tests
./scripts/backtest_local.sh                 # download free daily data, run the gate for both profiles
python -m ballast backtest --synthetic      # plumbing only: results mean nothing
python -m ballast gate                      # PLAN section 5 gate on data/bars (writes reports/backtest/)
```

## Live commands (each agent owns one)
```
python -m ballast session-info   # is the market open, plan time
python -m ballast plan           # Strategist  -> state/plan.json, state/tickets.json
python -m ballast risk-check     # Risk Officer -> state/approved.json, state/rejected.json
python -m ballast record-fills   # Executor    <- state/fills.json
python -m ballast guard          # Guardian    -> state/kill_tickets.json on a kill
python -m ballast eod            # Reporter    -> reports/daily/<day>.md, reports/dashboard.html
python -m ballast stop | resume  # owner's manual kill switch
```

## Layout
```
ballast/      strategy, risk, orders, live steps, backtest, metrics, reports, CLI
config/       contest.yaml (default), conservative.yaml (fallback)
qoder/        desk.yaml (agents, permissions, schedules), skills/ (4 Qoder skills)
scripts/      qoder_deploy.py (Qoder API), backtest_local.sh
state/        shared files between agents + journals (committed: this is the audit trail)
reports/      daily reports, dashboard, backtest output
```

Paper trading only. Past and paper results do not predict live results. Not investment advice.
