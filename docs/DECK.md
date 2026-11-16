# Deck outline (generate in Qoder; fill numbers from reports/summary.json and the journals)

1. **Ballast: a risk-first AI trading desk.** One line: three Qoder Cloud Agents plus an orchestrator run a paper
   account the way a small fund desk would: research and strategy, independent risk, execution, reporting.
2. **The brief and how we read it.** 8 sessions, $100k paper. 75% of marks for design, Qoder usage and docs;
   25% for risk-adjusted return. So: maximise return per unit of risk, and make every decision traceable.
3. **Strategy.** Owner limits first: 6 positions, 25% ceiling, 3 stock + 2 plain-ETF dip slots at 15%,
   idle cash, plus a scored catalyst sleeve (+ pre-holiday SPY). Thesis and invalidation (PLAN.md, PRD §8).
   How we chose it: 25 variants, 10 years, 2,245 simulated 8-session windows; the first plan failed our own gate (RESEARCH.md).
4. **Risk design.** The limits table, the four kill switches, separation of duties (MCP permission policies).
5. **The agent desk.** Diagram: Orchestrator -> Strategist -> Risk Officer -> Executor; the hourly guard runs
   Risk Officer -> Executor only on tickets; git as the shared ledger. Schedules (ET/SGT).
6. **Qoder features used.** Cloud Agents, Deployments (cron, America/New_York), Vault (MCP OAuth), MCP toolset with
   always_allow / always_deny per agent, custom Skills (5), artifacts (dashboard), Qoder-generated deck.
7. **Results.** Equity curve vs SPY, return, volatility, Sharpe, max drawdown, % days up, money at risk over time.
8. **A day in the log.** One real session: plan JSON -> risk verdict -> orders -> fills -> report.
9. **What worked, what failed, why.** Honest list from the daily desk notes and risk events.
10. **Reuse.** One config, one CLI, tests, skills that drop into any Qoder account; how to point it at a new universe.
11. **Backtest context.** 10-year backtest and the 8-session window statistics; the gate we set before trading.
