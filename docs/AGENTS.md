# Which agent does what (Qoder Cloud Agents + moomoo MCP)

Source of truth: `qoder/desk.yaml` (deployed by `scripts/qoder_deploy.py`). Checked against the Qoder Cloud
Agents and moomoo MCP docs on 15 Nov 2026; roster reduced to **3 workers + 1 orchestrator** on 17 Nov (D18).
`tests/test_qoder.py` checks the roster, that only the Executor can place orders, and that no agent can use a
live or crypto order tool.

## The agents

| Agent | Job | Model tier | Skills | moomoo tools (always_allow) | Can place orders? |
|---|---|---|---|---|---|
| **ballast-strategist** | Data refresh, news/sentiment/fundamentals research, catalyst ideas (`ballast ideas` scores 0-100, only 70+ becomes an order), closing `ballast plan`, thesis and invalidation | standard | desk, catalyst, moomoo | account reads + quotes; research (`news_search`, calendars, community search); fundamentals (profile, statements, valuation, analyst consensus, earnings, corporate actions); sentiment/positioning (capital flow, short interest, insider/institutional changes, tape); screens/themes; own watchlist read | No |
| **ballast-risk-officer** | Independent `ballast risk-check` (approve, shrink or veto, never add); hourly `guard` (kill/exit orders); refreshes account/snapshot read-only on a guard run | standard | desk, risk, moomoo | account reads + quotes | No |
| **ballast-executor** | Places exactly what the gate approved — entries, kills, exits — as LIMIT orders, sells first, one re-price; records fills | standard | desk, moomoo | account reads + quotes, **`sim_trade_input_order`, `sim_trade_modify_order`, `sim_trade_cancel_order`** | **Yes, paper only** |
| **ballast-orchestrator** | Runs the pre-market, opening, midday and closing chains and the hourly guard; delegates in a fixed order; runs `eod`, the dashboard and the final package | cheap | desk, report | none | No |

All agents have every other known moomoo tool disabled. The live-account order tools (`trading_order_place`,
`trading_order_replace`, `trading_order_cancel`, `trading_order_confirm`), crypto orders and the watchlist
write (`quote_modify_user_security`) are disabled for **every** agent, the Executor included. The OAuth grant
should also skip `quote:write` (watchlist).

Why one orchestrator: Qoder's multi-agent mode lets a coordinator delegate to child agents inside one session,
with each child keeping its own prompt, model, tools and permissions in a shared sandbox. That gives:
- **One chain session instead of five.** Hand-offs are files on the same disk, and there is one setup instead
  of five (fewer credits). It is also a visible "orchestration" story for the judges.
- **Kill switch without a backdoor.** The Risk Officer writes kill/exit orders but holds no order permission;
  the orchestrator hands them to the Executor, which is the only thread that can call `sim_trade_input_order`.
- Depth is 1 (children can't spawn children), which is all we need.

Model tiers: "cheap" for the orchestrator (chains, reports); "standard" where judgement, research or execution
matters (Strategist, Risk Officer, Executor). Fill the real ids from `GET /api/v1/cloud/models` on launch night
(`price_factor` there sets the cost). Don't use the top tier.

## Schedule (America/New_York; SGT = ET + 13 h)

| Deployment | Cron (ET) | Agents in the session |
|---|---|---|
| ballast-premarket | 08:45, every contest day | Orchestrator -> Strategist (data + research + catalysts) -> Risk Officer -> Executor |
| ballast-open | 09:50, every contest day | same chain: opening-range breaks, news follow-through |
| ballast-midday | 12:30 (not 27 Nov) | same chain |
| ballast-guard | :15 every hour, 10:15-15:15 (17-20, 23-25 Nov) | Orchestrator -> Risk Officer (refresh + guard) -> Executor only if orders exist |
| ballast-guard-hd | :15 every hour, 10:15-12:15 on 27 Nov | same |
| ballast-close | 15:20 (17-20, 23-25 Nov) | Orchestrator -> Strategist (snapshot + dip plan + swing catalysts) -> Risk Officer -> Executor |
| ballast-close-hd | 12:20 on 27 Nov (close 13:00) | same |
| ballast-report | 16:10 (17-20, 23-25 Nov) | Orchestrator: `eod`, daily note, dashboard |
| ballast-report-hd | 13:10 on 27 Nov | Orchestrator |
| ballast-discovery | manual | Strategist: finds the paper account, checks the quote tools, places nothing |
| ballast-desk-dryrun | manual, `BALLAST_MODE=dry` | the full chain; the Executor places nothing |
| ballast-catalyst-now | manual | a chain on demand (breaking news) |
| ballast-kill-now | manual | Orchestrator -> Risk Officer (guard) -> Executor (flatten) |
| ballast-final | manual, after 27 Nov | Orchestrator: final summary and post-mortem |

All deployments run with `BALLAST_CONFIG=config/active.yaml` (the Active profile). There is no separate
morning session: the pre-market chain refreshes data first. The guard runs hourly, not every 30 minutes, to
keep credits inside the contest budget.

**Built in Qoder, not in this repo** (`docs/QODER_BUILD.md`): the monitoring dashboard (fed by
`reports/status.json`) and the Ballast Analyst, a read-only Q&A agent in Forward mode with A2A switched on.

The crons name explicit dates, so nothing fires outside the contest and 26 Nov (closed) is skipped. Archive
everything afterwards: `python scripts/qoder_deploy.py --apply --archive`.

## What the moomoo docs changed in our design
- **Paper orders are LIMIT or MARKET only.** There is no STOP, no MOC/LOC and no time-in-force input. So the
  hourly Risk Officer guard run is the stop-loss, and closing trades are marketable limits around 15:25-15:30 ET
  (the backtest already assumed fills near the close).
- **There's no MCP tool for today's paper orders.** We use `sim_trade_history_order_list` with today's time
  range. Order placement isn't idempotent, so the Executor tags each order with the ticket id (`text`) and
  checks before any resend.
- **Quote snapshots may need a subscription the MCP does not expose.** The data path is MCP-first:
  `quote_market_snapshot` when it works, otherwise `quote_cur_kline`; history comes from
  `quote_history_kline` and is normalized by `ingest-bars`/`ingest-snapshot`. The repo ships a recent-bar
  seed for a cold start. `ballast fetch`/`snapshot` (yfinance) is laptop-only: the Qoder cloud cannot reach
  Yahoo. History is quota'd per symbol over 7 days, so pull each symbol once and append after that.
- **The rate limit is 100 requests per minute per IP, and Qoder's MCP traffic leaves from a shared IP range.**
  The skill backs off on code -11 (which comes back as HTTP 200) and never auto-retries an order.
- **`trade:write` covers live and paper alike.** Paper-only is therefore enforced by disabling the live tools
  per agent, and by the live account needing a trade password the agents don't have.
- **Some research tools are market-limited.** `quote_top_ten_brokers` is HK-only; `quote_community_search`
  returns posts, not positions; `quote_user_security` reads only your own watchlist. See `docs/SOURCES.md`.
