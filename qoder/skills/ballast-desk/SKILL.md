---
name: ballast-desk
description: Operate the Ballast trading desk. How the repo, the state files, the commands and the four agent roles (orchestrator + strategist + risk officer + executor) fit together. Load this first in every Ballast session.
version: 3.6.0
---

# Ballast desk

**Start here:** the repository is mounted at `/data/workspace/ballast`. Run every command from that
directory (`cd /data/workspace/ballast`) — not from `/data`, `/mnt` or the home directory. If a path looks
empty, you are in the wrong place.

Ballast is a risk-first, multi-agent trading desk for the Moomoo x Qoder AI Trading Agent Challenge.
It trades a moomoo **paper** account (USD 100,000 start) in liquid **US** stocks and ETFs (no penny stocks, no
margin). There is no HK, SG, JP or CN exposure, news or calendar in this desk.
The contest profile is `config/active.yaml` (`BALLAST_CONFIG`); the product spec is `docs/PRD.md`; the build
contract is `docs/SPEC.md`; the shared decisions are in `SKILLS.md`; the source inventory is `docs/SOURCES.md`.
Read `SKILLS.md` and `HANDOFF.md` first.

## The idea in one paragraph
Owner limits are hard: **at most 6 open positions, no position above 25% of equity, a mix of stocks and
ETFs, reward:risk 2:1 (2.5:1 for leveraged), and idle money in cash** (no SGOV sleeve). **Core
(rule-based):** near the close, buy a 15% slice of up to 3 liquid stocks in a long-term uptrend that just
had a sharp pullback (RSI(2) under 10), plus up to 2 plain-index ETFs at 15%; exit on the bounce above
the 5-day average, at the next session if it is a loser, after 2 sessions if it is flat, at a 5-session
hard cap if it is a winner, or on the stop (owner rule, D26). A new long also needs **1.0 ATR of room above
its 200-day**, with the stop placed just under that line (D28); profit is banked in pieces (breakeven at
+0.5 ATR, 50% out at +1.5 ATR, 1.0 ATR trail) and at most 2 new core entries are staged per session, never on
a session where the book cut a position. SPY, DIA, QQQ, XLY and AMZN are one `us_large_beta` bet capped at
35% of equity (D28). When the book is full the plan first takes
profit on a winner up 6%+ and otherwise cuts a loser down 3%+ that is running toward its stop, before it
opens another name. **Catalyst (agent-found, rule-scored):** the Strategist researches news, sentiment,
fundamentals and opening-range setups; `ballast ideas` scores each 0-100 and only 70+ becomes a ticket
(owner override can accept 55-69 with a note), risking 0.5% of equity to a hard stop; swing trades that are not
winners at the next session are cut, winners run to 5 sessions (skill `ballast-catalyst`). If it is 10:00-14:00 ET and nothing has scored 70, `guard`
writes `state/attention.json` and the dashboard shows ACTION REQUIRED. The Risk Officer can only shrink
or block trades. Options are long premium only (5-9 DTE, 1% of equity per trade, two slots); `ballast put-scan` lists failed rallies. Kill switches (-2% soft, -3% day, -6% drawdown) sell every risk position and hold cash.

## Guided book: owner-directed positions (D24)
The owner may ask for a discretionary starter position (17 Nov: "buy minimally ... 10-20% per position,
guided"). Those live in `state/guided.json` (`qty`, `entry`, `stop`, `target`, `atr10`, `opened`,
`max_sessions`, `status` pending/open, `ticket`, `note`), sized inside the 25% ceiling and counted in the
6-position limit. `plan` excludes any guided symbol, so the rule sleeves neither sell it at the close nor
open a second core position on top; `guard` writes the exit ticket when the stop, the target, the session
limit or a kill switch is hit. From D28 a guided position is managed by the `guided:` block: stop 1 ATR,
target 1.5 ATR, stop to breakeven at +0.5 ATR, half banked at +1.5 ATR, the
runner trailing 1.0 ATR. A guided entry starts `pending` and `record-fills` flips it to `open` at the
real fill price. Never add a guided name to `approved.json` without an owner instruction recorded in
`docs/DECISIONS.md`.

