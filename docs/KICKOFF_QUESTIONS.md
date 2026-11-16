# Questions for the kickoff (16 Nov 2026, Moomoo + Qoder teams)

Most important first; the why is what to push on if the answer is vague. Record answers in `docs/DECISIONS.md`.

## Must ask (if there is time for nothing else)
1. **Scoring:** exact risk-adjusted formula, scored dates, marked at last price or must we close? Does T-bill (SGOV) yield count? (Sets the T-bill weight and the last-day plan.)
2. **Credits:** do the contest Pro credits run Qoder Cloud Agents (the docs say personal mode bills Teams add-on credits)? When do they arrive? (Without it the 30% Qoder score has no engine.)
3. **moomoo MCP for the contest account:** is it the paper competition account (sim, US market 100), and does the MCP give US quotes and daily history to entrants? (Decides the data path.)
4. **Instruments:** SGOV and US ETFs allowed? Any banned tickers or price floors? (SGOV is 60%+ of the book.)
5. **Paper fills and fees:** fill price rule and whether $0.99/order is charged. (Costs are our main risk.)
6. **Qoder usage evidence:** what do judges look at (Cloud Agents session logs, IDE history, the deck), and which Qoder product must generate the deck?

## Full list

## Scoring (organisers)
1. Exact risk-adjusted formula (Sharpe, Sortino, return / max drawdown)? Daily or end-of-window? Does cash/T-bill yield count as return? (Decides how much sits in T-bills.)
2. Scored dates and prices: 17 Nov open to 27 Nov close? Must positions be closed, or marked at last price?
3. How are the top 10 picked: full weighted score, or a return/risk cut first? (A cut raises the weight of the 25%.)
4. Minimum trades or active days? Is a mostly-cash account penalised?
5. What earns full marks for "Qoder usage": Qoder logs, session history, credit usage, or only what the deck and repo show?
6. Is there a rubric or an example of a strong entry?

## moomoo paper account and MCP
7. Allowed instruments: US stocks and ETFs, SGOV specifically? Banned tickers, price floors, symbol limits?
8. The sim tools only take LIMIT and MARKET (no STOP, MOC, time-in-force): confirm, and confirm orders are DAY orders. Orders-per-day limit? Is the contest account `account_type` 2 (competition), market 100?
9. Paper fill price (last, bid/ask, slippage)? Fees charged ($0.99 platform fee)? (Costs are our main risk.)
10. History quota: how many symbols' daily candles, how far back? (Universe ~160 symbols.)
11. Cash or margin account? Does sale cash settle immediately for same-day rebuys?
12. Quote snapshots need a real-time subscription but no subscribe tool is exposed: do contest accounts get US quotes through the MCP? Does OAuth (2 h tokens, refresh) survive 10 days of unattended runs?

## Qoder Cloud Agents
(Answered by the docs on 15 Nov, so no need to ask: Vault MCP OAuth, per-tool MCP permissions, cron with an IANA
timezone, coordinator -> child agents, GitHub push, credits per run. See `docs/AGENTS.md`.)
13. **Do the contest credits work for Cloud Agents (API/console) in personal mode?** The docs say personal-mode
    Cloud Agents draws on Teams "Shared Add-on Credits" ($40 / 3,000), not plan credits. If the contest Pro plan
    does not cover it, what should entrants use? (Decides whether the desk can run in Qoder at all.)
14. How do we get the $20 Pro credits, when, and do they stack with the 300 trial credits? Expiry date?
15. Does moomoo's OAuth support dynamic client registration for Qoder's Vault `/oauth/start`, or is there a
    client id for Qoder? (Otherwise we import tokens into the Vault.)
16. Qoder calls MCP servers from a shared IP range (8.216.144.48/28) and moomoo limits 100 requests/min per IP:
    is the contest whitelisted, or should we budget for other entrants' traffic?
17. Can the sandbox reach Yahoo Finance (free daily bars)? If not, how many symbols' history can moomoo serve?
18. Which models are in the Cloud Agents catalog and their price factors; is the "efficient" tier free here?

## Submission
19. "Qoder-generated" deck: which product (IDE, QoderWork, Cloud Agents)? Template or slide limit?
20. Runnable package: GitHub repo or zip? Must it run without our moomoo login?
21. Demo format and length (video/live)? Finals presentation length on 8 Dec?
22. Code and strategy ownership after submission; can the repo stay private?
