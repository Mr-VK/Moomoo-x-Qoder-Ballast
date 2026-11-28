# Decision log

Newest first. Change a decision by adding a new entry; never edit history.

## 2026-11-17: the old practice account is Project Alpha's; Ballast is blocked from it
The owner now has two paper accounts on one moomoo login: the old one stays with Project Alpha, the new one is
for the contest (connected separately through the MCP). Qoder.
- `state/blocked_accounts.json` lists the old account. `bind-account` refuses a blocked id and `account-check`
  fails while one is bound or ingested, so no trading step can run against Alpha's account.
- The 16 Nov practice trades stay in Alpha's account; Ballast does not manage or close them.
- The contest starts clean when the new account is bound (HANDOFF §5).

## 2026-11-17: three workers plus one orchestrator; sources documented; copy trading is out
Owner: "I don't think we need 6 agents. Stick to 3 agents and an orchestrator." Also asked for the source list
and whether moomoo's leaderboard copy button can be a strategy.
- **D18 desk.** `ballast-strategist` (research + plan; absorbs Researcher), `ballast-risk-officer` (risk check +
  hourly guard; absorbs Guardian), `ballast-executor` (orders), `ballast-orchestrator` (chains, git, `eod`,
  dashboard, final package; absorbs Desk Lead + Reporter). 5 skills, 14 deployments (9 scheduled + 5 manual).
  Separation of duties is unchanged: Risk never places; the Executor only places approved, kill or exit tickets.
- **Guard cadence.** Every hour at :15 from 10:15 to 15:15 ET (to 12:15 on 27 Nov) instead of :15/:45. Cost:
  up to 60 minutes of exposure between checks. Compensated by smaller slices, the -2%/-3%/-6% kills and SGOV.
  No separate 08:05 morning run: the 08:45 pre-market chain refreshes data first.
- **D19 copy trading.** No copy-trading automation. The leaderboard Copy button is an app feature; the 104-tool
  MCP has no leaderboard, top-trader or copy endpoint (`quote_top_ten_brokers` is the HK broker queue;
  `quote_community_search` returns posts; `quote_user_security` reads only our own watchlist). Copied books are
  selection-biased, lagged and unauditable, and cannot be sized inside 0.5%/2%/30% limits. A leaderboard name
  may be a weak idea lead (strength <= 1) that still has to pass `ballast ideas` and `risk-check`.
  Manual study of another trader, in a separate practice account, is allowed but is not part of the desk.
- **Sources.** `docs/SOURCES.md` lists every news, sentiment, fundamentals, backtest and simulation source with
  a trust tier (Wired, Proven, Candidate, Not usable). Weak sources cap idea strength; every idea carries a URL.

## 2026-11-16: after the kickoff, Active profile, catalyst sleeve, Qoder builds the dashboard and analyst
The kickoff changed the brief: returns weigh about 55%, placing no orders fails, intraday and pre/post-market
trades, long and short, options single-leg, enter only at a risk/reward score of 70+. Qoder.
- **Contest profile is now `config/active.yaml`** (owner chose "Active" on the decision card): stock dip-buy
  10 x 8% plus one 3x index ETF slot at 15% (RSI(2) < 10). `config/contest.yaml` (3%) stays as a fallback.
- **Kill switches moved to -2% soft, -3% day, -6% drawdown**, backed by the gate: the old tight kills stopped the
  bigger slices too often (engine v0-v4 in RESEARCH step 4). SGOV kept, 30% cash kept for catalyst trades.
- **Gate result logged, two criteria failed:** CAGR 6.0%, Sharpe 0.59, max drawdown -18.5%, 66% of contests
  positive, median +0.13%, bad case -3.06%, bad-case drawdown -3.9%. Fails Sharpe > 1 and bad-case drawdown better
  than -1.5%; accepted as the cost of the owner's higher-return choice. (The gate re-run on the final config,
  `reports/backtest/gate_active.json`, fails three of five: Sharpe 0.45, 45.8% of contests positive, p05 contest
  drawdown -3.26%. It is filed as `"pass": false` and is still the desk's own record.)
