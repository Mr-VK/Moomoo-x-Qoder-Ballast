# Ballast spec kit

_Version 1.0, 16 Nov 2026. Status: build baseline. Owner: Karthik._

This is the build contract. The product requirements are in `docs/PRD.md`; the shared decisions are
in `SKILLS.md`; the history is in `docs/DECISIONS.md`. If this spec and a config file disagree about a
number, the config wins. If this spec and the PRD disagree about intent, the PRD wins.

Requirement language: **MUST** is a release blocker, **SHOULD** is expected unless there is a logged
reason, **MAY** is optional.

## 1. Scope

**In scope**
- US paper trading only: stocks, ETFs, leveraged ETFs, single-leg options.
- A rule-based daily core and an intraday catalyst sleeve.
- moomoo MCP for account, quotes, history, news and paper orders.
- Qoder Cloud Agents for the daily operating loop.
- A read-only Analyst and a monitoring dashboard.
- A complete audit trail: decisions, ideas, approvals, orders, fills, risk events, daily reports.
- A reusable, config-driven setup that another person can copy and run.

**Out of scope**
- Real-money trading, margin, shorting beyond the account's cash, penny stocks, HFT.
- Multi-leg options, futures, crypto, non-US markets.
- Tax, accounting, or personalised investment advice.
- A guarantee of profit or a fixed return.

## 2. System context and constraints

```mermaid
flowchart LR
  O[Owner] --> Q[Qoder Cloud Agents]
  Q --> C[Ballast CLI]
  C --> S[(state/ + reports/)]
  S --> G[GitHub]
  G --> D[Dashboard]
  G --> A[Read-only Analyst]
  C --> M[(moomoo MCP)]
  M --> P[(moomoo paper account)]
```

Hard constraints:
- The Qoder cloud sandbox cannot reach Yahoo Finance. Data MUST come from MCP,
  the shipped seed, or files the Strategist writes.
- moomoo paper orders are **LIMIT or MARKET only**. There is no STOP, MOC/LOC, or time-in-force field.
  The hourly Risk Officer `guard` run is the stop-loss mechanism.
- Order placement is **not idempotent**. Every order MUST carry the ticket id in its text/tag, and the
  Executor MUST check the day's order history before resending.
- The moomoo rate limit is about 100 requests/minute per IP, and Qoder MCP traffic shares an IP range.
  The client MUST back off on code `-11` and MUST NOT auto-retry an order.
- `trade:write` covers live and paper. Paper-only is enforced by disabling live tools for every agent
  and by never loading live credentials.
- Credits are finite: target <= 1,350 of the 1,500 Pro credits.

## 3. Functional requirements