## Playbooks: one action plan per setup (owner rule, 17 Nov)
No single recipe fits every stock or ETF. Every catalyst idea names a playbook from `config/active.yaml`
(`playbooks:`): `catalyst_momentum`, `opening_range_break`, `gap_fill_fade` or `trend_continuation`; the
rule-based dip sleeves are `pullback_bounce`. `ballast ideas` rejects an idea whose session, horizon, stop
band or reward:risk does not fit its plan, and the guard moves the stop to breakeven at +1R and trails it by
the plan's ATR distance. Pre-market and after-hours entries happen only when the plan allows them (after
hours only at strength 3). The dashboard's Trade history shows why every trade was entered and exited, and a
per-playbook P&L table, so a losing setup can be changed or dropped instead of repeated. Its Watchlist
section shows every name the desk can act on with its status (`armed`, `near`, `watch`, `blocked`, `held`,
`news`, `event`), RSI(2) and distance to the 200-day, plus the exact trigger; the (i) panel explains it.

## The four roles (3 workers + 1 orchestrator)
- **Orchestrator** (`ballast-orchestrator`): runs the chains and guard checks, delegates in a fixed order,
  commits, and writes the daily report/dashboard/final package. No analysis, approval or trading power.
- **Strategist** (`ballast-strategist`): data, news/sentiment/fundamentals research, catalyst ideas, core plan.
  Never trades. Replaces the old Researcher + Strategist.
- **Risk Officer** (`ballast-risk-officer`): independent `risk-check`, plus the hourly `guard` run. Can approve,
  shrink or veto planned tickets. Writes `exit_tickets.json` / `kill_tickets.json`, never places an order.
  Replaces the old Risk Officer + Guardian.
- **Executor** (`ballast-executor`): the only role allowed to place, modify or cancel orders. Places exactly
  what is in `approved.json` / `exit_tickets.json` / `kill_tickets.json`, nothing else.

## Session setup (orchestrator; children skip)
1. Work inside the repo checkout (attached as a resource, or `git clone` it). `cd` into it.
2. `pip install -r requirements.txt -q`
3. `git pull --rebase` so you see the other agents' latest state.
4. `python -m ballast session-info`. Stop (after one line in `state/journal/notes.jsonl`) when:
   - `is_session` is false (weekend, 26 Nov), or
   - the run is not the pre-market run and `market_open_now` is false. The pre-market chain (08:45 ET) runs
     before the open. On the 27 Nov half day the market closes 13:00 ET; the `-hd` deployments run at 12:20 ET.
5. Run `python -m ballast account-check`; if it fails, stop and write the problem in the journal.
6. Run the chain. In a chain session the orchestrator does steps 1-5 once; the agents it delegates to share the
   same sandbox and checkout, so they skip straight to their role (no clone, no pull) and the orchestrator
   commits at the end.
7. `git add state reports && git commit -m "<role>: <day> <what>" && git push`.
   Never commit `data/` or `raw/`. If the push is rejected, `git pull --rebase` and push again (never force-push).

## How the agents run on Qoder
- `ballast-premarket` (08:45 ET), `ballast-open` (09:50), `ballast-midday` (12:30, not 27 Nov):
  orchestrator -> Strategist -> Risk Officer -> Executor. The pre-market chain refreshes bars, account,
  quotes, calendar and events before it looks for catalysts; there is no separate morning session.
- `ballast-guard` (every hour at :15, 10:15-15:15 ET; 10:15-12:15 on 27 Nov):
  orchestrator -> Risk Officer (refresh account/snapshot, run `guard`) -> Executor only if tickets exist.
- `ballast-close` (15:20 ET; 12:20 on 27 Nov): orchestrator -> Strategist (snapshot + core plan + swing
  catalysts) -> Risk Officer -> Executor. No new intraday entry after 15:10 ET (12:10 on 27 Nov).
- `ballast-report` (16:10 ET; 13:10 on 27 Nov): orchestrator runs `eod`, writes the daily note and dashboard.
- Manual: `ballast-discovery` (Strategist), `ballast-desk-dryrun` (`BALLAST_MODE=dry`),
  `ballast-catalyst-now`, `ballast-kill-now`, `ballast-final`.

