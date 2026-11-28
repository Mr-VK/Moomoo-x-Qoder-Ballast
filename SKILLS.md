# SKILLS.md: shared memory and decisions

_Last updated: 17 Nov 2026, SGT. Owner: Karthik. Repo: `Mr-VK/Ballast`._

This is **not** a Qoder skill. It is the read-first memory file for every Ballast agent and human
thread. Read it before your role skill. It tells you what we are doing, what has been decided, where
the source of truth is, and what you must never do.

## 1. The brief in one paragraph

Ballast is a paper-trading desk for the **Moomoo x Qoder AI Trading Agent Challenge** (Singapore,
Nov 2026). It runs a $100,000 US paper account for 8 sessions: 17-20 and 23-25 Nov full days, 26 Nov
closed, and 27 Nov a half day (13:00 ET close). Submission is 30 Nov 23:59 SGT; finals are 8 Dec.
The product must produce a **credible, risk-adjusted return** through a repeatable process, and it
must be **reusable**: another person can copy the repo, edit one config file, connect their own
paper account, and run the same daily loop. "Standardized" means a standardized process and risk
limits, **not** a guaranteed or fixed return.

## 2. Non-negotiables

- **Paper only.** Live `trading_order_*` and crypto order tools are disabled for every agent. Only the
  Executor may call `sim_trade_input_order`, `sim_trade_modify_order`, or `sim_trade_cancel_order`.
- **MCP only** for market data, account data and orders. No OpenD anywhere in this project.
- **No margin beyond cash. No penny stocks. No high-frequency trading.**
- **No secrets in the repo.** The GitHub token is fine-grained to `Mr-VK/Ballast` (Contents RW,
  Metadata R) and lives in the owner's password manager. Never commit `.env`, credentials, raw
  account payloads, or downloaded market data (`data/`, `raw/`).
- The moomoo OAuth grant **skips `quote:write`**. Never load live-account credentials into an agent.
- **No trade on stale or missing data.** Stop and report instead.
- **A broker field is a claim, not a fact.** Never book a fill whose price falls outside the instrument's own
  traded range: report it and keep it out of our own return (24 Nov SNDK mark, `docs/RESULTS.md` §"The 32 points between the two headlines").
  With a short book open, `total_asset` is the only equity field that reconciles, and `cost_price` re-bases
  after a partial sell, so the ledger keeps its own entry prices.
- If a decision, permission or data shape is unclear, stop and ask the owner. Log the question in
  `state/journal/notes.jsonl`. Do not improvise a trade.
- Nothing here is investment advice. Backtests and paper results do not predict live results.

## 3. Read order and source of truth

| Question | Read |
|---|---|
| What are we doing, and what is decided? | `SKILLS.md` (this file) |
| What is in flight, and what did the owner last ask? | `state/journal/notes.jsonl` (chronological) + `docs/RUNBOOK.md` |
| What must the product do, for whom, and how is it judged? | `docs/PRD.md` |
| What are the interfaces, data shapes and acceptance tests? | `docs/SPEC.md` |
| Which news, sentiment, fundamentals and backtest sources are allowed? | `docs/SOURCES.md` |
| What are the live numbers? | `config/active.yaml` |
| What is the bound account and contest start? | `state/moomoo.json`, `state/contest.json` |
| What happened? | `state/journal/*.jsonl`, `reports/status.json` |
| Why was a choice made? | `docs/DECISIONS.md` (append-only history) |
| How do I run or port it? | `QUICKSTART.md`, `docs/PORTING.md` |
| What does my role do? | `qoder/skills/<role>/SKILL.md` |

Rules of precedence:
1. **Numbers and limits:** `config/active.yaml` wins over prose.
2. **Account identity:** `state/moomoo.json` + `state/contest.json` win; account IDs are never
   hardcoded in prompts or code.
3. **Requirements:** `docs/PRD.md` wins for intent; `docs/SPEC.md` wins for interfaces.
4. **History:** `docs/DECISIONS.md` is never rewritten; supersede with a new dated entry.
5. If two docs disagree, use the rule above, then log the correction. Do not silently pick one.

## 4. Decisions

Statuses: **Approved** (owner or contest rule), **Build default** (implemented; owner can change),
**Open** (needs the owner).