| ID | Requirement | Acceptance |
|---|---|---|
| FR-01 | **Account binding.** The owner can bind one paper account; switching archives the old state and starts a clean contest journal. | `bind-account` writes `state/moomoo.json` + `state/contest.json`; a second account archives the first under `state/archive/`; no order path reads an account id from a prompt. |
| FR-02 | **MCP ingest.** The Strategist can turn raw MCP cash, position, quote, kline and calendar payloads into normalized files. | `ingest-account`, `ingest-snapshot`, `ingest-bars`, `ingest-calendar` accept the raw payloads and produce the documented shapes; malformed payloads fail with a clear error, not a silent zero. |
| FR-03 | **Session and freshness guard.** No plan or order on stale data. | `plan` refuses if the benchmark has no current-session bar; `session-info` respects the MCP calendar (26 Nov closed, 27 Nov half day); the dashboard shows a freshness banner. |
| FR-04 | **Core plan.** Produce target weights and tickets for the Active profile. | `plan` uses RSI(2), the 200-day trend, SPY regime, 3 stock + 2 ETF slots, slot rotation when the book is full (winner +6% first, else loser -3%), the 25% ceiling and the 6-position cap; idle money stays in cash; output includes a reason per position. |
| FR-05 | **Catalyst scoring.** Score each idea 0-100 and only take >= 70 (55-69 only with a recorded owner override). | `ideas` writes scored rows and tickets; hard rejects for penny stocks, illiquidity, wrong-side stops, reward:risk below 2.0/2.5, disabled shorts; score parts are auditable; the override is consumed by one run and logged. |
| FR-06 | **Independent risk check.** The Risk Officer can only shrink or veto. | `risk-check` rejects overweight, over-gross, over-position-count, over-order-count, price-band, cash-reserve, kill-mode and universe violations; approved and rejected lists are written. |
| FR-07 | **Executor-only orders.** Only the Executor can place paper orders. | The deployed toolset grants `sim_trade_input/modify/cancel_order` to the Executor only; every other agent has them disabled; live `trading_order_*` is disabled everywhere. |
| FR-08 | **Risk Officer guard and kill.** Hourly checks flatten risk assets on a kill and enforce catalyst exits. | `guard` writes kill/exit tickets, respects flat-by, and hands placement to the orchestrator/Executor; a manual `STOP` forces kill mode. |
| FR-09 | **Reporting and status.** Every step updates the audit trail and dashboard feed. | `eod` writes `reports/daily/<day>.md`, `reports/summary.json`, `reports/dashboard.html`; `reports/status.json` includes equity, positions, mode, orders, fills, agents, limits and per-position `at_risk`; `dashboard` rebuilds the page from status alone. The page is self-contained, has a freshness banner, agent dots (green within 45 min, amber otherwise), a mode pill, a refresh button and a 15-minute auto refresh, and works in light/dark on a phone. |
| FR-10 | **Read-only Analyst.** The owner and judges can ask questions without changing state. | The Analyst has no order tools and no write credentials; answers cite `status.json`, the journal or the PRD; it refuses order requests. |
| FR-11 | **Journal and audit.** Every decision is traceable. | `state/journal/{decisions,ideas,orders,fills,risk,equity,notes}.jsonl` is append-only; every order maps to a ticket, a risk verdict and a score/reason. |
| FR-12 | **Stop and resume.** The owner can stop new risk immediately. | `stop` writes `state/STOP` and a risk event; the next plan is kill mode; `resume` removes it. |
| FR-13 | **Reuse and portability.** A layman can copy the repo, edit one config file, connect a paper account, and run. | `QUICKSTART.md` works on a clean machine; `config/active.yaml` is the only file needed to change universe/weights/limits; `gate` and `backtest` run before go-live. |
| FR-14 | **Permissions and secrets.** Deny by default. | The tool denylist covers every MCP tool (104 at last count); no secret, `.env`, `data/` or `raw/` is committed; the GitHub token is fine-grained. |
| FR-15 | **Cost and observability.** Runs stay inside the credit budget and are visible. | Each deployment logs usage; the Orchestrator records total credits; it stops the chain on a failed step; the dashboard shows the last agent heartbeat. |

## 4. Non-functional requirements

- **Safety:** paper only, no margin, deny-by-default permissions, no secret in any prompt or file.
- **Reliability:** a failed data or order step stops the chain; no blind retry; state writes are atomic.
- **Auditability:** every order is reproducible from the journal: idea -> score -> risk verdict -> order
  -> fill -> report.
- **Freshness:** a trading plan requires a current-session benchmark bar; stale data is a hard error.
- **Latency:** a plan/risk-check chain should finish well inside the 25 minutes before the close; the
  dashboard may lag by up to 15 minutes.
- **Cost:** target <= 1,350 credits; the cheap model tier is used for one-command agents.
- **Portability:** no hardcoded account id, no cloud-only path, no Yahoo dependency for live planning.
- **Explainability:** every position has a thesis and an invalidation; every catalyst ticket has a
  score breakdown and sources.
- **Privacy:** account numbers and raw payloads stay out of git; the public dashboard shows only the
  paper account's aggregate/positions data that the owner chooses to publish.

## 5. Data contracts

### 5.1 Configuration (`config/active.yaml`)

