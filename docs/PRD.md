# Ballast: product requirements (PRD)

Moomoo x Qoder AI Trading Agent Challenge, 17-27 Nov 2026 (8.5 US sessions). Version 2, 16 Nov 2026, after
the kickoff. The owner's decisions are logged in `docs/DECISIONS.md`.

## 1. Problem and goal
Run a team of AI agents on Qoder Cloud Agents that trades a $100,000 moomoo paper account every day of the
contest. The aim is a clearly positive return with controlled risk, and every decision should be explainable
and reproducible.

Scoring signals from the kickoff:
- The moomoo part (returns and risk) weighs about 55%, and Qoder usage about 45%.
- Placing no orders counts as failing.
- No penny stocks, no high-frequency trading, and little or no margin.

## 2. Users
- **Owner (trader).** Watches the desk, asks it questions, tunes it in Qoder and approves strategy changes.
- **Judges.** Read the deck, PRD, logs and dashboard, and may question the analyst agent.

## 3. What the system does
| # | Requirement | How Ballast meets it | Status |
|---|---|---|---|
| R1 | Trade every session | Rule-based dip-buy core (closing run) plus up to four catalyst runs a day (pre-market, open, midday, close) | built |
| R2 | Higher returns with stops | Active profile: stock dip-buy 10 × 8%, one 3x index ETF slot at 15%, and catalyst trades risking 0.5% of equity each to a hard stop | built |
| R3 | Enter only when risk/reward scores 70+ | `ballast ideas` scores each idea 0-100 on reward:risk, trend, catalyst, liquidity and stop sanity, and only 70+ becomes a ticket | built |
| R4 | Intraday, pre/post-market and holds of at most 2 days | Catalyst `horizon`: intraday (flat by 15:45 ET) or swing (2 sessions at most); `session` pre/post uses extended hours | built |
| R5 | Long and short; stocks, ETFs, leveraged ETFs, options | Shorts allowed on liquid names; leveraged ETFs capped at 10% per trade; single-leg options with premium of 1% of equity at most | built (options and shorts are experiments, confirmed in discovery) |
| R6 | Independent risk control | The Risk Officer can only shrink or veto. Kill switches: soft stop at -2% on the day, daily kill at -3%, drawdown kill at -6%. Only the Executor may place orders | built |
| R7 | Monitoring for the owner | Dashboard with a refresh button and auto refresh every 10-15 minutes, fed by `reports/status.json`, which the agents write after every step | data feed built; **dashboard to be built in Qoder** (`docs/QODER_BUILD.md` §1) |
| R8 | An agent that answers questions | Ballast Analyst in Qoder Forward mode, with A2A switched on. It covers screening, portfolio, strategy, risk, planning, sentiment and fundamentals | **to be built in Qoder** (`docs/QODER_BUILD.md` §2) |
| R9 | Visible Qoder usage | Cloud Agents (7 agents, 10 scheduled + 5 manual deployments), Forward mode (analyst), QCA assistant, skills, vault, multi-agent coordinator; iterating in the Qoder IDE | spec ready |
| R10 | Deliverables | This PRD, md files, decision log, journals, daily reports, and a deck made in Qoder chat at the end | ongoing |

## 4. Strategy (summary; details in `docs/PLAN.md`, `docs/RESEARCH.md`, `qoder/skills/ballast-catalyst`)

**Core: rule-based and backtested.**
- Buy the most oversold liquid large and mid caps (RSI(2) < 5) while they are in an uptrend and SPY is above
  its 200-day average.
- Sell on the bounce above the 5-day average, after 5 sessions, or on a 3-ATR stop.
- One 3x index ETF slot uses the same rule with RSI(2) < 10.
- Money not in use sits in SGOV (T-bills). 30% is kept in cash for catalyst trades.

**Catalyst sleeve: agent-found, rule-scored.**
- The agents look for news and theme trades (Anthropic IPO, NVDA earnings on 18 Nov, Musk/SpaceX, Black
  Friday retail, macro releases).
- They also look for opening-range breaks (TSLA first, the only name positive in the owner's intraday study),
  prior-day high/low breaks, and flags.
- Each idea needs an entry, a stop, a target and a source.

**Backtest of the core** (engine, 10 years; 502 simulated 8-session contests):

| Metric | Result |
|---|---|
| Contests ending positive | 66% |
| Median contest return | +0.13% |
| 1-in-20 good contest | +2.7% |
| 1-in-20 bad contest | -3.1% |
| CAGR | 6.0% |
| Max drawdown | -18.5% |

The catalyst sleeve has no backtest, because no intraday data is available here. Its live record is reported
daily: hit rate, average R, and P&L by setup.

## 5. Risk limits (`config/active.yaml`)

| Limit | Value |
|---|---|
| Risk per catalyst trade | 0.5% of equity |
| Open catalyst risk | 2% of equity |
| Catalyst gross exposure | 30% |
| Open catalyst trades at once | 4 |
| New catalyst trades per day | 6 |
| Position cap | 15% per stock or ETF; 10% per leveraged ETF |
| Option premium per trade | 1% of equity |
| Day soft stop | -2% |
| Daily kill | -3% |
| Drawdown kill | -6% |
| Orders per day | 40 (kickoff mentioned a 200-trade cap) |
| Minimum price | $5 |
| Minimum liquidity | $50M average daily dollar volume |

No margin beyond cash.

## 6. Architecture

```mermaid
flowchart LR
  subgraph Qoder Cloud Agents
    L[Desk lead] --> R[Researcher] & S[Strategist] & K[Risk Officer] & E[Executor]
    G[Guardian] --> E
    P[Reporter]
  end
  subgraph Forward mode
    A[Ballast Analyst / A2A]
  end
  E -- sim_trade_* --> M[(moomoo paper account)]
  R & S & G -- read tools --> M
  L & G & P -- git push --> GH[(GitHub repo: state/, reports/status.json)]
  GH --> D[Monitoring dashboard]
  GH --> A
```

Timing in ET, as listed in `qoder/desk.yaml`:

| Time (ET) | Run |
|---|---|
| 08:05 | Morning data |
| 08:45 | Pre-market run |
| 09:50 | Opening run |
| 12:30 | Midday run |
| :15 and :45, 10:15-15:45 | Guardian |
| 15:20 | Closing run |
| 16:10 | Report |

On the 27 Nov half day the runs shift to match the 13:00 close.

## 7. Success measures
- At least one order on every session, and no session without a Guardian check.
- Contest return above 0 with drawdown inside the -6% kill. Stretch goal: at least +3%.
- Catalyst hit rate and average R reported daily, with any setup that loses over 5 or more trades dropped.
- Credits within budget, about 700-1,400 for the contest (`docs/LAUNCH.md`).

## 8. Out of scope
- Live (real-money) trading.
- Multi-leg options.
- Margin.
- Penny stocks.
- High-frequency trading.