| ID | Date | Decision | Status | Where |
|---|---|---|---|---|
| D01 | 16 Nov | 8 US paper sessions; $100k; submission 30 Nov 23:59 SGT; finals 8 Dec | Approved | PRD |
| D02 | 16 Nov | MCP only for data/account/orders; no OpenD | Approved | SPEC §2 |
| D03 | 16 Nov | Active profile: stock dip 10 x 8% + one 3x ETF slot at 15%; SGOV ballast; 30% cash target | **Superseded by D21** | `config/active.yaml` |
| D04 | 16 Nov | Kills -2% soft / -3% day / -6% drawdown; 40 orders/day; 3% price band | Approved | `config/active.yaml` |
| D05 | 16 Nov | Catalyst sleeve: score >= 70, 0.5% risk/trade, 2% open risk, 30% gross, <= 2 swing sessions, 1% option premium, shorts allowed. Counts updated by D21: 2 open, 4 new/day; reward:risk floor 2.0 (2.5 leveraged/options) | Approved | `config/active.yaml`, `ballast/catalyst.py` |
| D06 | 16 Nov | Intraday entries stop at **15:10 ET**, half day **12:10 ET** (was 15:45/12:45) | Build default; owner confirm | `config/active.yaml` |
| D07 | 16 Nov | Combined core + catalyst gross ceiling **98%**, hard cash floor **5%** after any risk-asset buy. The SGOV exemption is void since D21 (no SGOV sleeve); the floor applies to every buy | Build default; owner confirm | `config/active.yaml`, `ballast/risk.py` |
| D08 | 16 Nov | Account switch is a **binding**, not a config edit: `bind-account` archives the old journal and starts a clean contest journal | Approved | `ballast/live.py`, CLI |
| D09 | 16 Nov | Data path is MCP-first; the cloud cannot reach Yahoo; ship a recent-bar seed and refresh from MCP | Approved | `ballast/data.py`, `seed/` |
| D10 | 16 Nov | Dashboard and Ballast Analyst are built in Qoder; Analyst is read-only, Forward mode with A2A, fed by `reports/status.json` and the journal. Dashboard is also generated by `ballast dashboard` and mirrored (paper-only) to the public `BallastStatus` repo | Approved in principle; owner adds the mirror token and enables Pages | `docs/QODER_BUILD.md`, `qoder/github/status-mirror.yml` |
| D11 | 16 Nov | 7 agents, 5 skills, 15 deployments (10 scheduled + 5 manual) | Superseded by D18 | `qoder/desk.yaml` |
| D12 | 16 Nov | "Standardized returns" means a repeatable process and limits, not a promise; report risk-adjusted metrics, not just raw return | Approved framing | PRD §3 |
| D13 | 16 Nov | Shorts and single-leg options are experiments; drop a setup after 5 losing trades or a hard broker rejection | Approved | PRD §7 |
| D14 | 16 Nov | Credit target <= 1,350 of the 1,500 Pro credits; hard stop if usage approaches the cap | Closed 28 Nov — 1,808 used, the hourly guard roughly doubled the per-session estimate | `docs/LAUNCH.md` |
| D15 | 16 Nov | Contest account arrives 17 Nov; the current practice account is for experiments only | Approved | owner, 16 Nov |
| D16 | 16 Nov | ATR = simple mean of true range over n days; this is the backtested definition. Do not change to Wilder smoothing without rerunning the backtest | Build default | `ballast/indicators.py`, SPEC §5 |
| D17 | 16 Nov | All 104 moomoo tools are listed in `qoder/moomoo_tools.txt`; the deploy script requires it and marks every tool allow or deny | Approved | `qoder/`, `scripts/qoder_deploy.py` |
| D18 | 17 Nov | **3 worker agents + 1 orchestrator.** Strategist = research + plan (absorbs Researcher); Risk Officer = risk check + guard (absorbs Guardian); Executor = orders; Orchestrator = chains + reporting (absorbs Reporter/Desk Lead). 5 skills, 14 deployments (9 scheduled + 5 manual). Separation of duties is unchanged: Risk never places, Executor only places approved orders | Approved (owner) | `qoder/desk.yaml`, `docs/AGENTS.md` |
| D19 | 17 Nov | **No copy-trading automation.** The moomoo leaderboard Copy button is app-only; there is no MCP/OpenAPI endpoint for top traders or their positions. Copying is selection-biased, lagged, unauditable and incompatible with our risk limits. A leaderboard name may be a weak idea lead (strength <= 1) that still passes `ideas` and `risk-check`; it is never a strategy or an order source | Approved | `docs/SOURCES.md` §7, `qoder/skills/ballast-catalyst` |
| D20 | 17 Nov | **US only.** No HK/SG/JP/CN symbols, news, calendars or flows. Weekends, 26 Nov and NYSE/Nasdaq holidays are no-op days; 27 Nov is a half day. Theme radar: tech/AI and semis (NVDA CEO transition, earnings 17 Nov; Anthropic prices 18 Nov and trades 19 Nov), retail/e-commerce (Black Friday), F&B, healthcare. FOMC October minutes 18 Nov 14:00 ET; no FOMC meeting in the window | Approved (owner) | `config/active.yaml` `research:`, `qoder/skills/ballast-catalyst` |
| D21 | 17 Nov | **Owner limits replace the old sizing (the 70% SGOV sleeve was our choice, not an owner instruction).** (1) At most 6 open positions at once. (2) No position above 25% of equity. (3) Balance stocks and ETFs: at most 3 single-stock slots. (4) Leveraged ETFs and options only via a scored catalyst when reward:risk permits (2.5:1). (5) When the book is full, exit a winner up 6%+ first, else a loser down 3%+ running toward its stop, before a seventh name. (6) Confidence 70+ per trade; if nothing trades in the first 30 minutes the desk writes an attention flag for a manual owner override (55-69, one day, logged). (7) Reward:risk at least 2:1, aim 3:1. Idle money stays in cash (`use_ballast: false`). Core: 3 stock + 2 plain-ETF slots at 15%, RSI(2) < 10 | Approved (owner) | `config/active.yaml`, `ballast/strategy.py`, `ballast/risk.py`, `ballast/catalyst.py`, `ballast/live.py`, `tests/test_limits.py` |
| D22 | 17 Nov | **One action plan per setup, and every trade explained.** Every catalyst idea names a playbook (`catalyst_momentum`, `opening_range_break`, `gap_fill_fade`, `trend_continuation`; the dip sleeves are `pullback_bounce`) with its own sessions, entry window, horizon, reward:risk floor, stop band and trail; `ballast ideas` hard-rejects a plan mismatch (no override) and the guard moves the stop to breakeven at +1R then trails by playbook ATR. Reasons, playbook and score travel from order to fill; the dashboard shows why each trade was entered and exited plus a per-playbook P&L table | Approved (owner) | `config/active.yaml`, `ballast/playbooks.py`, `ballast/catalyst.py`, `ballast/trades.py`, `ballast/report.py` |
| D23 | 17 Nov | **Show the owner what the desk is watching.** `ballast watchlist` writes `state/watchlist.json`: every rule-sleeve and theme name with RSI(2), distance to the 200-day, day move, ATR% and one status (`held`, `news`, `event`, `armed`, `near`, `watch`, `blocked`) plus the exact trigger; the Strategist's `state/watchlist_notes.json` adds headline names for that day only. The dashboard renders it under Equity with live quotes and an (i) panel | Approved (owner) | `ballast/watchlist.py`, `ballast/report.py`, `scripts/dash_server.py`, `tests/test_watchlist.py` |
| D24 | 17 Nov | **Owner-directed guided starter trades.** Owner: "start trading ... buy minimally of any one or two of the Mag7 stocks or Palantir and SPY, QQQ ... 10-20% of the capital per position ... guided." Desk picked **SPY 16 sh** and **AMZN 46 sh** (~12% each, 23.8% total), DAY limit buys for the 17 Nov open; each gets a 1.5-ATR(10) stop, a 2R target and a 10-session limit. `state/guided.json` + `ballast/guided.py`: the core plan ignores guided symbols, `guard` turns stop/target/time/kill into exit orders. NVDA skipped (reports tonight), QQQ skipped (below its 200-day), PLTR not in the contest universe | Approved (owner) | `state/guided.json`, `state/approved.json`, `ballast/guided.py`, `ballast/live.py`, `tests/test_guided.py` |
| D26 | 17 Nov | **Every trade leaves within two sessions unless it is winning (owner).** A trade entered today is not judged today; at the next session a position under its entry is closed as "loser at the next session" (dip sleeves also need the close under the 5-day average); a winner may run to a 5-session hard cap; anything else leaves at 2 sessions. Same rule for stocks, ETFs, catalyst swings and long puts/calls. Old 5-session dip and 10-session guided limits retired | Approved (owner) | `config/active.yaml`, `ballast/strategy.py`, `ballast/guided.py`, `ballast/catalyst.py`, `state/guided.json`, `tests/test_strategy.py`, `tests/test_guided.py`, `tests/test_catalyst.py` |
| D27 | 17 Nov | **Options: long premium only, 5-9 DTE, two slots (owner: mix stocks and options, risk-adjusted).** Buys calls/puts as catalyst orders; max loss = premium. 1% of equity premium per trade, 1.5% at score 90+, max 2 option positions and 2% of equity in premium; -40%/+60% exits (1.5:1, D31) plus the D26 next-session loser cut. `failed_rally_put` playbook and `ballast put-scan` for failed rallies; short premium not supported | Approved (owner) | `config/active.yaml`, `ballast/catalyst.py`, `ballast/putscan.py`, `ballast/store.py`, `tests/test_options.py` |
| D28 | 18 Nov | **Enter with room above the 200-day, bank profit in pieces, stage entries, cap the correlated bet (owner: "take profit when it matters... design it to be a winner").** (1) A new core/guided/catalyst long needs the close at least 1.0 ATR above its 200-day and the stop sits at `max(entry - stop_atr*ATR, sma200 - 0.25*ATR)`, never inside the line. (2) Every long: breakeven at +0.5 ATR of high-water, 1.0 ATR trail from +1.0 ATR, bank 50% at +1.5 ATR; guided = 1 ATR stop / 1.5 ATR target on the same ladder. The 2:1 floor stays for intraday catalyst and options, not as a paper claim on swing longs. (3) At most 2 new core entries per session, and none on a session where the book cut a position. (4) `us_large_beta` bucket (SPY, DIA, QQQ, XLY, AMZN) capped at 35% of equity including guided/catalyst stock exposure | Approved (owner) | `config/active.yaml`, `ballast/strategy.py`, `ballast/guided.py`, `ballast/catalyst.py`, `ballast/live.py`, `tests/test_protection.py` |
| D29 | 18 Nov | **A trade that went under and comes back to breakeven banks the small gain (owner).** Each trade records a low-water mark; once it is 0.1 ATR under the entry, a return into `[entry, entry + 0.5 ATR)` closes it with the small profit instead of waiting for the target. Above +0.5 ATR the ladder owns it and it runs. Core at plan time, guided every guard run | Approved (owner) | `ballast/strategy.py`, `ballast/guided.py`, `tests/test_protection.py` |