| Key | Meaning | Active value |
|---|---|---|
| `account.start_equity` | Fallback contest start if no account snapshot exists | 100,000 |
| `portfolio.max_positions` | Open positions allowed at once, core + catalyst | 6 |
| `portfolio.max_position_pct` | Single-position ceiling after any trade | 0.25 |
| `portfolio.max_stock_positions` | Balance: at most this many single-stock core slots | 3 |
| `portfolio.rotate_win_gain` / `rotate_loss_gain` | When full: take a winner this high, else cut a loser this low | 0.06 / -0.03 |
| `portfolio.min_cash_reserve` | Hard cash floor after a risk-asset buy | 0.05 |
| `portfolio.max_gross_risk` | Core risk-asset gross cap | 0.95 |
| `portfolio.max_total_gross` | Core + catalyst hard gross cap | 0.98 |
| `portfolio.use_ballast` | Parking sleeve; false means idle money stays in cash | false |
| `portfolio.max_new_core_entries` | New core positions a single plan may open | 2 |
| `portfolio.correlation_buckets` | Groups that move together, capped as one bet (`name`, `symbols`, `max_weight`) | `us_large_beta` 0.35 |
| `dip_sleeves` | Core rules: symbols, max positions, weight, RSI, exit, hold, ATR stop, cushion gate, profit ladder | stock 3 x 15%; ETF 2 x 15%; lev off |
| `guided` | Owner-directed positions: `stop_atr` 1.0, `target_atr` 1.5, bank/breakeven/trail ladder, `exit_sma` 5 | enabled |
| `calendar` | Pre-holiday overlay | SPY +10% into 2026-11-25 |
| `risk` | Kills, order cap, price band | -2% / -3% / -6%, 40, 3% |
| `catalyst` | Score, reward:risk, override floor, risk, gross, count, flat-by, options | >=70, 2.0/2.5, 55, 0.5%, 30%, 2/4, 15:10/12:10, 1% |
| `execution` | Limit offset, fees, plan times, holidays, half days | 5 bps, $0.99, 15:35/12:35, 26 Nov, 27 Nov |
| `backtest.proxies` | SGOV history proxy | BIL |

`BALLAST_CONFIG` may point at another profile. `config/active.yaml` is the default; the old
`config/contest.yaml` is a fallback only.

### 5.2 State files (`state/`, override with `BALLAST_STATE`)

| File | Writer | Shape / purpose |
|---|---|---|
| `moomoo.json` | owner / `bind-account` | `{account_id, market, account_type, title, contest, start_equity, equity, cash, bound_at, source}` |
| `contest.json` | `bind-account` / `ensure_contest_start` | Frozen `{start_equity, start_at, account_id, market, account_type, title, contest, source}` |
| `account.json` | `ingest-account` | `{as_of, cash, positions{sym:qty}, prices{sym:last}, equity, start_equity, account_id, ...}` |
| `snapshot.json` | `ingest-snapshot` | `{SYM: {last, open, high, low, volume, prev_close, pre, after, overnight, update_time, ...}}` |
| `calendar.json` | `ingest-calendar` | `{YYYY-MM-DD: {type, seconds}}` |
| `events.json` | Strategist | `{YYYY-MM-DD: "confirmed event"}` |
| `override.json` | owner (`override`) | `{day, idea_id, note, at}`; same day only, consumed by one `ideas` run |
| `attention.json` | Risk Officer (`guard`) | `{kind: "manual_override", day, detail, best_score, at}` when nothing scored 70 in the 10:00-14:00 ET window |
| `plan.json` | `plan` | Target weights, reasons, diagnostics, pending core book |
| `tickets.json` | `plan` | Core order tickets |
| `approved.json` / `rejected.json` | `risk-check` | Risk verdicts |
| `fills.json` | Executor | Fill rows consumed by `record-fills` |
| `catalyst_book.json` | `record-fills` | Open catalyst positions with entry/stop/target/qty/horizon |
| `ideas.json` | Strategist | Raw catalyst ideas (consumed and cleared by `ideas`) |
| `exit_tickets.json` | `guard` (Risk Officer) | Exits |
| `kill_tickets.json` | `guard` (Risk Officer) | Kill flattens |
| `STOP` | owner / `stop` | If present, kill mode |
| `journal/*.jsonl` | all | Append-only decisions, ideas, orders, fills, risk, equity, notes |

`state/` is committed on purpose: it is the audit trail. `data/` and `raw/` are not.

### 5.3 Core ticket schema