- **Catalyst sleeve added** (`ballast/catalyst.py`, skill `ballast-catalyst`): the Strategist finds news, theme and
  opening-range ideas (the owner's intraday study: only TSLA was positive), `ballast ideas` scores them 0-100 on
  reward:risk, trend, catalyst, liquidity and stop sanity, and only 70+ trades. 0.5% of equity at risk per trade,
  2% open, 4 open, 6 new a day, intraday (flat by 15:45) or swing (2 sessions at most). Shorts and single-leg
  options are allowed as experiments, dropped if they don't work. Ideas only from Project Alpha, no code.
- **Intraday schedule:** pre-market 08:45, open 09:50, midday 12:30, close 15:20, Guardian at :15 and :45.
  Credit estimate rises to about 600-1,650 for the contest.
- **The monitoring dashboard and the Ballast Analyst (Forward mode, A2A) are built in Qoder, not here** (owner:
  "These should go into md file for qoder"). Specs in `docs/QODER_BUILD.md`; product spec in `docs/PRD.md`. The
  engine writes the dashboard's data feed, `reports/status.json`, after every step.
- **Fixed:** the risk allowance double-counted the calendar slice, so SPY's cap is now 10% (test updated).

## 2026-11-15 (late night): Qoder + moomoo launch design, from the real docs
Read the moomoo MCP and Qoder Cloud Agents docs (downloaded on the owner's Mac; no API calls, no credits). Qoder.
- **Closing chain = one Qoder multi-agent session** (`ballast-desk`, 15:20 ET): a thin desk lead delegates to
  Researcher -> Strategist -> Risk Officer -> Executor in a shared sandbox. Replaces four separate deployments:
  one setup instead of four, fewer credits, and a clearer orchestration story.
- **Guardian is a coordinator with the Executor as its only child**, so a kill is placed in the same session
  and the Guardian never holds order permission. Guardian checks cut from every 30 min to 10:00, 12:00, 14:00 ET
  plus a guard at the start of the chain (credits; kills in the backtest are close-based anyway).
- **Permissions:** `sim_trade_input/modify/cancel_order` always_allow for the Executor only; every other known
  moomoo tool disabled per agent; live `trading_order_*` disabled for everyone. Test: `tests/test_qoder.py`.
- **moomoo paper orders are LIMIT/MARKET only** (no STOP, MOC, time-in-force): the Guardian stays the stop, orders
  are marketable limits near the close, tagged with the ticket id because placement is not idempotent.
- **Data: yfinance in the sandbox** (`ballast fetch`, new `ballast snapshot`), since moomoo quote snapshots need a
  subscription the MCP does not expose and history is quota'd per symbol. moomoo klines are the fallback.
- **Crons name explicit contest dates** (17-20, 23-25, 27 Nov) in America/New_York; manual deployments for
  discovery, dry run (`BALLAST_MODE=dry`), kill-now and the final report.
- **Credits:** estimated 270-700 for the whole contest; run it on the contest Pro credits, not the 300-credit
  trial. Open question for kickoff: the docs say personal-mode Cloud Agents uses Teams add-on credits.

## 2026-11-15 (late): contest sizing and growth profile
- **Contest trades the 3% slices (config/contest.yaml).** Owner chose it on the decision card over Qoder's 2%
  recommendation. 2% (config/conservative.yaml) stays the fallback.
- **4% and 5% slices rejected:** in the contest simulation both fail the gate (bad-case contest drawdown -1.6% and
  -2.0%; Sharpe 0.91 and 0.73) and add almost no return, because the daily loss limits trip more often.
- **Growth profile "Ballast Core" (config/growth.yaml)** for the fund-manager story: 40% SPY + 40% QQQ while each is
  above its 200-day average, plus the stock dip-buy (10 x 2%), wider kill switches (-3% / -5% day, -20% drawdown).
  Backtest and shadow book only: it never trades the contest account. Engine, 10 years: 12.6%/yr vs SPY 15.1%,
  max drawdown -16.8% vs -33.7%, Sharpe 1.03 vs 0.87. Since 2008: 10.3%/yr vs 11.6%, drawdown -18% vs -51%.
  Claim we make: index-like returns with half the drawdown and better risk-adjusted return; not that it beats the
  index outright.

## 2026-11-15 (night): strategy scorecard
- **Nine strategies scored with the real engine** (`research/scorecard.py`, `reports/backtest/scorecard.json`):
  30% contests positive, 25% median in-contest Sharpe, 25% bad-case contest drawdown, 20% Sharpe over T-bills.
  ETF dip-buy 75 (but ~4 orders per contest and almost no edge over T-bills), stock dip 10 x 2% 67,
  stock dip 10 x 3% (default) 61, first plan (ETF trend 7%) 40. Qoder.
- **Recommendation: trade the conservative stock dip (10 x 2%)**: same edge over T-bills and trade count as the
  default, smaller drawdowns, higher score. Pending the owner's choice; config default unchanged until then.

## 2026-11-15 (evening): gate run, strategy revised
- **Gate result (PLAN section 5), 10 years to 13 Nov 2026, 502 simulated 8-session contests.** Qoder.
  - First plan (ETF trend + index IBS dip-buy): **fail**. Sharpe 1.08 (0.61 over T-bills), but 5th-percentile
    8-session drawdown -1.74% and the drawdown kill in 6.4% of windows. Conservative version: fail (kill 2.5%).
  - **Default (stock dip-buy, 10 x 3%, 10% cash buffer): pass.** Sharpe 1.12 (0.36 over T-bills), max DD -4.1%,
    68% of contests positive, median +0.09%, 5th-percentile contest DD -1.22%, drawdown kill 0.2%, ~24 orders.
  - **Conservative (10 x 2%): pass.** Sharpe 1.46 (0.35 over T-bills), 69% positive, 5th-pct DD -0.80%.
  - **We trade the default**, per the plan's rule. Same edge over T-bills as conservative, a bit more return.
- **Strategy changed from ETF trend to a stock dip-buy sleeve.** Owner asked for a stable, risk-adjusted strategy
  over large/mid caps and ETFs with enough trades to demonstrate the agents; ~25 variants tested
  (`docs/RESEARCH.md`). Stock dip-buy had the best edge over T-bills and the best 8-session profile.
  Textbook parameters (RSI(2) < 5, 200-day trend, exit above the 5-day average), not the best-looking ones.
- **ETF trend sleeve and ETF dip-buy sleeve kept in code, off by default:** both lowered risk-adjusted results.
- **Regime halving (SPY vol > 25%, SPY below 200-day) switched off:** it sold open dip-buys near their lows.
  Event halving (NVDA/FOMC, 18 Nov) and all kill switches kept.
- **10% cash buffer + SGOV rebalanced only at 5% drift:** stress test showed each stock trade also traded SGOV,
  doubling costs; at 10 bps per side the default failed. After the fix it passes base, next-day-signal and
  2008-start checks. Still fails Sharpe at 10 bps per side: costs are the main live risk.
- **Gate measured on simulated contests**, not one 10-year run: the drawdown kill in a continuous run measures from
  a years-old peak, which is not how a fresh contest account works.
- **Known bias:** the stock list is today's names (survivorship), so stock results are optimistic. The survivorship-
  free ETF version of the same rule also works on its own.
- **Data:** free Yahoo daily bars via yfinance, downloaded on the owner's Mac (sandbox blocks Yahoo). Not committed.
- **New repo Mr-VK/Ballast** (owner created it), separate from Project Alpha.

## 2026-11-15
- **Ballast is a separate project from Project Alpha.** Owner: "Do not break or change our internal strategy. The
  competition strategy and everything should be separate." No shared code, config, data or accounts.
- **Daily, ETF-only, long-only, T-bill ballast + volatility-targeted trend + small dip-buy and pre-holiday overlays.**
  Qoder. Why: judging is 25% risk-adjusted return and 75% design/Qoder/docs; 8 sessions make raw return mostly luck;
  daily decisions suit scheduled cloud agents and need no minute-level stop babysitting (the paper account may reject
  STOP orders).
- **Six agents with separation of duties; only the Executor may place orders (MCP permission policies).** Qoder.
- **Kill switches: -0.75% soft stop, -1.25% daily kill, -2.5% drawdown kill, manual STOP.** Qoder.
- **Events: 18 Nov flagged (NVDA after the 17 Nov close, confirmed by Nvidia; FOMC minutes 2pm ET).** First night at half risk.
- **Pending: real-data backtest gate on 16 Nov** (PLAN section 5). Until then only synthetic plumbing tests have run.

## 2026-11-16 (after kickoff): Active profile, catalyst sleeve, account binding
- **Active profile replaces the 15 Nov default.** 10 x 8% stock dip sleeves, one 3x ETF slot at 15%, SGOV ballast,
  30% cash target. Kills -2% soft, -3% daily, -6% drawdown, 40 orders/day, 3% price band. The 10-year gate and
  502 simulated contests pass on the axes that matter (66% positive, median +0.13%, bad-case -3.1%); Sharpe > 1 and
  a bad-case drawdown above -1.5% are not met and that cost is accepted. Numbers live in `docs/SPEC.md`.
- **Catalyst sleeve added.** Score 0-100 (reward:risk 40, trend 20, catalyst 20, liquidity 10, stop 10); only 70+
  becomes a ticket; 0.5% risk/trade, 2% open risk, 30% gross, 4 open, 6 new/day, <= 2 swing sessions, 1% option
  premium, shorts allowed. It is a controlled experiment, not a certainty; drop a setup after 5 losing trades.
- **Intraday entries stop at 15:10 ET (12:10 half day)**, not 15:45: the closing chain starts at 15:20 and must not
  add new intraday risk. Exits, kills and take-profit orders can still run after flat-by.
- **Combined gross ceiling 98% and a 5% hard cash floor**, with SGOV exempt because it is the cash sleeve. Without
  the combined cap the core and catalyst sleeves could each pass their own test and add to a margin-funded book.
- **Kill mode moves everything to SGOV**, including the operating cash buffer, rather than leaving 30% idle while
  claiming to be flat.
- **The account switch is a binding, not a config edit.** `bind-account` writes `state/moomoo.json` and
  `state/contest.json` and archives the old journal. Account IDs never appear in prompts or code.
- **MCP-first data; no Yahoo from the cloud.** `ingest-account`, `ingest-snapshot`, `ingest-bars` and
  `ingest-calendar` normalize raw MCP payloads; `seed-bars` unpacks a recent-bar seed for a cold start. yfinance
  remains a laptop-only convenience.
- **Docs and skills are one system.** `SKILLS.md` holds decisions and rules, `docs/PRD.md` holds intent,
  `docs/SPEC.md` holds interfaces and acceptance, `HANDOFF.md` holds coordination, `QUICKSTART.md` holds the layman
  path. `docs/PLAN.md` keeps its 15 Nov banner as history.
- **ATR stays the simple mean of true range over n days.** This is the definition every backtest number was
  measured on. Do not swap in Wilder smoothing without rerunning the backtest and updating `docs/SPEC.md`.
- **All 104 moomoo tools are configured explicitly.** `qoder/moomoo_tools.txt` is required by the deploy script;
  every tool is either `always_allow` for the listed groups or `always_deny`. Tests fail if a tool is unconfigured
  or if any agent other than the Executor allows a paper order tool, or anyone allows a live/crypto order tool.
- **The dashboard is generated by the repo, not hand-written.** `ballast dashboard` (and every status write) builds
  a self-contained `reports/dashboard.html`: data inlined, freshness banner, agent dots, mode pill, refresh button,
  15-minute refresh, light/dark and a phone layout. A GitHub Action mirrors only `status.json` + the page to the
  public `BallastStatus` repo and refuses files containing account ids or secrets. This keeps the private repo
  private while giving the owner and judges one link.
- **The Analyst is a separate Forward template with no MCP server and no write tools.** It answers from the repo
  and cites the file each number came from; the system prompt refuses trade requests. The hard guarantee is the
  template: there is no moomoo credential and no order tool to misuse, not just a polite prompt.

## 17 Nov 2026 - Owner position and sizing limits (D21)

**Decision (owner):** the active book is at most **6 open positions**, no position above **25% of equity**,
a **stock/ETF mix** (at most 3 single-stock slots), **idle money in cash**, **reward:risk at least 2:1**
(2.5:1 for leveraged ETFs and options), and **70+ confidence** per trade. If nothing has traded in the
first 30 minutes, the desk flags it for a manual owner override (55-69, one day, logged). When the book
is full, exit a winner up 6%+ first, otherwise a loser down 3%+ running toward its stop, before opening
another name.

**Why:** the owner never asked for a 70% SGOV sleeve or 10 x 8% stock slices; those were our own sizing.
The owner's brief (risk-adjusted return, 4-6 positions, 20-25% per position, balanced ETFs and stocks,
2:1 to 3:1 reward:risk) is the requirement, so the config has to follow it even where the backtest
prefers the larger, more diversified book.

**What changed:** `config/active.yaml` (stock_dip 3 x 15% RSI 10, lev_dip off, etf_dip 2 x 15%, SGOV
sleeve off, max_positions 6, max_position_pct 0.25, rotation 6% / -3%); `strategy.rotation_pick` and the
plan caps; `risk.check_orders` position count + ceiling; `catalyst` score 70, R:R 2.0/2.5, override floor
55, position cap 20% (10% leveraged); `live.attention` + `live.set_override` + `guard` attention file;
`ballast override` CLI; dashboard ACTION REQUIRED banner; 6 new tests in `tests/test_limits.py`.

**Alternatives considered:** (1) keep the 10 x 8% + SGOV book because its 10-year numbers are better
(Sharpe 0.71 vs 0.45, 66% vs 49% of 8-session windows positive). Rejected: it breaks the owner's limits.
(2) 4 stocks at 15% + 2 ETFs at 15% (Sharpe 0.20). Worse than 3 + 2. (3) 2 stocks + 2 ETFs + one
leveraged slot (Sharpe 0.46) but the owner wants leveraged exposure only when the R:R permits, so the
leveraged slot lives in the catalyst sleeve, not the core. **Chosen: 3 stock + 2 plain-ETF dip slots at
15%, RSI(2) < 10, no SGOV, no core leverage.** Compliant backtest: Sharpe 0.45, CAGR 4.1%, max DD -18.7%,
avg gross 42%, 49% of windows positive, p05 -2.85%, drawdown kill in 12.4% (SPY: 63% positive, p05 -4.56%).

**Consequence:** less backtested return than the old book; the 75% of the score that is design, Qoder usage
and docs is unaffected, and the live catalyst sleeve is where the owner's 2:1-3:1 R:R setups add upside.

## 17 Nov 2026 - One action plan per setup, and a trade history that explains itself (D22)

**Decision (owner):** the desk may trade intraday in the pre-market, the regular session or after hours, but
only when the setup maximizes the chance of profit, and a single strategy is not allowed to stand in for all
of them: each stock or ETF gets an action plan that fits its chart, its news and its session. Every trade must
be explainable afterwards (why it was entered, when, why it was exited, when) so the owner and the agents can
retrain on winners and losers alike. Below a 70 confidence score the desk asks the owner instead of trading.

**How:** `config/active.yaml` -> `playbooks:` defines `catalyst_momentum`, `opening_range_break`,
`gap_fill_fade` and `trend_continuation` (plus the rule-based `pullback_bounce`), each with its own sessions,
entry window, horizon, reward:risk floor, stop band and trailing rule. `ballast/playbooks.py` checks every
idea against the plan it names; a mismatch (session, horizon, stop ATR, R:R, after-hours strength, opening
range before 09:45) is a hard reject like a bad R:R, never an override. The guard trails a catalyst stop to
breakeven at +1R and then by the plan's ATR distance. Reasons, sleeve, playbook and score travel from the
ticket onto the fill; `ballast/trades.py` rebuilds every round trip; the dashboard shows each closed trade
with an (i) panel (entered, why, playbook/score, exited, why, result, tickets) and a per-playbook P&L table.

**Why:** the owner's brief is risk-adjusted return, not activity. Different setups have different edges and
different invalidation; scoring them under one rule set flatters some and kills others. Holding the reasons
next to the P&L is the only way to keep the good plans and drop the bad ones on an 8-session sample.

**Consequence:** the Strategist must name a playbook and can no longer send a generic idea; ideas without one
are logged as skipped, which is visible on the dashboard. Pre-market trading is limited to the plans that can
be evaluated before the open. The override path (55-69) still exists for score alone, never for a plan
mismatch.

## 17 Nov 2026 - Owner-directed guided starter trades: SPY + AMZN at ~12% each (D24)

**Decision (owner):** "Start trading. Lets buy minimally of any one or two of the Mag7 stocks or palantir
and SPY, QQQ. Pick any of these. Have a very minimal exposure 10 - 20% of the capital per position. Lets
see how it goes. This can be a guided trade."

**Chosen:** **SPY 16 sh @ limit 742.50** (`2026-11-17-G-SPY-1`) and **AMZN 46 sh @ limit 260.50**
(`2026-11-17-G-AMZN-1`) — about 11.9% and 12.0% of the $100k, 23.8% invested, the rest in cash. Both are in
the contest universe and both pass `risk.check_orders` (cash reserve, 25% ceiling, 6-position cap, 3% price
band). Rejected from the owner's shortlist: NVDA (Q3 results tonight — the staged `NVDA` override handles
that separately), QQQ (2.2% below its 200-day, the desk does not buy dips under the trend), PLTR (not in
`config/active.yaml`).

