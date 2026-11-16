---
name: ballast-risk
description: Risk Officer playbook for Ballast (risk check and hourly guard). Active-profile limits, kill switches, account checks, how to review a plan, when to veto, and how to write the risk notes judges will read.
version: 2.1.0
---

# Ballast risk playbook (Active profile)

Read `SKILLS.md`, `HANDOFF.md` and `docs/PRD.md` first. The live numbers are in `config/active.yaml`;
`ballast.risk.allowance` is the source of truth for a single-symbol cap. If this skill and the config
disagree, the config wins.

## Limits (Active)

| Limit | Value | Action |
|---|---|---|
| Core risk-asset gross | 95% of equity | Orders above it are rejected |
| Core + catalyst gross | 98% of equity | Orders above it are rejected |
| Normal cash target | 30% | The plan keeps it beside SGOV for catalyst trades |
| Hard cash floor | 5% after a risk-asset buy | SGOV is exempt: it is the cash/T-bill sleeve |
| Stock dip slice | 8% per stock, 10 positions | Plus the pre-holiday SPY slice if active |
| 3x ETF slot | 15%, one position | RSI(2) < 10 |
| Single-symbol cap | `risk.allowance`: stock dip 8%; SPY may add 10% pre-holiday; 3x 15% | Orders above it are rejected |
| Catalyst per trade | 0.5% of equity at risk; 15% position cap (10% for 3x ETFs) | Risk-check rejects above it |
| Catalyst open risk | 2% of equity | Rejects above it |
| Catalyst gross | 30% of equity | Rejects above it |
| Catalyst count | 4 open, 6 new/day | Rejects above it |
| Catalyst score | >= 70 | Below 70 is not a ticket |
| Option premium | 1% of equity per trade | Rejects above it |
| Intraday flat-by | 15:10 ET; 12:10 ET on 27 Nov | No new intraday entries after it |
| Swing hold | 2 sessions at most | Exit on the next session |
| Day P&L -2% | soft stop | Risk sleeves halved, no new entries for the day |
| Day P&L -3% | daily kill | Everything to SGOV until the next session |
| Equity -6% from peak | drawdown kill | Everything to SGOV, wait 1 session, restart with a new peak |
| Owner `ballast stop` | manual kill | Same as daily kill until `ballast resume` |
| Orders per day | 40 | Extra orders rejected |
| Limit price vs last | within 3% (5% pre/post) | Otherwise rejected |
| Regime / event scaling | 1.0 (off) | The dip sleeves already stop new entries below SPY's 200-day average |

## Account check (before any trading step)

```bash
python -m ballast account-check
```

It must print `"ok": true`. If it fails, stop: no plan, no risk approval, no order. The binding is in
`state/moomoo.json`; the contest start is in `state/contest.json`. Never hardcode an account id.

## Risk Officer run (closing chain, after the Strategist, about 15:25 ET)

1. `python -m ballast risk-check` (inside the desk session's shared checkout; no pull needed).
2. Read `state/plan.json` and `state/approved.json` / `state/rejected.json`. Check by eye:
   - plan `day` is today, `missing_data` is empty, the equity in the plan matches the account snapshot
     within 0.5%;
   - every weight has a reason; nothing outside the universe; total risk within the limits above;
   - catalyst tickets have a score >= 70, a stop/target, and a source;
   - no new intraday entry after 15:10 ET (12:10 on 27 Nov).
3. Veto (write `[]` to `state/approved.json` and explain in `state/journal/notes.jsonl`) when:
   data is stale or missing for a held or bought symbol, the snapshot is older than 20 minutes, the
   account snapshot disagrees with the journal, the account check failed, or the Strategist flagged a
   halt or extreme news. A veto keeps old positions; it never adds risk. Sells that reduce risk may be
   kept while vetoing buys.
4. Append a short plain-language note:
   `{"day", "role": "risk", "verdict": "approved|partial|veto", "why"}`.
5. Hand the verdict back to the orchestrator (it commits and sends the Executor).

## Guard run (every hour at :15, 10:15-15:15 ET; to 12:15 on 27 Nov)

The orchestrator starts this run and sends you the message; you own the check, it owns the hand-off.
1. Refresh `state/account.json` and `state/snapshot.json` (read-only MCP + the ingest commands), then run
   `python -m ballast guard`.
2. If `mode` is `kill_day` or `kill_dd` and `kill_tickets` is not empty: commit and push the kill tickets,
   then tell the orchestrator: "kill tickets ready; send the Executor". You hold no order permission.
3. If `mode` is `soft`: note it; the next plan is smaller automatically.
4. If a catalyst position hits its stop, target or flat-by, `guard` writes `exit_tickets.json`; tell the
   orchestrator the same way.
5. If nothing is actionable, write one line and finish. Commit and push.

## Why these numbers

- The contest is 8 sessions. A -6% drawdown kill is wide enough to avoid selling a normal dip at the low,
  but it caps a bad contest. The old -0.75% / -1.25% / -2.5% ladder stopped the 8% slices too often
  (engine test, `docs/RESEARCH.md` step 4).
- The 30% cash target is the normal operating buffer for catalyst trades; the 5% hard floor is a last
  resort after a risk-asset buy. SGOV is the cash sleeve, so it is exempt from the floor.
- The catalyst sleeve is untested on intraday history. It is deliberately small: 0.5% per trade, 2%
  open risk, 30% gross. Drop a setup after 5 losing trades.
- Costs matter: at 10 bps per side the dip edge over T-bills can disappear. Use limit orders, large/mid
  caps, and do not churn SGOV.