| D30 | 18 Nov | **A dated event may hold a guided position (owner: hold AMZN through NVDA earnings and the Anthropic IPO).** `hold_through: YYYY-MM-DD` in `state/guided.json` suspends the breakeven band, the next-session loser cut and the session caps until that date; the stop, target, bank-half and kill switch still fire. AMZN holds to 2026-11-19 | Approved (owner) | `ballast/guided.py`, `state/guided.json`, `tests/test_protection.py` |

## 5. Where the build stands (as submitted, 28 Nov 2026)

- **Ran the contest.** Bound to the contest paper account `5829963` (US, `market=100`) and traded 17–27 Nov:
  8 sessions, 158 orders, 107 fills, 51 killed at the gate, 19 symbols, longs and shorts, **+54.35% on the
  broker's own marks / +22.29% fill-verified** against SPY −0.56% (`docs/RESULTS.md`).
- **Desk:** 4 Qoder Cloud Agents (Strategist, Risk Officer, Executor, Orchestrator) + a read-only Forward-mode
  Analyst, 5 shared skills, 14 cloud deployments of which 9 are scheduled (premarket plan, hourly guard,
  closing chain), one dashboard rebuilt from the broker read every session.
- **Engine:** owner limits (D21) enforced in `plan`, `risk-check` and `catalyst.check`; slot rotation,
  reward:risk floor, owner override + attention flag, the 200-day cushion gate, profit ladder, staged entries,
  cut latch and correlation bucket (D28), combined gross + cash reserve, flat-by enforcement, kill mode sells
  everything and holds cash; MCP payload normalizers and the `bind-account` / `ingest-*` / `account-check` /
  `seed-bars` CLI; self-contained dashboard plus the public status-mirror workflow; seed archive (164 symbols,
  3 MB) so the desk plans with no data dependency.