**Why these two:** AMZN has the desk's own dip signal (RSI(2) 8.1, 5.3% above its 200-day) and SPY is the
index proxy the whole strategy is built around (RSI(2) 10.0, 1.4% above its 200-day) after a 1.9% down day;
buying the starter at the open is an owner-guided early version of what the 15:20 core plan would consider.

**Levels:** stop 1.5 ATR(10) below entry and target at 2R — SPY 718.16 / 784.77, AMZN 242.83 / 292.24 —
maximum loss at both stops about $1.1k (1.1% of equity), inside the 2% open-risk limit. Time limit 10
sessions, no new averaging down.

**How enforced:** `state/guided.json` plus `ballast/guided.py`. `live.core_positions` and `plan` exclude
guided symbols, so `plan`/`risk-check` neither sell them at the 15:20 close nor open a second core position
on top; `guard` turns stop, target, the 10-session limit and any kill switch into SELL tickets in
`exit_tickets.json`, which the Executor places (moomoo paper has no broker stops). `record-fills` flips a
guided entry from `pending` to `open` at the real fill price.

**Exception to "only the Executor places orders":** no Executor session existed before the 09:30 open and
the owner asked to start now, so the orchestrator placed these two tickets itself, with the owner's explicit
authorisation recorded here and in the orders journal (`state/journal/orders.jsonl`).