```json
{
  "id": "2026-11-17-SPY-a1b2c3",
  "day": "2026-11-17",
  "symbol": "SPY",
  "side": "BUY",
  "qty": 10,
  "limit": 500.25,
  "order_type": "LIMIT",
  "tif": "DAY",
  "est_value": 5002.5,
  "target_weight": 0.05,
  "reason": "stock_dip entry: RSI(2) 3.1 < 5, above 200-day average, SPY in uptrend"
}
```

Catalyst tickets add: `sleeve: "catalyst"`, `action: "open"`, `idea_id`, `underlying`,
`instrument`, `position_side` (`long`/`short`), `session` (`regular`/`pre`/`post`), `horizon`
(`intraday`/`swing`), `stop`, `target`, `underlying_stop`, `underlying_target`, `money_at_risk`,
`score`, `sources`, and for options `option_symbol`/`option_premium` fields as applicable.

The Executor MUST send the ticket `id` in the order text/tag. The Executor MUST check the
day's `sim_trade_history_order_list` before any resend.

### 5.4 `reports/status.json`

Top-level keys: `as_of`, `profile`, `equity`, `cash`, `start_equity`, `contest_return`, `day_pnl`,
`mode`, `peak_equity`, `drawdown`, `stop_file`, `positions[]`, `orders_today[]`, `fills_today[]`,
`ideas_today[]`, `notes_today[]`, `agents{}`, `equity_curve[]`, `limits{}`.

The dashboard MUST show: equity, return, drawdown, mode, cash, positions, today's orders/fills,
agent heartbeat, limits, and a data-freshness banner. It auto-refreshes every 10-15 minutes and has a
manual refresh.

### 5.5 MCP tool matrix

The authoritative per-agent list is `docs/AGENTS.md` and `qoder/desk.yaml`. Summary:
- All agents: account reads and quote/history/news reads as needed by their role.
- Executor only: `sim_trade_input_order`, `sim_trade_modify_order`, `sim_trade_cancel_order`.
- Everyone: live `trading_order_*`, crypto order tools and `quote_modify_user_security` disabled.
- Risk Officer: no order tools; it writes kill/exit tickets and the orchestrator hands them to the Executor.
- Analyst: read-only; no order tools, no write credentials.
- The Strategist's research groups (news, fundamentals, sentiment, screens, own watchlist) are read-only.
  `quote_top_ten_brokers` is HK-only; there is no leaderboard or copy-trading endpoint (`docs/SOURCES.md`).

### 5.6 Error and edge behavior

| Case | Required behavior |
|---|---|
| Missing/stale benchmark bar | `plan` raises a clear stale-data error; no tickets |
| Missing binding/account | `account-check` fails; no trading step |
| Account id mismatch | `account-check` fails; the Executor reconciles before any order |
| Gate `session_materialization_busy` | back off per `Retry-After`, retry with the same idempotency key |
| Rate limit / code -11 | back off; never auto-retry an order |
| Rejected order | record the reason; the Risk Officer may shrink; never resubmit blindly |
| Partial fill | record the filled quantity; re-evaluate the remainder; do not assume full fill |
| Orphan position (not in book) | Risk Officer logs it and asks the owner; do not silently sell |
| Duplicate order risk | check history by ticket tag before resend |
| Kill mode | cancel new risk, sell every risk position, hold cash, journal the reason |
| Half day / holiday | `session-info` uses `calendar.json`; no plan outside a session |

## 6. Strategy specification

**Core (rule-based):** owner limits apply (D21): at most 6 open positions, 25% single-position ceiling,
at most 3 single-stock slots, idle money in cash. Buy liquid large/mid caps with RSI(2) < 10 while the
close is above the 200-day average and SPY is above its 200-day average; 3 slots at 15%. Fill 2 plain-ETF
slots at 15% the same way. Location gate (D28): the close must sit at least `min_cushion_atr` 1.0 ATR above
the 200-day, and the stop is `max(entry - stop_atr*ATR, sma200 - stop_beyond_sma_atr*ATR)` so it never
lands inside the line. Profit ladder: stop to breakeven at +0.5 ATR of high-water, trail 1.0 ATR from
+1.0 ATR, bank 50% at +1.5 ATR and run the rest at half weight. A trade that has been 0.1 ATR under its entry
and comes back into `[entry, entry + 0.5 ATR)` is sold with the small gain (D29). At most 2 new core entries
per session, and none on a session where the book cut a position. Exit above the 5-day average, at the next session if it
is a loser (below entry and below the 5-day), after 2 sessions if it is flat, at a 5-session hard cap if it
is a winner, or on the stop (D26).
When the book is full, take profit on a winner up 6%+ first, else cut a loser down 3%+ running toward its
stop. A +10% SPY overlay holds into 25 Nov. `us_large_beta` (SPY, DIA, QQQ, XLY, AMZN) is capped at 35% of
equity including guided and catalyst stock exposure; the plan scales members down, never up.

