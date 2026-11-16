# Data sources, validation and simulation

_Last updated: 17 Nov 2026. Owner: Karthik. Companion to `docs/PRD.md`, `docs/SPEC.md` and
`docs/RESEARCH.md`._

This is the source inventory for the four research questions: **news, sentiment, fundamentals, and
backtest/simulation**. It separates what the desk can already call through the moomoo MCP from what is
a candidate, and records the coverage limits that affect the strategy.

**Scope is US only (owner, 17 Nov).** No HK, SG, JP or CN symbols, news, holidays or flows. The trading
calendar is the US NYSE/Nasdaq calendar (`state/calendar.json` from `quote_trading_days US`, with weekends and
`execution.holidays` as the fallback); 26 Nov is closed and 27 Nov is a half day. Dated events in the window:

| Date (ET) | Event | Source |
|---|---|---|
| Tue 17 Nov | NVDA Q3 earnings after the close; Jensen Huang resigned 12 Nov, CFO Colette Kress is interim CEO | NVIDIA IR, 8-K, `news_search` |
| Wed 18 Nov, 14:00 | FOMC October minutes | [federalreserve.gov](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) |
| Wed 18 Nov | Anthropic IPO final price (per tracker, subject to clearance) | S-1/underwriter notices, `news_search` |
| Thu 19 Nov | Anthropic first trading day (per tracker, subject to clearance) | Exchange listing notice |
| Thu 26 Nov | Thanksgiving, closed | NYSE/Nasdaq calendar |
| Fri 27 Nov | Black Friday, close 13:00 ET | NYSE/Nasdaq calendar |

Status key:
- **Wired** — in `qoder/desk.yaml` for the Strategist; the agent is instructed to use it.
- **Proven** — used in the 16 Nov MCP verification or the local backtest.
- **Candidate** — allowed in research, not yet part of the daily loop.
- **Not usable** — checked and rejected (wrong market, no API, or outside the audit trail).

## 1. News and event data