**Consequence:** the core dip sleeve keeps at most 4 free slots (6 minus the 2 guided); if either guided
position closes, its symbol returns to the core plan. The catalyst sleeve is unchanged: NVDA can still be
taken tonight if the 08:45 run scores it and the staged override admits it.

## D25 - The moomoo link is health-checked and visible (Approved 17 Nov)
The desktop moomoo connector drops whenever a trading-plane call is rejected (`-32603`): the Qoder runtime marks
the whole server `needs-auth` and quote calls fail with it. Evidence in the connector log: drops at 09:16, 14:42
and 14:46 UTC, each immediately after an account call; a re-authorization restores it for minutes, not hours.

Rules: (1) every agent records the outcome of its moomoo calls with `python -m ballast link-check --ok|--fail`
into `state/link.json`; (2) no retry loops on a rejected trading call; (3) the dashboard shows a link pill and a
red banner while the link is down, so a drop is never silent; (4) scheduled trading stays on the cloud agents'
vault credential, which is independent of the desktop connector.

## 17 Nov 2026 - Every trade leaves within two sessions unless it is winning (D26)

**Decision (owner):** "Every position that we enter must be exited within the same day or the next day.
If it's a winner, it's okay to hold, but losers must be cut if the setup is such a way that it would lose
the next day too." The same limit applies to any option position.

