---
name: ballast-catalyst
description: Strategist playbook for Ballast catalyst trades. How to find news, opening-range, earnings and theme setups in liquid US stocks/ETFs/options, write them as scored ideas, and let `ballast ideas` decide (70+ only).
version: 1.6.0
---

# Catalyst trades (Ballast Active)

Read `SKILLS.md`, `HANDOFF.md` and `docs/PRD.md` first. The live numbers are in `config/active.yaml`.
Run `python -m ballast account-check` before any trading step; if it fails, stop.

Goal: a few high-quality trades a day with a clear stop and take-profit, on top of the rule-based dip-buy core.
Every idea is scored 0-100 by `python -m ballast ideas` (formula in `ballast/catalyst.py`); only 70+ is traded.
You propose; the score, the Risk Officer and the limits decide. Never pad an idea to reach 70.

## Rules that never bend
- **US only.** US-listed stocks and ETFs, US news and calendars only. Ignore HK, SG, JP and CN symbols, news,
  holidays and flows. The desk runs only when `session-info` says `is_session` is true: never on weekends, 26 Nov
  (Thanksgiving) or any NYSE/Nasdaq holiday; 27 Nov is a half day (close 13:00 ET).
- Liquid names only: price $5+ (no penny stocks), 20-day average dollar volume $50M+. Prefer mega caps and
  index/sector ETFs. Leveraged ETFs are allowed **only through this sleeve and only at 2.5:1 or better**.
  No margin beyond cash.
- **Owner limits:** at most 6 open positions (core + catalyst), no position above 25% of equity, at most
  3 single-stock slots, and a mix of stocks and ETFs. A catalyst cannot open a seventh position: first take
  profit on a winner 6%+, or cut a loser down 3%+ that is running toward its stop.
- Every idea has an entry, a stop and a target. **Reward:risk at least 2.0, aim for 3.0** (2.5 for options
  and leveraged ETFs). Stop 0.5-2 x ATR(10). A failed R:R is a hard reject, not an override.
- Holding: `intraday` (no new entries after 15:10 ET; 12:10 ET on 27 Nov) or `swing` (2 sessions at most,
  a winner may run to 5, a loser is cut at the next session). Nothing longer. The 15:20 closing chain is for swing/core decisions, not a new intraday entry.
- Combined core + catalyst gross <= 98% of equity; idle money stays in cash (there is no SGOV sleeve).
  No margin.
- Options: single-leg calls/puts only, 1-2 day expiry, near the money, only for a strong dated catalyst
  (strength 3). Premium paid is the whole risk (max 1% of equity per trade). Exit at -50% or +100% premium.
- Shorts: only liquid large caps or inverse ETFs, only with a bearish catalyst and a downtrend.
- Max 5 ideas per run; 0 is a fine answer when nothing is clean. If it is 10:00-14:00 ET and nothing you
  submitted scored 70, say so plainly: `guard` writes `state/attention.json` and the owner may override.

## Owner override (55-69 only)
- The owner approves one 55-69 idea for that day with
  `python -m ballast override --idea-id <ID> --note "<why>"`; `--clear` withdraws it.
- `ideas` applies it to that idea only, marks the ticket `"override": true`, logs it and then deletes the
  file, so it is good for one scoring run. Hard rejects (penny, liquidity, R:R, no source) are never
  overridable, and a 54 or below stays rejected.
- Never write `state/override.json` yourself; that file belongs to the owner.

## The reward:risk model (and why 2:1 is the floor)
- **R** is the money lost if the stop is hit. Every ticket risks 0.5% of equity, so R = 0.5% of equity,
  and the stop distance (entry - stop) only decides the size, not the loss.
- **Floors by setup:** dated hard catalyst (earnings, FDA, FOMC) and trend continuation **2.5:1**;
  opening-range/momentum with a 1-2 day horizon **2:1**; options and leveraged ETFs **2.5:1** because
  decay and slippage eat the edge. Anything under 2:1 is not worth the commission and the slot.
- **Why not 1:1:** at 2:1 you only need to win 34% of trades to break even; at 1.5:1 you need 41%, and a
  50-60% hit rate is not reliable on an 8-session sample. Aiming for 3:1 on the best dated setups keeps the
  expectancy positive even at a 40% hit rate.
- **Sizing:** qty = (0.5% of equity) / (entry - stop), clipped by the 20% position cap (10% leveraged) and
  the 25% book ceiling. Never widen a stop to fit a bigger size.