**Catalyst (agent-found, rule-scored):** the Strategist writes ideas with entry, stop, target, horizon,
catalyst text, strength and sources. `ideas` scores 0-100: reward:risk 40, trend 20, catalyst 20,
liquidity 10, stop sanity 10. Only >= 70 trades; a 55-69 idea needs the owner's one-day override. Risk
0.5% per trade, 2% open risk, 30% catalyst gross, 2 open, 4 new/day, reward:risk >= 2.0 (2.5 for
options/leveraged), losers leave at the next session, winners run to a 5-session hard cap, flat trades at
2 sessions, intraday flat by 15:10 (12:10 on 27 Nov). Single-leg **long** options use at most 1% of equity
as premium (1.5% at score 90+), 5-9 days to expiry, at most two option positions and 2% of equity in
premium across the book, with a -40% / +60% premium exit (1.5:1, owner 18 Nov: bank the 4-5% underlying move); short premium is not supported.
`put-scan` lists failed rallies for the `failed_rally_put` playbook. Shorts are allowed on liquid large caps.
A **long** idea must clear the D28 location gate: entry at least `long_min_cushion_atr` 1.0 ATR above the
200-day, and a stop no more than `long_stop_beyond_sma_atr` 0.25 ATR under it; either failure is a hard
reject. The 2:1 floor (2.5 options/leveraged) therefore applies to setups whose target is reachable in the
stated horizon; a swing target that would need 2+ sigma in two sessions fails the playbook check instead.

**Risk:** soft at -2% (half risk, no new entries), daily kill at -3%, drawdown kill at -6% with a
1-session cool-off; kills sell every risk position and hold cash. 40 orders/day, 3% price band, no
margin. The Risk Officer can only shrink or veto; `guard` writes the attention flag when nothing has
scored 70 by 14:00 ET.

**Execution:** marketable LIMIT orders at last +/- 5 bps, sells before buys, one re-price, tag every
order with the ticket id. Paper orders have no STOP; the hourly Risk Officer `guard` is the stop.

**Backtest (compliant geometry, 10 years, 2,245 step-1 simulated 8-session contests):** 49% positive, median
0.0%, 1-in-20 good +2.9%, 1-in-20 bad -2.8%, drawdown kill in 12% of windows, CAGR 4.1%, max drawdown
-18.7%, Sharpe 0.45, average gross 42%. The same windows for SPY: 63% positive, 5th percentile -4.6%. Desk-vs-SPY claims use the 2,245-window basis above; the 502-window step-5 contest sample of the same run gives 45.8% positive and is used only for the desk's own distribution (`reports/backtest/gate_active.json`).
The old 10 x 8% + 70% SGOV book scored higher (Sharpe 0.71) but breaks the owner's limits. The catalyst
sleeve has no historical intraday backtest and is judged live by hit rate and average R. Survivorship
bias is present in the stock list.

## 7. Operating schedule (ET)

| Time | Run | Notes |
|---|---|---|
| 08:45 | Pre-market | Full chain: data refresh, research, plan, risk, execute; extended-hours limits allowed |
| 09:50 | Open | Full chain; opening-range and news follow-through |
| 12:30 | Midday | Full chain (not 27 Nov) |
| :15 every hour, 10:15-15:15 | Guard | Risk Officer: kills, stops, targets, flat-by; Executor only if tickets |
| 15:20 | Closing chain | Full chain: snapshot, plan, risk-check, execute |
| 16:10 | Report | Orchestrator: EOD report and status |
| 27 Nov | Half day | Close 13:00; plan 12:20; guard to 12:15; report 13:10 |