**How:** the exit rule is now the same in all three sleeves. (1) A trade entered today is not judged today;
(2) at the next session, if it is below its entry and below the 5-day average (dip sleeves) or simply below
its entry (guided, catalyst, options), it is closed with reason "loser at the next session"; (3) a winner
may run, up to `winner_max_sessions` 5, then a hard-cap exit; (4) a trade that is neither a winner nor a
loser leaves at `max_hold_days`/`max_swing_sessions` 2; (5) stops and targets still fire first, and the kill
switch still overrides everything. The old 5-session (dip) and 10-session (guided) limits are gone.

**What changed:** `ballast/strategy.py` (dip exit block), `ballast/guided.py` (`exits`), `ballast/catalyst.py`
(`exits`, including swing options), `config/active.yaml` (`max_hold_days: 2`, `winner_max_days: 5`,
`catalyst.max_swing_sessions: 2`, `catalyst.winner_max_sessions: 5`), `state/guided.json`
(`max_sessions: 2`, `winner_max_sessions: 5`), `ballast/report.py` (guided horizon text). Tests:
`tests/test_strategy.py` (2), `tests/test_guided.py` (2), `tests/test_catalyst.py` (2), all on synthetic
data so a losing next session and a winning run are both exercised.

**Why:** on an 8-session contest, a dead position costs a slot and a day; the dip edge is a 1-3 day bounce,
so if the bounce did not come by the next session the thesis failed. Winners are the only positions whose
thesis is still working, so they get room (to 5 sessions) and the trailing stop manages them.

**Consequence:** more round trips and fees ($0.99/order), a lower average hold (was 5-10 sessions), and a
shorter window in which the dashboard's trade history can accumulate. A loser cut at the next session is
often cut on the open of a gap that might have recovered; the stop/target checks still fire first inside the
same session, so a trade that recovers before the guard run is not cut.

## 17 Nov 2026 - The options half of the book: long premium only, 5-9 DTE, two slots (D27)

**Decision (owner):** "Go with the recommended approach for getting a mix of stock and options trading
when and where possible. Idea is to gain, not lose money. So play with a risk adjusted return model at
all times. You can feel free to adjust position sizing if there is a clear winner."