## Files (the only way agents talk to each other)
| File | Written by | Read by |
|---|---|---|
| `data/bars/<SYM>.json` or `.csv` | Strategist | everyone via `ballast` |
| `state/moomoo.json` | owner (`bind-account`) | Executor, Risk Officer (paper account binding) |
| `state/contest.json` | `bind-account` / first snapshot | Orchestrator, Risk Officer (frozen start equity) |
| `state/calendar.json` | Strategist (`ingest-calendar`) | `session-info` (holidays/half days) |
| `state/orders.json` | Executor | Executor (re-price, idempotency) |
| `state/snapshot.json` | Strategist (`ingest-snapshot`); Risk Officer on a guard refresh | Strategist, Risk Officer |
| `state/events.json` | Strategist | Strategist (next-session events halve risk) |
| `state/account.json` | Strategist (`ingest-account`); Executor after fills; Risk Officer on a guard refresh | everyone |
| `state/plan.json`, `state/tickets.json` | Strategist (`plan`) | Risk Officer |
| `state/approved.json`, `state/rejected.json` | Risk Officer (`risk-check`) | Executor |
| `state/kill_tickets.json` | Risk Officer (`guard`) | Executor |
| `state/exit_tickets.json` | Risk Officer (`guard`) | Executor |
| `state/catalyst_book.json` | `record-fills` | Risk Officer, Orchestrator |
| `state/guided.json` | owner/orchestrator (D24), `record-fills` | `plan`, `guard` |
| `state/link.json` | any agent after a moomoo call (`link-check`) | dashboard (link pill + banner) |
| `state/ideas.json` | Strategist | `ideas` (then cleared) |
| `state/override.json` | owner (`ballast override`) | `ideas` (same day only; consumed once) |
| `state/attention.json` | Risk Officer (`guard`) | Orchestrator, dashboard (ACTION REQUIRED banner) |
| `state/fills.json` | Executor | `record-fills` |
| `state/journal/*.jsonl` | the commands | Orchestrator, judges |
| `reports/` | Orchestrator (`eod`) | owner, deck |
| `state/STOP` | owner (`ballast stop`) | everyone: forces kill mode |

One writer per file **per run**: the Strategist refreshes account/snapshot in the planning chain; the Risk
Officer refreshes the same two files in a guard run. Never write them concurrently.

Formats:
- `account.json`: `{"as_of": ISO, "cash": 12345.67, "positions": {"SPY": 40, "QQQ": 20}, "prices": {"SPY": 590.1}}`
  (a list of `{"code": "US.SPY", "qty": 40, "price": 590.1}` also works).
- `snapshot.json`: `{"SPY": {"last": 590.1, "open": 588, "high": 592, "low": 587.5, "volume": 41000000}, ...}`
- `fills.json`: `[{"day": "2026-11-17", "symbol": "SPY", "side": "BUY", "qty": 40, "price": 590.15, "order_id": "..."}]`
- `events.json`: `{"2026-11-19": "NVDA earnings after close (QQQ/XLK risk)"}` (next-session events halve risk)

## Commands (all print JSON)
`python -m ballast symbols | check-data | fetch | snapshot | plan | risk-check | guard | record-fills | eod | dashboard | status | session-info | stop | resume | ideas | watchlist | override | book-set-tp | backtest | bind-account | ingest-account | ingest-snapshot | ingest-bars | ingest-calendar | account-check | account | seed-bars`

## Rules that never bend
- Paper (SIMULATE) account only. If an MCP call would touch a REAL account, stop and report.
- Owner limits: **6 positions max, 25% single-position ceiling, at most 3 single-stock slots**, a stock/ETF
  mix, reward:risk 2:1 (2.5:1 leveraged), and idle money in cash. `plan`, `risk-check` and `catalyst.check`
  enforce them; an agent never raises them.
- Only symbols in `config/active.yaml`. Shorts and single-leg options only through catalyst tickets, with
  the catalyst limits; no margin. Leveraged ETFs only through a scored catalyst at 2.5:1 or better.
- Confidence is 70+ per trade. A 55-69 idea needs the owner's `ballast override --idea-id ... --note ...`
  for that day; the override is consumed by one scoring run and logged. Never inflate a score.
- Never edit `config/active.yaml` during the contest without the owner's written approval in the repo
  (`docs/DECISIONS.md` entry first).
- If anything is unclear or a file is stale (older than this session), do nothing risky: skip and report.
- The leaderboard copy-trading button in the moomoo app is not an API and is not part of Ballast; see
  `docs/SOURCES.md`. Do not copy trades from other users.

## Pitfalls
- moomoo paper orders are limit or market only (no STOP, no MOC): Ballast does not rely on broker stops. The
  hourly Risk Officer `guard` run is the stop.
- Times: US Eastern. SGT = ET + 13 h during the contest. The US market is closed 26 Nov; 27 Nov closes 13:00 ET.
- `quote_top_ten_brokers` is HK-only; do not use it for the US contest. `quote_community_search` returns posts,
  not positions. `quote_user_security` reads only your own watchlist.
