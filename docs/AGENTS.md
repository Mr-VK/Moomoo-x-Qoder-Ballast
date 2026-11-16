# Which agent does what (Qoder Cloud Agents + moomoo MCP)

Source of truth: `qoder/desk.yaml` (deployed by `scripts/qoder_deploy.py`). Checked against the Qoder Cloud
Agents and moomoo MCP docs on 15 Nov 2026. `tests/test_qoder.py` checks that only the Executor can place orders.

## The agents

| Agent | Job | Model tier | Skills | moomoo tools (always_allow) | Can place orders? |
|---|---|---|---|---|---|
| **ballast-researcher** | Daily bars, event calendar, account snapshot, late-session quotes | cheap | desk, moomoo | `sim_trade_account_list`, `sim_trade_cash_info`, `sim_trade_position_list`, `sim_trade_history_order_list`, `sim_trade_max_buy_sell`; `quote_history_kline`, `quote_cur_kline`, `quote_market_state`, `quote_trading_days`, `quote_market_snapshot`, `quote_stock_quote`; `quote_economic_calendar_search/hot`, `news_search` | No |
| **ballast-strategist** | Catalyst runs: finds news/theme and opening-range ideas (WebSearch), writes `state/ideas.json`, runs `ballast ideas` (score 0-100, only 70+ becomes a ticket). Closing run: `ballast plan`, thesis and invalidation | standard | desk, catalyst, moomoo | account reads + quotes + research | No |
| **ballast-risk-officer** | `ballast risk-check`; approve, shrink or veto, never add | standard | desk, risk | none | No |
| **ballast-executor** | Places exactly the approved (or kill) tickets as LIMIT orders, sells first, one re-price; records fills | standard | desk, moomoo | account reads + quotes, **`sim_trade_input_order`, `sim_trade_modify_order`, `sim_trade_cancel_order`** | **Yes, paper only** |
| **ballast-guardian** | Loss check at :15 and :45 (10:15-15:45 ET): kill switches, catalyst stops, targets and flat-by times; hands kill and exit tickets to its Executor child | cheap | desk, risk, moomoo | account reads + quotes | No (delegates) |
| **ballast-reporter** | Daily report, `reports/status.json` push, final summary and deck material | standard | desk, report | account reads | No |
| **ballast-desk-lead** | Runs the pre-market, opening, midday and closing chains in a fixed order and stops on bad data | cheap | desk | none | No |

All agents have every other known moomoo tool disabled. The live-account order tools (`trading_order_place`,
`trading_order_replace`, `trading_order_cancel`, `trading_order_confirm`) and crypto orders are disabled for
**every** agent, the Executor included. The OAuth grant should also skip `quote:write` (watchlist).

Why two coordinators: Qoder's multi-agent mode lets a coordinator delegate to child agents inside one session,
with each child keeping its own prompt, model, tools and permissions in a shared sandbox. That gives:
- **One closing session instead of five.** The hand-offs are files on the same disk, and there is one
  setup instead of five (fewer credits). It is also a visible "orchestration" story for the judges.
- **Kill switch without a backdoor.** The Guardian never holds order permission. On a kill it delegates to the
  Executor, which is the only thread that can call `sim_trade_input_order`.
- Depth is 1 (children can't spawn children), which is all we need.

Model tiers: "cheap" for agents that mostly run one command (Researcher, Guardian, desk lead), "standard" where
judgement, careful tool use or writing matters (Strategist, Risk Officer, Executor, Reporter). Fill the real ids
from `GET /api/v1/cloud/models` on launch night (`price_factor` there sets the cost). Don't use the top tier.

## Schedule (America/New_York; SGT = ET + 13 h)

| Deployment | Cron (ET) | Agents in the session |
|---|---|---|
| ballast-morning | 08:05, every contest day | Researcher: bars, events, account snapshot |
| ballast-premarket | 08:45, every contest day | Desk lead -> Researcher -> Strategist (catalyst) -> Risk Officer -> Executor (extended-hours limits) |
| ballast-open | 09:50, every contest day | same chain: opening-range breaks, news follow-through |
| ballast-midday | 12:30 (not 27 Nov) | same chain |
| ballast-guardian | :15 and :45, 10:15-15:45 (17-20, 23-25 Nov) | Guardian (+ Executor for kills and exits) |
| ballast-guardian-hd | :15 and :45, 10:15-12:45 on 27 Nov | Guardian (+ Executor) |
| ballast-desk | 15:20 (17-20, 23-25 Nov) | Desk lead -> Researcher -> Strategist (dip plan + close catalysts) -> Risk Officer -> Executor |
| ballast-desk-hd | 12:20 on 27 Nov (close 13:00) | same |
| ballast-report | 16:10 (17-20, 23-25 Nov) | Reporter |
| ballast-report-hd | 13:10 on 27 Nov | Reporter |
| ballast-discovery | manual | Researcher: finds the paper account, checks the quote tools, places nothing |
| ballast-desk-dryrun | manual, `BALLAST_MODE=dry` | the full chain; the Executor places nothing |
| ballast-catalyst-now | manual | a catalyst chain on demand (breaking news) |
| ballast-kill-now | manual | Guardian + Executor: flatten after `ballast stop` |
| ballast-final | manual, after 27 Nov | Reporter: final summary and post-mortem |

All deployments run with `BALLAST_CONFIG=config/active.yaml` (the Active profile).

**Built in Qoder, not in this repo** (`docs/QODER_BUILD.md`): the monitoring dashboard (fed by
`reports/status.json`) and the Ballast Analyst, a read-only Q&A agent in Forward mode with A2A switched on.

The crons name explicit dates, so nothing fires outside the contest and 26 Nov (closed) is skipped. Archive
everything afterwards: `python scripts/qoder_deploy.py --apply --archive`.

## What the moomoo docs changed in our design
- **Paper orders are LIMIT or MARKET only.** There is no STOP, no MOC/LOC and no time-in-force input. So the
  Guardian is the stop-loss, and closing trades are marketable limits around 15:25-15:30 ET (the backtest already
  assumed fills near the close).
- **There's no MCP tool for today's paper orders.** We use `sim_trade_history_order_list` with today's time
  range. Order placement isn't idempotent, so the Executor tags each order with the ticket id (`text`) and
  checks before any resend.
- **Quote snapshots need a real-time subscription that the MCP doesn't expose.** Data comes from yfinance
  inside the sandbox (`ballast fetch`, `ballast snapshot`). The fallbacks are moomoo `quote_cur_kline` /
  `quote_history_kline`: history is quota'd per symbol over 7 days, so each symbol is pulled once.
- **The rate limit is 100 requests per minute per IP, and Qoder's MCP traffic leaves from a shared IP range.**
  The skill backs off on code -11 (which comes back as HTTP 200) and never auto-retries an order.
- **`trade:write` covers live and paper alike.** Paper-only is therefore enforced by disabling the live tools
  per agent, and by the live account needing a trade password the agents don't have.