**What we built:** the catalyst sleeve could already score a single-leg option; it now enforces the
design. (1) **Long premium only** — a ticket buys a call or a put and its maximum loss is the premium;
short puts/calls are deliberately not supported because a credit trade has no bounded loss in this model.
(2) **5-9 calendar days to expiry at entry** — a 3-day or 0DTE put is a hard reject (`store.option_expiry`
+ `catalyst.tickets_from_ideas`). (3) **Size** 1% of equity in premium per trade, 1.5% when the score is
90+ (the owner's "adjust sizing for a clear winner"), at most 2 option positions and 2% of equity in
premium across the book (`catalyst.check`). (4) **Exits** at -40% / +100% of premium (2.5:1), the
next-session loser cut and the 2-session cap from D26, and the kill switch. (5) **`failed_rally_put`**
playbook: RSI(2) 90+ with the close back under the 20-day, or a weak bounce below the 200-day; swing
only, stop 0.5-2.0 ATR on the underlying, R:R >= 2.5. (6) **`ballast put-scan`** writes
`state/put_candidates.json` with the liquid failed rallies and their ATR levels; the Strategist picks the
contract from the option chain (strike within 2% of spot, bid-ask <= ~5%) and writes a normal idea.

**Why not short puts now:** a cash-secured put on a $500 strike ties up $50k of a $100k account (half the
book in collateral) and can be assigned overnight; on an 8-session contest the premium does not pay for
that tail. If the owner wants them later, they need their own collateral rule and a separate risk check.

**What changed:** `config/active.yaml` (`catalyst.options` limits, `failed_rally_put`), `ballast/catalyst.py`
(expiry window, premium stop/target, conviction sizing, option slots and premium cap),
`ballast/store.py` (`option_expiry`), `ballast/putscan.py` + the `put-scan` CLI, `tests/test_options.py` (5),
`qoder/skills/ballast-catalyst|risk|desk`, SPEC §6.

**Consequence:** every option trade is now bounded by premium, short-dated but not decaying on arrival, and
capped at two positions. Long puts still lose their whole premium if the move does not come in two sessions,
so the put playbook demands a clean failed rally and a source; a marginal chart is a no-trade.

## 18 Nov 2026 - Enter with room above the 200-day, bank profit in pieces, stage entries, cap the correlated bet (D28)

**Decision (owner):** "We should maintain a good risk to reward ratio... but we may not exactly hit it all the
time at 2:1 or 2.5:1. So we got to take profit when it matters. Its an 8.5 day competition and we are on day 1,
so we got to get it right... Profitable returns are key no matter what. If we got to act fast, we got to do it.
We should not do high frequency trading though... Design it to be a winner."

**Why:** day 1 showed four gaps. (1) All six entries were made within a few minutes and all six were the same
trade: one US-large-beta bet (SPY/DIA/XLY moved within 0.2 points intraday). (2) CRM entered 0.05 ATR above
its 200-day - no cushion - and broke the line the same morning. Replayed on the 16 Nov bars, the new gate
blocks CRM (0.05 ATR), SPY (0.59) and DIA (0.78) and keeps AMZN (1.15), XLY (1.18) and DE (2.16).
(3) AMZN sat +$120 unrealized at 10:15 ET with no rule that could take any of it; the only exits were the
1.5-ATR stop and a 2R target 13.6% away (2.2 sigma), i.e. almost never. (4) A 2:1 reward floor set with a
3-ATR stop demands targets that two sessions cannot reach, so the floor was being satisfied on paper only.

**What we built** (`config/active.yaml`, `ballast/strategy.py`, `ballast/guided.py`, `ballast/catalyst.py`,
`ballast/live.py`, `tests/test_protection.py`):

1. **Location gate.** A new core, guided or catalyst long entry needs the close at least `min_cushion_atr`
   1.0 ATR above the 200-day (`long_min_cushion_atr` for catalyst). A core entry that fails it is skipped with
   a plain-language reason in the plan (`entry skipped: only 0.4 ATR above the 200-day, needs 1.0`).
2. **Stop under the 200-day, not in it.** The stop is `max(entry - stop_atr*ATR, sma200 - 0.25*ATR)`: never
   tighter than the line the setup is leaning on. Catalyst rejects any idea whose stop lands more than 0.25 ATR
   under the 200-day, because the thesis dies before the stop does.
3. **Profit mechanics on every long** (core sleeves and the guided block): stop to breakeven at
   `breakeven_at_atr` +0.5 ATR of high-water, trail `trail_atr` 1.0 ATR behind the high from +1.0 ATR, and bank
   `scale_out_frac` 50% at `scale_out_at_atr` +1.5 ATR (the runner is re-sized to half and keeps the two-session
   rule). Guided trades: stop 1 ATR, target 1.5 ATR, the same bank/breakeven/trail ladder. The 2:1 family still
   governs intraday catalyst and option tickets; it is no longer pretended on multi-session swing longs whose
   target is 2.2 sigma away.
4. **Staged entries.** At most `max_new_core_entries` 2 new core positions per session; the rest wait for the
   next session. No new entries at all on a session in which the book cut a position (a "cut latch", so the desk
   does not replace a broken trade with another in the same tape).
5. **Correlation cap.** `correlation_buckets`: `us_large_beta` = SPY, DIA, QQQ, XLY, AMZN, max 35% of equity
   including guided and catalyst stock exposure; the plan scales bucket members down, never up, and says so in
   `state/plan.json`.
6. **Two defects found while replaying today's tape** (`strategy._hold_or_exit`, `live._prune_book`,
   `risk.check_orders`): (a) the high-water mark was seeded from the daily high even on the day of entry, so a
   print that happened *before* the fill (CRM 211 at the open, filled at 199.82) armed the trail and produced a
   phantom "stop 202.85 hit" exit - the day's high now only counts once the position has been held overnight;
   (b) an entry approved in an earlier session but never filled stayed in the book with a fake entry price, so
   the plan kept treating it as held (EMR) - it is now dropped with a note and re-scored; (c) `check_orders`
   counted only core positions against the six-position cap, so a seventh name (EMR) passed risk-check while
   two guided positions were open - the cap now counts every sleeve.

**Consequence:** the desk trades fewer, better-located names and takes money off on the way up; some winners
will be trimmed just before they run (the runner keeps half, so the cost is bounded). A cut session will feel
slow - that is the point. The six 17 Nov entries stay in the journal as they were filled; replayed on the same bars, the D28 gate would
have admitted AMZN, XLY and DE (three names, 45% gross) and skipped CRM, SPY and DIA. For AMZN, neither new
rung had fired by 10:15 ET (+0.5 ATR is 262.78, +1.5 ATR is 273.76), so the +$120 was still unrealized that
morning - what changes from here is that the target is 1.5 ATR (273.76) instead of 2.2 sigma (292.24) and
breakeven arms at 262.78, so a move of that size becomes a decision instead of a wait.

## 18 Nov 2026 - If a trade that went under comes back to breakeven, take the small gain (D29)

**Decision (owner):** "Wait for CRM to rebound to 197+ and watch for crossing above our buy price and then we
can cut. There are some chance of little rebound of 2%. So lets watch every position likewise, if it turns out
positive and is running up, we can hold, otherwise we will cut the positions with minimal profit."