| Source | Access | Status | What it is good for | Limits |
|---|---|---|---|---|
| moomoo `news_search` | MCP, read-only | Wired, proven | Full-text news, notices and reports with source and timestamp; keyword or ticker | Search-driven, not a live firehose; check the timestamp; some items are syndicated |
| moomoo `quote_economic_calendar_hot`, `quote_economic_calendar_search` | MCP | Wired, proven | FOMC, CPI, payrolls, macro prints | Calendar times, not the surprise; pair with the actual release |
| Company IR / press releases | WebFetch | Candidate | Primary wording of an earnings release or guidance | Must cite the URL and time; sites change |
| SEC EDGAR (8-K, 10-Q, 10-K, S-1, Form 4) | Free API, [EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) and [companyfacts](https://data.sec.gov/api/xbrl/companyfacts/) | Candidate | Ground truth for filings, insider Form 4s, offerings | Filings lag the headline; requires a User-Agent; parse XBRL carefully |
| WebSearch / WebFetch | Qoder built-in | Wired | Corroboration, theme radar, a second source | Not auditable by itself; always store the URL in `state/ideas.json`; paywalled or low-quality sites are rejected |

Rule: a named catalyst needs a primary URL and a timestamp. Two low-quality headlines do not beat one
filing. A community post or a leaderboard screenshot is **not** a news source.

## 2. Sentiment and positioning

| Source | Access | Status | What it is good for | Limits |
|---|---|---|---|---|
| `quote_capital_flow`, `quote_capital_flow_history`, `quote_capital_distribution` | MCP | Wired, verify US coverage | Intraday and daily money flow, large/small order split | Flow is noisy and can be dark-pool/section dependent; never a stand-alone entry |
| `quote_short_interest`, `quote_daily_short_volume` | MCP | Wired | Squeeze risk, crowded shorts | US/HK common stocks and funds only; reported with a lag |
| `quote_insider_trade_list`, `quote_shareholders_institutional`, `quote_shareholders_holding_changes` | MCP | Wired | Insider buys/sells, institutional accumulation/distribution | Form 4/13F lag; one quarter or two days behind; not a timing signal |
| `quote_rt_data`, `quote_rt_ticker`, `quote_order_book` | MCP | Wired, subscription may be required | Intraday tape, pre/after hours, book imbalance | High rate, easy to overfit; snapshot subscription may be missing |
| `quote_option_chain`, `quote_option_volatility`, `quote_option_screen` | MCP | Wired | Implied volatility, IV rank, open interest, unusual option volume | Options data needs a subscription for some fields; do not infer direction from IV alone |
| `quote_community_search` | MCP | Wired, weak | Niuniuquan/moomoo community posts, topics and live titles by keyword or asset | Returns posts, not positions or votes; promotional and unrepresentative; can point at a theme, never raise catalyst strength above 1 |
| CBOE daily put/call ratios | [CBOE market statistics](https://www.cboe.com/us/options/market_statistics/daily/) | Candidate | Market-wide fear/positioning | Daily and macro; not ticker-specific |
| AAII sentiment survey | [AAII](https://www.aaii.com/sentimentsurvey) | Candidate | Weekly retail sentiment | Weekly, survey-based, slow |
| CNN Fear & Greed | [CNN](https://www.cnn.com/markets/fear-and-greed) | Candidate | One macro context number | Proprietary formula; no SLA; do not trade it alone |
| StockTwits / Reddit / X | Public or paid APIs ([StockTwits](https://api.stocktwits.com/api/2/streams/symbol/AAPL.json), [Reddit](https://www.reddit.com/dev/api/), [X](https://developer.x.com/en/products/x-api)) | Candidate | Retail chatter and theme discovery | Noisy, promotional, rate-limited, licensing/ToS; never cite as fact; not part of the score today |
| `quote_top_ten_brokers` | MCP | **Not usable for the US contest** | HK broker queue (net buy/sell brokers) | HK common stocks/funds only; this is broker flow, not top traders |

Sentiment is **supporting evidence**. The catalyst score's 20-point catalyst component still requires a
named catalyst and price/volume confirmation; flow or a community post cannot manufacture it.

## 3. Fundamentals

| Source | Access | Status | What it is good for | Limits |
|---|---|---|---|---|
| `quote_company_profile`, `quote_stock_basicinfo` | MCP | Wired | Business description, sector, listing data | Summary only; read the filing for the detail |
| `quote_financials_statements`, `quote_financials_revenue_breakdown`, `quote_company_operational_efficiency` | MCP | Wired | Income statement, balance sheet, cash flow, segment/revenue mix, margins | Quarterly lag; currency and fiscal-year differences |
| `quote_valuation_detail`, `quote_valuation_*_plate_*` | MCP | Wired | PE/PB/PS, dividend yield, peer/plate context | Accounting distortions; not comparable across sectors |
| `quote_research_analyst_consensus`, `quote_research_rating_summary`, `quote_research_morningstar_report` | MCP | Wired | Consensus rating, target price, third-party research | Aggregate, not per-analyst; stale after a shock |
| `quote_financials_earnings_price_history`, `quote_financials_earnings_price_move` | MCP | Wired | How the stock behaved around past earnings | History is not a forecast; earnings dates move |
| `quote_corporate_actions_*` | MCP | Wired | Dividends, splits, buybacks, rehabilitation | Needed to adjust bars and avoid false gaps |
| SEC XBRL company facts / filings | Free API | Candidate | Ground truth for statements and footnotes | Parsing effort; restatements; foreign filers differ |
| Company IR, earnings call transcript | WebFetch | Candidate | Management wording and guidance | Transcript licensing varies; cite the source |

Fundamentals are a **quality and risk filter**, not an intraday trigger. The core strategy is price/trend
based; the catalyst sleeve uses fundamentals mainly to reject a broken story.

## 4. Watchlists and idea discovery

| Source | Access | Status | What it is good for | Limits |
|---|---|---|---|---|
| `quote_user_security`, `quote_user_security_group` | MCP | Wired | **Your own** moomoo watchlist and groups | Read-only for the contest (the OAuth grant skips `quote:write`); it cannot read another user's list |
| `quote_stock_screen` | MCP | Wired | US screener: price, volume, market cap, PE, margins, RSI/MA patterns, watchlist/holdings filters | Factor names are numeric; test each screen before trusting it; no survivorship-free universe |
| `quote_plate_list`, `quote_plate_stock`, `quote_owner_plate` | MCP | Wired | Sector/theme membership and heat | `quote_owner_plate` is sector/concept membership, **not** ownership; themes can be crowded |
| `quote_ipo_list_us` | MCP | Wired | New listings and IPO dates | Sparse history; high volatility; no penny stocks |
| Index/ETF holdings | Official pages, e.g. [S&P 500](https://www.spglobal.com/spdji/en/indices/equity/sp-500/), [SPY holdings](https://www.ssga.com/us/en/intermediary/etfs/spdr-sp-500-etf-trust-spy), [Nasdaq-100](https://www.nasdaq.com/market-activity/index/ndx), [QQQ holdings](https://www.invesco.com/qqq-etf/en/about.html) | Candidate | A clean, reproducible universe | Rebalancing dates; the page is a snapshot, not point-in-time history |
| Finviz / StockAnalysis / Zacks screeners | Web | Candidate | Quick visual screens | Scraping/ToS; no audit trail; use only to generate candidates, then verify in moomoo |
| 13F filings | SEC EDGAR | Candidate | What large institutions held last quarter | 45-day lag; long-only snapshot; not a signal to copy |

**Copying someone else's watchlist:** the only reliable read is your own moomoo watchlist
(`quote_user_security`). Official index/ETF holdings are reliable but public and slow. A random
"winning trader's watchlist" from the internet has no verifiable, timely source. Treat it as a lead, not
as data.

## 5. Backtest validation

| Source | Access | Status | Use | Limits |
|---|---|---|---|---|
| `seed/bars.tar.gz` + `data/bars/` | Repo | Proven | Cold-start daily bars for all 164 symbols | Last 500 bars, current names; refresh from MCP |
| moomoo `quote_history_kline` | MCP | Wired, proven | Daily/weekly/monthly bars with forward/back adjustment, pre/after/overnight toggles | Max 370 bars per page; history quota per symbol over 7 days; paginate |
| yfinance | Local laptop only | Proven | 10-year local backtest and research | Qoder cloud cannot reach Yahoo; current universe only → survivorship bias; corporate actions can differ |
| Stooq | [stooq.com/db](https://stooq.com/db/h/) | Candidate | Free daily cross-check | Delisted names incomplete; no SLA |
| Alpha Vantage / Tiingo / Polygon | Paid or free tier | Candidate | Cross-check and intraday bars | Licensing, rate limits, adjusted-price conventions differ |
| Sharadar (Nasdaq Data Link) | [SFA](https://data.nasdaq.com/databases/SFA) | Candidate | Point-in-time fundamentals and survivorship-bias-free prices | Paid; schema work |
| Norgate Data | [norgatedata.com](https://norgatedata.com/) | Candidate | Delisted-inclusive US history | Paid; Australian vendor, US data coverage check |
| CRSP | [crsp.org](https://www.crsp.org/) | Candidate | Academic-grade point-in-time prices | Institutional licence/cost |
| moomoo corporate actions | MCP | Wired | Adjust splits/dividends and flag bad bars | Must be applied consistently with the backtest |

Current validation: `python -m ballast backtest --start 2016-01-01` and `gate`; 502 simulated 8-session
contests; reported in `docs/RESEARCH.md` and PRD §8. Known biases: current-name universe (survivorship),
daily-bar fills near the close, no queue, and no intraday history for the catalyst sleeve. The honest
validation plan is:
1. Re-run the same rules on a **point-in-time** universe including delisted names (Sharadar/Norgate) before
   claiming the edge is robust.
2. Keep a walk-forward split (fit/validate/never-touch) and report the same 8-session windows.
3. Add costs and slippage; compare limit vs market assumptions.
4. Cross-check one year of bars between moomoo and yfinance/Stooq; investigate every gap over 1%.
5. Treat the catalyst sleeve as a **paper-only experiment** until it has 20+ live paper trades; report hit
   rate and average R, not a backtest.

## 6. Simulation

| Layer | What it is | Status | What it proves / does not prove |
|---|---|---|---|
| Ballast backtest | Daily bars, rules, costs, 502 contest windows | Proven | The core's historical shape; not intraday execution |
| moomoo paper account | `sim_trade_*` orders against live quotes | Proven read, first order pending | The real order payloads, fills and rejections; not queue position or market impact |
| Walk-forward replay | Re-run the plan on each past session without look-ahead | Candidate | Robustness to regime; needs point-in-time data |
| Intraday replay | moomoo 1/5/15-minute bars + `quote_rt_data` | Candidate | Opening-range and catalyst behaviour; history is limited (370 bars/page) and quota'd |
| Separate practice account | A second moomoo paper account for experiments (e.g. a leaderboard shadow) | Optional | Isolates experiments from the contest journal; never mix state |

Paper fills are optimistic: a limit at the last price may fill in the simulator when it would not in the
market. Record the actual paper fill and compare with the intended limit; if the difference is material,
widen the price band or reduce size.

## 7. Copy trading and "winning trader" data

**What exists.** moomoo's paper-trading competition leaderboard has a **Copy Trading** button in the app;
a community post from 19 Oct 2026 describes using it on the leaderboard
([post](http://www.moomoo.com/community/feed/day-8-of-paper-trading-can-copy-trading-experts-really-117467248328710)).
Moomoo also describes social/copy trading as a platform feature
([learn article](https://www.moomoo.com/us/learn/what-is-social-trading)). This is an **app feature**.

**What the API exposes.** Nothing for this. The 104-tool moomoo MCP catalog has no leaderboard, top-trader,
follow or copy endpoint. `quote_community_search` returns posts; `quote_user_security` returns only your own
watchlist; `quote_top_ten_brokers` is HK broker flow. The moomoo OpenAPI is quote/trade infrastructure, not
the social leaderboard. So Ballast cannot read the top-trader list or mirror positions through a supported
interface.

**Why it is a poor contest strategy even if it were accessible:**
- **Selection bias.** The top 10 of a large field over four weeks is mostly the tail of a distribution. A
  +1,000% paper return usually means concentrated options or leverage, not a repeatable process.
- **No risk process.** Copying a leader imports their sizing, concentration and exits, which violate our
  0.5% per trade, 2% open risk and 30% catalyst gross limits. Our Risk Officer would veto most of it.
- **Lag and partial disclosure.** Leaderboard positions and updates are delayed and incomplete. By the time
  a copy fills, the edge may be gone; exits are worse.
- **No audit trail.** "I copied a stranger" is not a thesis, invalidation or score. Judges score risk design
  and explainability; this fails both.
- **Terms and automation risk.** Screen-scraping the app or calling undocumented endpoints is brittle and
  may breach the platform's terms or the contest rules.

**Decision.** Do not build copy trading into Ballast. See `SKILLS.md` D19. If the owner wants to study it:
- use the app manually, outside the contest journal, or in a **separate practice account**;
- record only symbols and dates, never credentials;
- treat it as a weak idea source (catalyst strength ≤ 1) that still has to pass `ballast ideas` and
  `risk-check`;
- revisit only if moomoo publishes a supported read-only leaderboard API.

## 8. Source hygiene

- Every idea has a `sources` list with a URL and a timestamp; no URL means catalyst strength 0.
- Prefer primary sources (filing, company release, exchange) over summaries; two independent sources for a
  market-moving claim.
- Do not commit `raw/` payloads, `data/`, account ids, tokens or `.env`; only normalized state and the
  journal are committed.
- Respect rate limits: about 100 req/min per IP, shared across Qoder MCP traffic. Back off on code `-11`.
- Check coverage before trusting a factor. A US contest cannot use HK-only tools; a snapshot tool may need a
  subscription the MCP does not expose.
- Data is not free to redistribute. Paid sources are for internal research only; the public dashboard shows
  aggregate paper results, not raw vendor data.
