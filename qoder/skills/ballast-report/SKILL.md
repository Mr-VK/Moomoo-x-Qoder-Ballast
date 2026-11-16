---
name: ballast-report
description: Orchestrator playbook for Ballast reporting. End-of-day report, the dashboard, the decision log, and the final contest submission (deck, package, logs, demo).
version: 1.3.0
---

# Ballast reporting

Read `SKILLS.md`, `HANDOFF.md` and `docs/PRD.md` first. Never place or modify an order; this step is read-only
for the market. The orchestrator owns the report and the final package.

## Every session (16:10 ET; 13:10 ET on the half day)
1. `git pull --rebase`. The account snapshot must already be refreshed by the Executor after the close. If it
   is missing or older than the closing chain, stop and ask the Risk Officer to refresh it read-only; never
   hand-write numbers.
2. `python -m ballast eod`. This appends the equity point and writes:
   - `reports/daily/<day>.md` (equity, return, drawdown, decision, fills, risk events)
   - `reports/dashboard.html` (self-contained: data inlined, refresh button, 15-minute auto refresh,
     light/dark, phone-readable, freshness banner and agent dots)
   - `reports/summary.json` (numbers for the deck)
   - `reports/status.json` (the dashboard/Analyst feed: positions, orders, fills, mode, agent heartbeat)
   Rebuild the page alone after any state change with `python -m ballast dashboard`.
3. Add two or three sentences to the daily report under `## Desk note`: what the market did, what the desk
   did, and anything that surprised us. Plain words, no hype.
4. Commit and push. The `status-mirror` GitHub Action publishes only `status.json` and `dashboard.html`
   to the public `Mr-VK/BallastStatus` repo (Pages serves `index.html`); it refuses files that contain
   account ids, tokens or secrets. It lives in `qoder/github/status-mirror.yml` and only runs once the
   owner copies it to `.github/workflows/` with a token that has `workflow` scope. Check the freshness
   banner and that equity in the dashboard matches `reports/status.json`.
5. If the freshness banner is red during market hours, the agents are not updating: say so in the daily
   note and in `HANDOFF.md`; do not backfill numbers by hand.

## Final submission (by 30 Nov 23:59 SGT)
The contest asks for: a Qoder-generated deck, a runnable agent package, strategy explanation, risk limits, a log of
trading decisions, fills and results, and a demo of what worked, what failed and why.
1. Package: `git archive -o ballast-submission.zip HEAD` (excludes `.env`, `data/` and `raw/`; includes
   `state/journal` and `reports`).
2. Decision log: `state/journal/decisions.jsonl`, `orders.jsonl`, `fills.jsonl`, `risk.jsonl`, `equity.jsonl`
   plus `docs/DECISIONS.md`.
3. Deck: generate it **in Qoder** from `docs/DECK.md` (outline and talking points) and `reports/summary.json`.
   Use real numbers only; if a number is missing, say so on the slide.
4. Demo: a 3-minute screen recording: the dashboard, one day's chain (plan -> risk check -> orders -> fills),
   a kill-switch drill from the backtest, and the agent permission setup.
5. Be honest about what failed. Judges score the risk design and the explanation, not just the return.
