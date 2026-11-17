---
name: ballast-risk
description: Risk Officer playbook for Ballast (risk check and hourly guard). Active-profile limits, kill switches, account checks, how to review a plan, when to veto, and how to write the risk notes judges will read.
version: 3.3.0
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
| Open positions | 6 at most (core + catalyst) | A seventh is rejected: exit one first |
| Single-position ceiling | 25% of equity | Post-trade weight above it is rejected |
| Cash floor | 5% after any risk-asset buy | Idle money is cash; there is no SGOV offset |
| Stock dip slots | 3 x 15% | RSI(2) < 10, above the 200-day average with >= 1.0 ATR of cushion (D28) |
| Plain-ETF slots | 2 x 15% | Same rules; keeps a stock/ETF mix |
| New core entries | 2 per session, none after a cut | `plan` stages the rest; a cut session blocks new risk |
| Correlation bucket | `us_large_beta` <= 35% of equity | SPY, DIA, QQQ, XLY, AMZN counted together, guided included |
| Long stop placement | `max(entry - stop_atr*ATR, sma200 - 0.25*ATR)` | The stop never lands inside the 200-day |
| Profit ladder (longs) | breakeven +0.5 ATR, bank 50% +1.5 ATR, trail 1.0 ATR | Scaled runners stay at half weight under D26 |
| Guided levels | stop 1 ATR, target 1.5 ATR | `guided:` block; same bank/breakeven/trail ladder |
| Rotation when full | winner +6% first, else loser -3% | `plan` frees the slot and logs the reason |
| Pre-holiday overlay | SPY +10% into 25 Nov | Counts toward the 25% ceiling and the 6-position cap |
| Leveraged ETFs | catalyst only, 2.5:1 or better | Not a core slot |
| Catalyst per trade | 0.5% of equity at risk; 20% position cap (10% for 3x) | Risk-check rejects above it |
| Catalyst reward:risk | >= 2.0 (>= 2.5 for options/leveraged) | A hard reject in `catalyst.score_idea` |
| Catalyst location (longs) | >= 1.0 ATR above the 200-day, stop <= 0.25 ATR under it | A hard reject: the thesis dies before the stop |
| Catalyst playbook | one of the 4 plans in `config/active.yaml` -> `playbooks` | Session, horizon, stop band and R:R are checked; a mismatch is a hard reject |
| Catalyst open risk | 2% of equity | Rejects above it |
| Catalyst gross | 30% of equity | Rejects above it |
| Catalyst count | 2 open, 4 new/day | Rejects above it |
| Catalyst score | >= 70; 55-69 only with an owner override | Below 70 is not a ticket |
| Option premium | 1% of equity per trade (1.5% at score 90+) | Rejects above it |
| Option book | 2 positions, 2% of equity in premium | Rejects the third or the excess |
| Option expiry | 5-9 days at entry | A 3-day or 0DTE put is rejected |
| Intraday flat-by | 15:10 ET; 12:10 ET on 27 Nov | No new intraday entries after it |
| Swing hold | 2 sessions at most | Losers at the next session; winners to a 5-session cap |
| Day P&L -2% | soft stop | Risk sleeves halved, no new entries for the day |
| Day P&L -3% | daily kill | Sell every risk position, hold cash until the next session |
| Equity -6% from peak | drawdown kill | Sell every risk position, hold cash, 1-session cool-off |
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
     no position above 25% and no more than 6 positions after the plan (core + catalyst);
   - catalyst tickets have a score >= 70 (or a logged owner override and score 55-69), reward:risk >= 2.0
     (2.5 leveraged/options), a stop/target, and a source;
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
4. If a **guided** position (owner-directed, `state/guided.json`) hits its stop, the +1.5 ATR bank (half the
   position), the next-session loser cut or the 5-session winner cap,
   or the day is a kill, `guard` writes an `exit_tickets.json` SELL for it in the same run. It also rewrites
   the stored stop when the trade has earned breakeven (+0.5 ATR) or the 1.0 ATR trail. Those tickets are
   the only stop a guided position has (moomoo paper has no broker stops). If a catalyst position hits its stop, target or flat-by, `guard` writes `exit_tickets.json`; tell the
   orchestrator the same way. `guard` also trails each catalyst stop by its playbook (`trail_moves`):
   breakeven at +1R, then 1.5-2 ATR behind the high (gap fades and opening-range breaks have no trail).
   Never widen a stop the guard has tightened.
5. If `guard` writes `state/attention.json` (10:00-14:00 ET, normal mode, no catalyst order or ticket and
   no idea scored 70), say so in your note and hand it to the orchestrator: the owner may approve a 55-69
   idea with `ballast override`. Do not lower the score yourself.
6. If nothing is actionable, write one line and finish. Commit and push.

## Why these numbers

- The owner set the shape: 6 positions, 25% ceiling, a stock/ETF mix, 2:1 (2.5:1 leveraged) reward:risk,
  and idle money in cash. The compliant backtest (10 years, 2,245 eight-session windows) is Sharpe 0.45,
  49% of windows positive, 5th-percentile window -2.8% vs -4.6% for SPY, drawdown kill in 12% of windows.
  The bigger old book scored higher (Sharpe 0.71) but held 10+ positions and 70% SGOV, which is out.
- Kills sell every risk position and hold cash; there is no T-bill sleeve to rotate into.
- The catalyst sleeve is untested on intraday history. It is deliberately small: 0.5% per trade, 2%
  open risk, 30% gross, 2 open slots. Drop a setup after 5 losing trades.
- Costs matter: at 10 bps per side the dip edge can disappear. Use limit orders, large/mid caps, and do
  not churn positions to chase a seventh name.
- D28 (owner: "take profit when it matters"): a 2:1 floor paired with a 3-ATR stop asks for a target that two
  sessions rarely reach - on AMZN that was 292.24, 2.2 sigma away - so the floor was true on paper and never
  paid. Longs are now located above the 200-day, stopped just under it, and banked in pieces (breakeven,
  half at +1.5 ATR, trail), while the 2:1 / 2.5:1 floor keeps governing intraday catalyst and option tickets
  whose targets are reachable in their horizon. Replayed on 16 Nov bars, the gate blocks CRM, SPY and DIA;
  CRM (0.05 ATR above its 200-day) broke the line the next morning.
