---
name: ballast-report
description: Reporter playbook for Ballast. End-of-day reporting, the dashboard, the decision log, and the final contest submission (deck, package, logs, demo).
version: 1.0.0
---

# Ballast reporting

## Every session (16:15 ET; 13:15 ET on the half day)
1. `git pull --rebase`. Refresh `state/account.json` from the moomoo MCP (read-only).
2. `python -m ballast eod`. This appends the equity point and writes:
   - `reports/daily/<day>.md` (equity, return, drawdown, decision, fills, risk events)
   - `reports/dashboard.html` (self-contained, open in any browser)
   - `reports/summary.json` (numbers for the deck)
3. Add two or three sentences to the daily report under `## Desk note`: what the market did, what the desk
   did, and anything that surprised us. Plain words, no hype.
4. Commit and push. Publish/refresh the dashboard as a Qoder artifact if available (DeliverArtifacts).

## Final submission (by 30 Nov 23:59 SGT)
The contest asks for: a Qoder-generated deck, a runnable agent package, strategy explanation, risk limits, a log of
trading decisions, fills and results, and a demo of what worked, what failed and why.
1. Package: `git archive -o ballast-submission.zip HEAD` (excludes `.env`, includes state/journal and reports).
2. Decision log: `state/journal/decisions.jsonl`, `orders.jsonl`, `fills.jsonl`, `risk.jsonl`, `equity.jsonl`
   plus `docs/DECISIONS.md`.
3. Deck: generate it **in Qoder** from `docs/DECK.md` (outline and talking points) and `reports/summary.json`.
   Use real numbers only; if a number is missing, say so on the slide.
4. Demo: a 3-minute screen recording: the dashboard, one day's chain (plan -> risk check -> orders -> fills),
   a kill-switch drill from the backtest, and the agent permission setup.
5. Be honest about what failed. Judges score the risk design and the explanation, not just the return.