- **Evidence:** 122 tests pass (`python -m pytest -q`); 10-year compliant backtest in
  `reports/backtest/gate_active.json` — 502 simulated 8-session windows, Sharpe 0.45, CAGR 4.1%, max DD
  −18.7%. Desk-vs-SPY comparisons are quoted on one basis — the 2,245 step-1 windows: 49.4% positive against
  SPY's 63.4%, −6% drawdown kill in 12.4% of windows against 30.6%. The 502-window step-5 contest sample
  (45.8% positive) is used only for the desk's own return distribution. The gate was never declared a pass:
  three of its five criteria fail, which is why the claim is engineered losses rather than directional edge.
- **Qoder credits used: 1,808** (deck slide 1). D14's ≤1,350 was the pre-launch estimate; hourly guard runs
  roughly doubled the per-session figure — see `docs/LAUNCH.md`.

## 6. Agent roster and rules

Three workers plus one orchestrator (D18). The Analyst is a separate read-only Forward agent, not part of
the trading chain.

| Agent | Job | May place orders? | Must read |
|---|---|---|---|
| Ballast Orchestrator | Run the fixed chains and hourly guard; delegate, report, dashboard, final package | No | desk + report |
| Ballast Strategist | Data, news/sentiment/fundamentals research, catalyst ideas, core plan | No | desk + catalyst + moomoo |
| Ballast Risk Officer | Approve, shrink or veto; hourly guard; write kill/exit orders | No | desk + risk + moomoo |
| Ballast Executor | Place exactly the approved orders; reconcile fills | **Yes, paper only** | desk + moomoo |
| Ballast Analyst | Read-only Q&A for the owner and judges | No | Analyst spec |