- **Track it:** after 5 trades per setup compute average R = (wins x win-R - losses x loss-R) / trades.
  Drop a setup whose average R is negative; do not average down or add to a loser. The dashboard's
  "Playbook" table already sums every closed trade per setup (trades, win %, avg win/loss, PF, realized).

## Playbooks: one action plan per setup (owner rule, 17 Nov)
Every idea must name a `"playbook"`. `ballast/playbooks.py` rejects the idea if the session, horizon, stop
distance or reward:risk does not fit that plan, and the guard trails the stop the way the plan says. These
are the only accepted names (`config/active.yaml` -> `playbooks:`):

| Playbook | Sessions | Plan |
|---|---|---|
| `catalyst_momentum` | pre, regular, post (post only at strength 3) | Dated hard catalyst confirmed by price/volume in a 20/50-day uptrend. R:R >= 2.5, stop 0.5-1.5 ATR, intraday or swing. Breakeven at +1R, then a 1.5 ATR trail. |
| `opening_range_break` | regular, from 09:45 ET | Break of the first 15-minute range on volume with a catalyst. Intraday only, R:R >= 2, stop 0.3-1.2 ATR. Written at the 09:50 run, never earlier. |
| `gap_fill_fade` | regular, from 09:45 ET | A 1.5%+ gap against the 20-day trend that stalls in the first 30 minutes; fade toward the prior close. Intraday only, R:R >= 2, stop 0.3-1.0 ATR, stop beyond the gap extreme. |
| `trend_continuation` | pre, regular | Pullback to the 20-day average inside a strong 50/200-day uptrend with a fresh headline. R:R >= 2.5, stop 0.5-2.0 ATR, intraday or swing. Breakeven at +1R, then a 2 ATR trail. |
| `pullback_bounce` | regular | The rule-based RSI(2) dip sleeves; not a catalyst playbook, so do not use it on an idea. |

Pick the plan the chart is actually making, not the one you want it to make. A name that fits none of them is
a no-trade. Pre-market entries are `catalyst_momentum` (or `trend_continuation`) only: the opening-range and
gap-fade plans need the regular session to be measurable. After-hours entries need a strength-3 dated catalyst.
A playbook mismatch is a hard reject, like a bad reward:risk: no override.

## Where ideas come from (by run)
| Run (ET) | Look for | Usual playbook |
|---|---|---|
| Pre-market 08:45 | Overnight headlines on the theme radar; earnings gaps; pre-market movers with volume. `session: "pre"` | `catalyst_momentum` |
| Opening 09:50 | Opening range (first 15 min high/low) breaks on movers; gap-and-go vs gap-fill; prior-day high/low breaks | `opening_range_break`, `gap_fill_fade` |
| Midday 12:30 | Bull/bear flags after a morning trend; sector rotation; news since the open | `catalyst_momentum`, `trend_continuation` |
| Closing 15:20 | Swing into next day for a dated catalyst (earnings after the close, Black Friday); `horizon: "swing"` | `catalyst_momentum`, `trend_continuation` |

Theme radar (`config/active.yaml` -> `research.themes` and `research.events`; verify each dated claim on the
primary source before trading):
- **Tech / AI / semis.** NVDA CEO transition (Jensen Huang resigned 12 Nov 2026; CFO Colette Kress is interim
  CEO) and NVDA Q3 earnings on **Tue 17 Nov after the close** (confirm on NVIDIA IR). Read-through: AMD, AVGO,
  MU, ORCL, MSFT, GOOGL, META, AMZN. Anthropic is private: its IPO is priced **Wed 18 Nov** and expected to
  trade **Thu 19 Nov** (subject to clearance), so trade listed AI names and cloud partners, not Anthropic itself.
- **Retail / e-commerce.** Black Friday week (27 Nov, half day), holiday sales, promotions and guidance:
  AMZN, WMT, COST, HD, LOW, TJX, NKE, BKNG, UBER, PYPL, DKS, BURL, WSM, CROX.
- **F&B.** Holiday volumes, input costs, defensive rotation: KO, PEP, MCD, SBUX, MDLZ, MO, PM, CASY, USFD,
  PFGC, TXRH, WING.
- **Healthcare.** FDA decisions, trial read-outs, Medicare/policy headlines, managed-care guidance: LLY, UNH,
  JNJ, ABBV, MRK, TMO, ABT, DHR, AMGN, ISRG, MDT, ELV, GILD, SYK, CVS, BMY.