26 Nov is closed and MUST be skipped.

## 8. Test and acceptance

**Automated:** `python -m pytest -q` (48 tests at baseline). New work MUST keep the suite green and add
tests for any new risk or account path.

**Go-live checklist**
- [ ] `account-check --require-contest` is `ok: true` for the contest account.
- [ ] `session-info` matches the MCP calendar for 17, 26 and 27 Nov.
- [ ] `plan` runs on a current-session snapshot and produces staged tickets.
- [ ] `risk-check` approves/rejects with reasons; no order exceeds a limit.
- [ ] A dry run places nothing; a 1-share paper smoke order is tagged and reconciled.
- [ ] `guard` can flatten a test position to cash and writes `attention.json` when no idea scores 70.
- [ ] `eod` writes the report and `status.json`; the dashboard shows the same equity.
- [ ] The Analyst answers a question with a citation and refuses an order request.
- [ ] No secret, `.env`, `data/` or `raw/` is tracked; the denylist test passes.
- [ ] Credit usage is inside the budget after the dry run.

## 9. Reuse and portability

**What a new user changes without code**
- Universe, weights, RSI/exit rules, kill limits, catalyst limits, schedule, holidays and half days.
- The paper account (one `bind-account` command).
- The dashboard host and public/private visibility.

**What needs code**
- A different broker or data source (new adapter).
- A new instrument type or a new order type.
- A new agent role or a new deployment.

**Layman path (also in `QUICKSTART.md`)**
1. Clone the repo and install the requirements.
2. Install the seed bars.
3. Edit `config/active.yaml` for your universe and limits.
4. Run `python -m ballast gate` (or `backtest`) and read the risk metrics.
5. Bind your paper account and ingest the MCP snapshot.
6. Run a dry run, then start the daily schedule.
7. Read the dashboard; stop with `python -m ballast stop`.

**Acceptance for reuse:** a new operator can complete steps 1-5 and see a plan and a dashboard without
reading the source code. If they cannot, the docs are not done.

## 10. Security and permissions

- Deny by default. The MCP toolset is an allowlist; every known tool not granted is disabled.
- The denylist MUST cover the full 104-tool catalog, not just the tools we happened to see.
- The Executor is the only order-placing agent; the Risk Officer writes kill/exit tickets and the
  Orchestrator hands them to the Executor.
- No live order tools, no crypto order tools, no `quote:write` in the OAuth grant.
- No secrets in git, prompts, logs or state. Raw account payloads go to `raw/` and are gitignored.
- The GitHub token is fine-grained to `Mr-VK/Ballast`, Contents RW + Metadata R only.

## 11. Open decisions

| ID | Question | Owner | Default if not answered |
|---|---|---|---|
| D06 | 15:10/12:10 flat-by vs 15:45/12:45 | Owner | 15:10/12:10 (build default) |
| D07 | 98% total gross + 5% cash floor | Owner | enabled (build default) |
| D14 | Credit/model plan | Owner | Pro, <= 1,350 credits |
| D10 | Dashboard hosting | Owner | public `BallastStatus` repo + Qoder Sites/GH Pages |
| D15 | Contest account details | Owner | none; no contest trading until bound |

## 12. Change protocol

For any feature or behaviour change, add a short spec to this file or a new file in `docs/specs/` with:
1. **Problem:** what is wrong or missing.
2. **Requirement:** one testable sentence with an ID.
3. **Interface:** inputs, outputs, files, tools.
4. **Risk:** what could break; the rollback.
5. **Acceptance:** the test or checklist that proves it.
6. **Decision:** link the `docs/DECISIONS.md` entry.

Then update the PRD if the user-facing requirement changed, and append to `state/journal/notes.jsonl` if another agent must act.

## 13. Glossary

See `SKILLS.md` §9. Additional terms: **TATR/ATR** = average true range; **ADV** = average daily dollar
volume; **R** = reward multiple; **flat-by** = no new intraday entries after this ET time; **binding** =
the account identity file; **kill** = sell every risk position and hold cash, blocking new risk.