Every agent:
1. Read `SKILLS.md`, `docs/PRD.md`, `docs/RUNBOOK.md`, and your role skill before acting.
2. Run `python -m ballast account-check` before any trading step. If it fails, stop.
3. Write only the files your role owns. Do not edit another agent's output or the risk limits.
4. Append a note to `state/journal/notes.jsonl` when done: what you did, what you found, what is next,
   what is blocked, and the evidence path.
5. Never use a live order tool, never write a secret, never fetch Yahoo from the cloud, and never
   place an order if the data is stale.
6. If you want to change a limit or the strategy, write a proposal in `state/journal/notes.jsonl` and
   wait. Only the owner approves it.

## 7. Owner input, and how each open question closed

- **Contest account:** bound on arrival 17 Nov — `5829963`, `market=100`, $100,000, title
  "Moomoo x Qoder AI Paper Trading Agent Contest". The practice account stayed out of the contest book.
- **D06 / D07:** 15:10 flat-by and the 98% / 5% combined limits confirmed and in force for the whole window.
- **Dashboard:** shipped as `reports/dashboard.html` in the repo, rebuilt after every session from the broker
  read; no external hosting was needed for the submission.
- **Options and shorts:** shorts kept (SPCX, ANT, SNDK — the three that produced the run's biggest single-day
  gains and its open risk into the weekend); options declined for the reasons on deck slide 6 and
  `docs/DECISIONS.md` D36.
- **Credits:** 1,808 used against the 1,350 estimate — see §5 and D14.
- **Final deck:** narrated by the owner; built in Qoder, 10 slides, `docs/DECK.md` is the slide map.

## 8. Update protocol

When the owner makes a decision that changes scope, limits, architecture or a deliverable:
1. Add a row to §4 (one or two lines).
2. Append a dated entry to `docs/DECISIONS.md` with the reason and the alternatives considered.
3. Update `docs/PRD.md` if a requirement or success measure changed.
4. Update `docs/SPEC.md` if an interface, data shape or acceptance test changed.
5. Append to `state/journal/notes.jsonl` if another agent or thread must act.
6. Never delete history. Mark the old row as superseded and link the new ID.

When the owner sends a message, log it in `state/journal/notes.jsonl` first, with the timestamp. That is the
single chronological record, so nothing is lost between agents or threads.

## 9. Glossary

- **Core:** the rule-based book: up to 3 stock dip slots and 2 plain-ETF dip slots at 15% each.
- **Catalyst:** a news, event or opening-range trade proposed by the Strategist and scored 0-100.
- **SGOV:** a T-bill ETF kept only as a backtest proxy/market reference; it is not a live sleeve and is
  never bought (D21).
- **Override:** the owner's one-day approval of a 55-69 idea (`ballast override`), consumed by one `ideas`
  run and logged.
- **Attention flag:** `state/attention.json`, written by `guard` when the desk has no 70+ trade in the
  first hours of the session; the dashboard raises ACTION REQUIRED.
- **Binding:** the account identity in `state/moomoo.json`; switching it archives the old state.
- **Ticket:** a proposed order with symbol, side, quantity, limit, reason and risk fields.
- **Kill:** a risk mode that sells every risk position and holds cash, blocking new risk.
- **Flat-by:** the ET time after which no new intraday catalyst entry is allowed.
- **R:** reward multiple; average R is the average profit or loss divided by the initial risk.
- **A2A:** agent-to-agent mode used by the read-only Analyst.
- **MCP:** the moomoo Model Context Protocol server; the only market-data/order path.