**How:** each open trade now records a low-water mark (the lowest close since entry). When it has traded at
least 0.1 ATR below its entry and the price comes back into the band `[entry, entry + 0.5 ATR)`, the desk
exits and books the small gain instead of waiting for the target. Above +0.5 ATR the trade is "running", the
ladder has armed and the runner is left alone. Core positions are judged on closes at plan time,
`_hold_or_exit` in `ballast/strategy.py`; guided positions are judged every guard run on the live price,
`ballast/guided.py`. The stop always wins, and a scaled runner is not affected.

**Why:** day 1 left six names under water and the only outcomes were "wait for a 2.2-sigma target" or "cut at
the next session". A retest of the entry is the last cheap exit a failed setup offers; taking +0.2% there is
worth more than a coin flip between +0.3% and -3%.

**Consequence:** more small wins and a lower average win, so the hit rate has to carry the expectancy; a name
that recovers and then runs 3% will have been sold near entry (that is the owner's call, made explicitly).
The low-water mark is stored next to the high-water mark in the book and in `state/guided.json`.

**Also this entry:** the owner approved the guided ladder on the two open positions, so AMZN moved to stop
246.31 / target 273.76 and SPY to stop 723.59 / target 760.59, logged as a `levels` note in
`state/journal/notes.jsonl`.

## 18 Nov 2026 - A dated event can hold a guided position through the small-gain exits (D30)

**Decision (owner):** "Watch Amazon with NVDA earnings and Anthropic IPO, it could move with that." The owner
also asked to keep taking small profits elsewhere: "exit when it turns profitable or hold if starts to run higher."

**How:** a guided position may carry `hold_through: YYYY-MM-DD`. Until that date the breakeven band, the
next-session loser cut and the session caps do not fire; the **stop, the target, the bank-half and the kill
switch still do**. AMZN carries `hold_through: 2026-11-19` for the Anthropic pricing (18 Nov) and first trading
day (19 Nov); its stop stays at 246.31.

**Why:** the D29 band would otherwise sell AMZN at +0.1% on the eve of a dated event the owner wants exposure to.
This is a deliberate, dated exception rather than a hole in the exit rules: it expires by itself and cannot be
applied silently to other names.

**Consequence:** AMZN can sit through a poor session without the loser cut; the stop (3.4% below) is the only
protection until 19 Nov. Core positions do not support `hold_through`.

## 18 Nov 2026 - Options take +60% and are entered only on a named setup (D31)

**Decision (owner):** "Don't randomly jump into trades, set a goal and go in. Not all at once. Only when the
setup is meaningful... it would definitely get us at least a 4-5% gain on one position... cut it max at 15%...
our returns should also be distributed and not coming from a single overtraded position." Asked to choose
between a +15% premium target with a -10% stop and a +60% target with the existing -40% stop, the owner chose
**+60% / -40%** (1.5:1): the option gains roughly 60% when the underlying moves 4-5%.

**How:** `catalyst.options.premium_target` 1.00 -> 0.60 (config, `ballast/catalyst.py` default, the
`failed_rally_put` exit text and the tests). Everything else stands: 5-9 DTE, one leg, premium = maximum loss,
1% of equity per trade (1.5% at score 90+), two option slots, 2% of equity in premium at most.

**Why:** a +15% target against a -40% stop needs a 73% hit rate to break even; +60% needs 40%, which is
plausible for a setup that has to clear the 70-point gate first. The owner also asked that gains be spread
across positions, which the two-slot, 1%-per-ticket sizing already does.

**Watch, not trade:** NVDA gaped +4.8% after its 17 Nov print (162.95 vs a 155.46 close) while sitting ~20%
under its 20-day. The crowd's NVDA/QQQ/SPY puts are on the wrong side of that gap. The desk's entry needs a
completed failed rally (RSI(2) 90+ with the close back under the 20-day) or a breakdown after a weak bounce;
a gap-up day 1 is neither, so no option was opened on 18 Nov.

## 18 Nov 2026 - A quote snapshot only counts for the session it was taken (D32)

**What happened:** the 17 Nov late-session snapshot (`state/snapshot.json`, taken 23:19, 164 names) stayed in
the file overnight. `apply_snapshot` stamps a snapshot onto whatever day it is asked about, so every run on the
18th read those ticks as an 18 Nov bar. The put scan offered NKE as a weak bounce at 39.21 with RSI(2) 90; NKE
had in fact closed at 35.85 on 66m shares, 3.5x normal volume, and the trade was already over. The same path
feeds `plan`, `risk_check`, `guard`, `eod` and the dashboard's mark price, so the desk could have sized an
entry, marked a book, or fired a kill on prices that never traded.

**Fix:** the snapshot file carries `_day`; `live.snapshot_for(day)` returns it only when `_day` is that session,
and every consumer goes through it (bars, marks, ideas, dashboard). A file without `_day` is treated as stale,
never as today.

**Why this matters more than it looks:** the desk's whole edge depends on its levels being real. A phantom bar
does not fail loudly - it produces a plausible number, a stop off that number, and a decision. The 17 Nov bars
were also missing from the folder entirely; they are now backfilled from yfinance, and the four held names
checked against the broker (SPY, CRM, XLY, DIA) tie out to the last print to the cent.

## 19 Nov 2026 - The owner's own trades set the profit pattern (D35)

**What happened:** the owner traded 5829963 alongside the desk and his round trips were the day's only wins:
ANT (Anthropic day 1) 120 @98.50 -> 108.68 (+10.3%, +$1,221.60); SPCX short 100 @140.25 -> 137.50 (+2.0%,
+$275) then long 80 @136 -> 138.50 (+1.8%, +$200); PLTR 70 @155.625 -> 158.00 (+1.5%, +$166). He also cut
the desk's ACN at -2.85% himself. The desk's own core (ACN, XLF) both lost, because its exits sat at targets
2R away while the move that mattered happened inside the session. ANT was impossible for the desk: outside
the universe, no 50-day history, so the scorer returned 0.

**Change (rules only, no trades):**
- `catalyst.intraday_bank_at_r: 1.0` - a day trade that reaches +1R is banked whole, not held for a 2R target.
- `profit_lock_at_r: 0.75` / `profit_lock_keep_r: 0.25` on every momentum playbook - once +0.75R, the stop
  keeps 0.25R, so a winner cannot round-trip (AMGN was green overnight and closed red).
- New `ipo_day1` playbook and a fresh-IPO scoring path (`fresh_ipo: true`, first-day dollar volume, stop and
  R:R only, no trend gate). Owner approval still gates every entry, so a day-1 IPO is proposed, never taken
  blind.
- `live.load_bars` now loads any bar file present, so a name fetched outside the dip universe can be scored.

**Why:** the owner asked for the desk to fit the profitability pattern he proved on the day - fast banks on
dated catalysts, a mix of names, and no trades the desk cannot explain. Blind entries stay blocked by
`execution.require_owner_approval`.

## 19 Nov 2026 - Every sell needs the owner, and targets sit at 1R (D37)

**Owner, 19 Nov:** "Do not sell existing positions without my approval... Your suggestions are again at 2.5R
which is not realistic in a day. You got to eye for 1R or 0.5R to 0.75R."

**Approval gate now covers sells.** `execution.require_owner_approval` gates every ticket - entries, stop
exits, guided exits and the kill switch. Unapproved tickets are written to `state/held_orders.json`,
`state/held_exits.json` and `state/held_kills.json` with status `held`, never to `exit_tickets.json` or
`kill_tickets.json`, so no Executor can place them. The desk proposes; the owner approves.

**Consequence, stated plainly:** a stop and the -6% drawdown kill switch no longer act unattended. They fire as
held proposals and wait for the owner. If the owner wants the kill switch to act alone, that is a one-line
config change; until then the risk officer's protection is a recommendation, not an order.

**Targets.** Catalyst playbooks now carry `min_reward_risk: 0.6` and `max_reward_risk: 1.2-1.5` (intraday vs
swing). The scorer gives full marks (40) to a target 0.6-1.5R away and zero to anything past 3R - distance is a
penalty, not a virtue. `intraday_bank_at_r` 1.0 -> 0.75, so a day trade is banked whole at +0.75R. Option
premium target 60% -> 40% (1:1 against the -40% stop): a +60% premium needs an underlying move a two-session
hold rarely delivers.

**Why:** his four winning trades on 19 Nov banked +1.5% to +2% (0.5-0.75R at the desk's stop distances); the
desk's losers were all waiting for targets 2R+ away.

## 19 Nov 2026 - The dashboard reads the broker, shorts included (D38)

**Owner, 19 Nov:** "The dashboard is still broken and is not upto date. Its not reflecting correctly and not
the info I want. Why is it breaking everytime?"

**Root causes, all three real:**
1. **The page built from `state/account.json`, which only moves when a chain step runs.** Between runs, the
   owner's own fills were invisible. At 15:10 ET the broker's total assets were $107,442.66 while the page
   showed $99.9k - a $7.5k hole made of his realized P&L.
2. **Shorts poisoned the cash field.** moomoo's `balance` is available cash with 160% of the short's market
   value frozen out of it. Ingesting it while a short was open would have computed a -6% kill, so the guard
   refused to ingest at all - and the page froze.
3. **A stale server process** served old code after the 18 Nov merge, so a fixed stop still rendered empty.

**Fix:**
- `ingest-account` reconciles a short book off `total_asset`: `cash = total_asset - long_mv - short_mv`, so
  equity lands on the broker's number to the cent, and `cash_available`/`long_mv`/`short_mv` are kept for
  audit. Long-only books keep `balance + hold`.
- `data.normalize_cash` carries `hold` as frozen cash, plus `long_mv`/`short_mv`.
- An ingestion writes the day's authoritative equity point (`store.upsert_log`), so the curve moves on hand
  trades, not only on `eod`.
- Marks: the account's price wins over an older snapshot; a snapshot only replaces it when newer
  (`update_time`), in the report and in `prices_now`.
- Report: an `owner` sleeve for hand trades (`state/owner_book.json`), short-aware P&L sign, a broker block,
  and a "Waiting on you" panel for held orders/exits/kills.
- Dashboard day P&L is the account's (yesterday's close equity to now), not the open book's: marking only open
  positions read -0.25% on a +8.4% day. Freshness is measured from the broker read, not the page build.
- `guided.reconcile` no longer journals a close with no price (it logged `NVDA CLOSE @ None` during today's
  ingest); it notes the exit and waits for the broker fill.

**Owner's next read (15:11 ET):** cash $91,587.13, long MV $15,854.52 (DIS 132), short MV 0, total assets
$107,442.66, +7.44% on the contest. The 14:01 ANT short 210 @111.50 (order 3311996) was covered by then; NVDA
120 and AMGN 33 left the account. Exit prices stay unjournaled until the fills history reads back (connector
-32603 at 15:11).

**Lesson for the algo:** the desk's own two positions (ACN, XLF) lost -$191 to -$2.85% while the owner made
$8.4k on the same tape. The pattern to copy is not the size, it is the timing: enter on the session's dated
catalyst, bank inside the session, and cut the loser the same day. The desk now does that; what it lacks is
the ability to short a parabolic fade (ANT) and to see a name with no 50-day history (ANT, SPCX).
