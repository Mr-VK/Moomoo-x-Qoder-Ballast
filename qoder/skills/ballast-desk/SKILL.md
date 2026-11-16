---
name: ballast-desk
description: Operate the Ballast trading desk. How the repo, the state files, the commands and the six agent roles fit together. Load this first in every Ballast session.
version: 2.0.0
---

# Ballast desk

Ballast is a risk-first, multi-agent trading desk for the Moomoo x Qoder AI Trading Agent Challenge.
It trades a moomoo **paper** account (USD 100,000 start) in liquid US stocks and ETFs (no penny stocks, no margin).
The contest profile is `config/active.yaml` (`BALLAST_CONFIG`); the product spec is `docs/PRD.md`.

## The idea in one paragraph
Two sleeves. **Core (rule-based, backtested):** near the close, buy an 8% slice of up to 10 liquid stocks in a
long-term uptrend that just had a sharp pullback (RSI(2) under 5), plus one 3x index ETF slot at 15% (RSI(2) under
10); exit on the bounce above the 5-day average, after 5 sessions, or on a 3-ATR stop. Idle money sits in SGOV,
with 30% kept as cash. **Catalyst (agent-found, rule-scored):** the Strategist finds news, theme and opening-range
ideas; `ballast ideas` scores each 0-100 and only 70+ becomes a ticket, risking 0.5% of equity to a hard stop,
intraday or held 2 sessions at most (skill `ballast-catalyst`). A risk officer can only shrink or block trades.
Kill switches (-2% soft, -3% day, -6% drawdown) stop new risk and flatten.

## Session setup (every agent, every run)
1. Work inside the repo checkout (attached as a resource, or `git clone` it). `cd` into it.
2. `pip install -r requirements.txt -q`
3. `git pull --rebase` so you see the other agents' latest state.
4. `python -m ballast session-info`. Stop (after one line in `state/journal/notes.jsonl`) when:
   - `is_session` is false (weekend, 26 Nov), or
   - you are an intraday role (Guardian, desk lead and the agents it delegates to) and `market_open_now` is
     false, except the pre-market run (`ballast-premarket`, 08:45 ET), which runs before the open. On the 27 Nov half day the market closes 13:00 ET; the `-hd` deployments run the chain at 12:20 ET.
   In a closing-chain session the desk lead does steps 1-4 once; the agents it delegates to share the same
   sandbox and checkout, so they skip straight to their role (no clone, no pull) and the lead commits at the end.
   The morning Researcher runs before the open and the Reporter after the close; they skip only on non-sessions.
5. Do your role's steps (below). 6. `git add state reports data && git commit -m "<role>: <day> <what>" && git push`.
   If the push is rejected, `git pull --rebase` and push again (never force-push).

## How the agents run on Qoder
- `ballast-morning` (08:05 ET): Researcher alone. Bars, events, account.
- `ballast-premarket` (08:45), `ballast-open` (09:50), `ballast-midday` (12:30, not 27 Nov): catalyst chains,
  desk lead -> Researcher -> Strategist -> Risk Officer -> Executor.
- `ballast-guardian` (:15 and :45, 10:15-15:45 ET; to 12:45 on 27 Nov): Guardian, with the Executor as its child
  for kill and exit tickets.
- `ballast-desk` (15:20 ET; 12:20 on 27 Nov): desk lead -> Researcher (snapshot) -> Strategist -> Risk Officer ->
  Executor, one session, one shared sandbox.
- `ballast-report` (16:10 ET; 13:10 on 27 Nov): Reporter alone.
- Manual: `ballast-discovery`, `ballast-desk-dryrun` (BALLAST_MODE=dry), `ballast-catalyst-now`,
  `ballast-kill-now`, `ballast-final`.

## Files (the only way agents talk to each other)
| File | Written by | Read by |
|---|---|---|
| `data/bars/<SYM>.json` or `.csv` | Researcher | everyone via `ballast` |
| `state/moomoo.json` | discovery run | Executor, Researcher (paper `acc_id`, `market` 100) |
| `state/orders.json` | Executor | Executor (re-price, idempotency) |
| `state/snapshot.json` | Researcher (`ballast snapshot`) | Strategist, Risk Officer, Guardian |
| `state/events.json` | Researcher | Strategist |
| `state/account.json` | Researcher (AM), Executor (after fills) | everyone |
| `state/plan.json`, `state/tickets.json` | Strategist (`plan`) | Risk Officer |
| `state/approved.json`, `state/rejected.json` | Risk Officer (`risk-check`) | Executor |
| `state/kill_tickets.json` | Guardian (`guard`) | Executor |
| `state/fills.json` | Executor | `record-fills` |
| `state/journal/*.jsonl` | the commands | Reporter, judges |
| `reports/` | Reporter (`eod`) | owner, deck |
| `state/STOP` | owner (`ballast stop`) | everyone: forces kill mode |

Formats:
- `account.json`: `{"as_of": ISO, "cash": 12345.67, "positions": {"SPY": 40, "SGOV": 600}, "prices": {"SPY": 590.1}}`
  (a list of `{"code": "US.SPY", "qty": 40, "price": 590.1}` also works).
- `snapshot.json`: `{"SPY": {"last": 590.1, "open": 588, "high": 592, "low": 587.5, "volume": 41000000}, ...}`
- `fills.json`: `[{"day": "2026-11-17", "symbol": "SPY", "side": "BUY", "qty": 40, "price": 590.15, "order_id": "..."}]`
- `events.json`: `{"2026-11-19": "NVDA earnings after close (QQQ/XLK risk)"}` (next-session events halve risk)

## Commands (all print JSON)
`python -m ballast symbols | check-data | fetch | snapshot | plan | risk-check | guard | record-fills | eod | status | session-info | stop | resume | backtest`

## Roles
- **Researcher**: bars, quotes, events, AM account snapshot. Never trades.
- **Strategist**: runs `plan`, explains the plan in plain words. Never trades.
- **Risk Officer**: runs `risk-check`, reviews every ticket and the rejections, can veto (empty `approved.json`) but never add.
- **Executor**: the only role allowed to place, modify or cancel orders. Places exactly what is in
  `approved.json` / `kill_tickets.json`, nothing else.
- **Guardian**: three checks a day in market hours (plus one at the start of the closing chain), runs `guard`;
  on a kill, delegates `kill_tickets.json` to its Executor child in the same session.
- **Desk lead**: sequences the closing chain; no planning, approval or trading power.
- **Reporter**: runs `eod`, writes the daily summary, keeps the dashboard and the deck material current.

## Rules that never bend
- Paper (SIMULATE) account only. If an MCP call would touch a REAL account, stop and report.
- Only symbols in `config/contest.yaml`. No options, no shorting, no margin.
- Never edit `config/contest.yaml` during the contest without the owner's written approval in the repo
  (`docs/DECISIONS.md` entry first).
- If anything is unclear or a file is stale (older than this session), do nothing risky: skip and report.

## Pitfalls
- moomoo paper orders are limit or market only (no STOP, no MOC): Ballast does not rely on broker stops. The
  Guardian is the stop.
- Times: US Eastern. SGT = ET + 13 h during the contest. The US market is closed 26 Nov; 27 Nov closes 13:00 ET.