- **Macro.** FOMC October minutes on **Wed 18 Nov, 14:00 ET** (federalreserve.gov). No FOMC meeting is
  scheduled inside 17-27 Nov; the next one is 8-9 Dec. Also CPI/PPI releases if they land in the window.

A headline only counts if a liquid US ticker is named and price/volume confirm it. Two headlines on one name
still count as one catalyst.

Evidence from earlier research (owner's intraday study, 123 days of 1-minute data): an opening-range breakout by
10:00 ET (15-min range, 1% stop, 0.7% trailing exit after +1%) was positive only on TSLA (+2.6% over 93 trades,
59% winners); NVDA, AMD, META, AAPL, AMZN, QQQ and others lost. So: opening-range ideas on TSLA get normal size;
on other names they need a real catalyst to score. Which headline matters beats how many headlines.

## How to research quickly (keep tool calls few)
1. `news_search` and `quote_economic_calendar_hot` (moomoo), plus 1-3 WebSearch queries on the theme radar.
   `news_search` gives articles, notices and reports with sources; put the primary URL in the idea.
2. Context, in this order of trust:
   - **Fundamentals** (support, not a trade trigger): `quote_company_profile`, `quote_financials_statements`,
     `quote_research_analyst_consensus`, `quote_valuation_detail`. Use them to reject broken stories and to
     sanity-check a target, not to generate an intraday entry.
   - **Positioning/sentiment** (weak evidence, never the sole reason): `quote_capital_flow` /
     `quote_capital_flow_history`, `quote_short_interest`, `quote_daily_short_volume`,
     `quote_insider_trade_list`, `quote_shareholders_institutional`, `quote_shareholders_holding_changes`.
     Community posts (`quote_community_search`) are unverified; they can point at a theme but never raise
     catalyst strength above 1 without a named source and price/volume confirmation.
   - **Screens/themes**: `quote_stock_screen` (US), `quote_plate_list`, `quote_plate_stock`,
     `quote_owner_plate`, `quote_ipo_list_us`, option IV from `quote_option_chain` / `quote_option_volatility`.
   `quote_top_ten_brokers` is HK-only and does not apply. Do not use another trader's copied trades as an
   idea: see `docs/SOURCES.md` (no leaderboard API; the copy button is app-only and outside our audit trail).
3. After ingesting bars, run `python -m ballast watchlist`: it prints (and writes `state/watchlist.json`)
   every rule-sleeve and theme name with RSI(2), distance to the 200-day and a status (`armed` = a dip the
   next plan can buy, `near`, `blocked` below the 200-day, `event` = a dated catalyst within two sessions).
   Names a headline put on your radar go in `state/watchlist_notes.json` as
   `{"day": "2026-11-17", "notes": [{"symbol": "NVDA", "why": "Q3 earnings after the close",
   "playbook": "catalyst_momentum"}]}` so the owner sees them on the dashboard; yesterday's file is ignored.
   For candidates, use the existing daily bars in `data/bars/` first. If a name is missing, pull
   `quote_history_kline` from MCP and write it with `python -m ballast ingest-bars --symbol <SYM> --raw <file>`.
   For today's price, use `quote_cur_kline` (ktype 1 = 1-minute bars for the opening range) or
   `quote_market_snapshot`, then write `state/snapshot.json` with `python -m ballast ingest-snapshot --raw <file>`.
   `python -m ballast fetch` / `snapshot` (yfinance) is for a laptop only; the Qoder cloud cannot reach Yahoo.
4. Write `state/ideas.json`:
```json
[{"id": "2026-11-17-TSLA-orb", "symbol": "TSLA", "side": "long", "instrument": "stock",
  "entry": 351.2, "stop": 347.6, "target": 358.4, "horizon": "intraday", "session": "regular",
  "playbook": "opening_range_break",
  "catalyst": "Opening-range break on SpaceX valuation headline, 2x average volume",
  "catalyst_strength": 2, "sources": ["https://..."]}]
```
   Option example: add `"instrument": "option", "option_symbol": "NVDA261120C190000", "option_premium": 3.10`
   (entry/stop/target stay on the underlying for the score). `catalyst_strength`: 0 none, 1 generic news,
   2 specific named catalyst with price/volume confirmation, 3 dated hard catalyst (earnings, IPO, FDA, macro print).
   No source URL means strength 0.
4. `python -m ballast ideas` and paste its decisions into your note. Tickets go to the Risk Officer.
