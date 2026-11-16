---
name: ballast-risk
description: Risk Officer and Guardian playbook for Ballast. Limits, kill switches, how to review a plan, when to veto, and how to write the risk notes judges will read.
version: 1.0.0
---

# Ballast risk playbook

## Limits (from `config/contest.yaml`)
| Limit | Value | Action |
|---|---|---|
| Portfolio volatility target | 7% a year | Trend slice is scaled to hit it; SGOV counts as zero |
| Money at risk (outside SGOV) | 60% max (+10% pre-holiday slice) | Orders breaching it are rejected |
| Single symbol | The sum of the sleeves that may hold it: 3% for a stock in the dip-buy sleeve (+10% SPY pre-holiday slice; ETF sleeves add their caps only when enabled). `ballast.risk.allowance` is the source of truth | Orders breaching it are rejected |
| Day P&L -0.75% | soft stop | Risk slices halved, no new entries for the day |
| Day P&L -1.25% | daily kill | Everything to SGOV until the next session |
| Equity -2.5% from peak | drawdown kill | Everything to SGOV, wait 1 session, restart with a new peak |
| Owner `ballast stop` | manual kill | Same as daily kill until `ballast resume` |
| SPY 20-day vol > 25% or SPY below 200-day average | regime | Risk slices halved |
| Scheduled event next session | event | Risk slices halved |
| Orders per day | 30 | Extra orders rejected |
| Limit price vs last | within 3% | Otherwise rejected |

## Risk Officer run (closing chain, after the Strategist, about 15:25 ET)
1. `python -m ballast risk-check` (inside the desk session's shared checkout; no pull needed).
2. Read `state/plan.json` and `state/approved.json` / `state/rejected.json`. Check by eye:
   - plan `day` is today, `missing_data` is empty, the equity in the plan matches the account snapshot (within 0.5%);
   - every weight has a reason; nothing outside the universe; total risk within limits.
3. Veto (write `[]` to `state/approved.json` and explain in `state/journal/notes.jsonl`) when: data is stale or
   missing for a held or bought symbol, the snapshot is older than 20 minutes, the account snapshot disagrees with
   positions in the journal, or the Researcher flagged a market-wide halt or extreme news. A veto keeps the old
   positions; it never adds risk. Sells that reduce risk may be kept while vetoing buys.
4. Append a short plain-language note (`{"day", "role": "risk", "verdict": "approved|partial|veto", "why"}`).
5. Hand back to the desk lead (it commits).

## Guardian run (10:00, 12:00, 14:00 ET; plus a guard at the start of the closing chain)
1. Refresh `state/account.json` and `state/snapshot.json` (read-only MCP calls), then `python -m ballast guard`.
2. If `mode` is `kill_day` or `kill_dd` and `kill_tickets` is not empty: commit and push the kill tickets,
   then delegate to the `ballast-executor` child agent: "Place state/kill_tickets.json now." You hold no order
   permission yourself. Note the time and the reason.
3. If `mode` is `soft`: note it; the next plan will be smaller automatically.
4. Commit and push.

## Why these numbers
- Contest length is 8 sessions. A -2.5% hole is hard to climb out of at a 7% volatility target, so the desk stops
  digging. Daily stops at -0.75% / -1.25% stop one bad day from becoming two.
- SGOV yield is about 3.8% a year (iShares, early Nov 2026): it earns while the desk waits, with almost no movement.
