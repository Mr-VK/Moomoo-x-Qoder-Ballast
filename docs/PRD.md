# Ballast: product requirements document (PRD)

| Field | Value |
|---|---|
| Product | Ballast, a paper-trading desk for the Moomoo x Qoder AI Trading Agent Challenge |
| Version | 3.1 |
| Date | 17 Nov 2026 |
| Status | Build baseline; 4-agent desk (3 workers + orchestrator); contest account pending |
| Owner | Karthik |
| Repo | `Mr-VK/Ballast` |
| Related | `SKILLS.md` (decisions), `docs/SPEC.md` (build contract), `docs/RUNBOOK.md` (operations), `docs/DECISIONS.md` (history) |

This PRD is the product contract. It is updated when a decision changes scope, requirements, success
measures or a user-facing behaviour. The implementation details live in `docs/SPEC.md`; the live limits
live in `config/active.yaml`.

## 1. Executive summary

Ballast runs a team of Qoder Cloud Agents on a $100,000 moomoo **paper** account for the 8 US sessions
of the contest: three workers (Strategist, Risk Officer, Executor) plus an Orchestrator. A rule-based core
buys short-term pullbacks in liquid large/mid caps, a scored catalyst sleeve takes selected news/event/
opening-range trades, and an independent risk layer can only shrink or veto. Every decision, order and fill
is journaled; a dashboard and a read-only Analyst make the desk explainable to the owner and the judges.

The product is designed to be **reusable**. Another person can copy the repo, edit one config file,
connect their own paper account, run a backtest and a dry run, and operate the same daily loop. The
"standardized" part is the process and the risk limits, not the return: markets do not guarantee a fixed
outcome.

## 2. Context and problem

The contest rewards a credible risk-adjusted return and a visible, well-designed use of Qoder. Most
agent demos stop at a chat or a single trade. The harder problem is an **operating desk**: data that is
fresh, a strategy with an edge, risk that is independent, orders that are traceable, and a daily loop
that runs unattended without placing a live order or leaking a credential.

The contest also has a hard failure mode: **placing no orders counts as failing**. The system must be
conservative enough to survive, but active enough to trade every session.

## 3. Goals, success measures and non-goals

**Goals**
1. Produce a positive, risk-adjusted contest return inside the -6% drawdown kill.
2. Trade at least once every session and never trade on stale data.
3. Make every order traceable to an idea, score, risk verdict and fill.
4. Show meaningful Qoder usage: Cloud Agents, skills, multi-agent delegation, Forward/A2A Analyst, vault,
   deployments, and IDE iteration.
5. Leave behind a reusable, config-driven product a layman can copy and run.

**Success measures**

| Area | Measure | Target |
|---|---|---|
| Participation | Sessions with at least one order | 8 of 8; no session without a Risk Officer guard check |
| Return | Contest return | > 0; stretch >= +3% |
| Risk | Max drawdown, daily kill, open risk | Inside -6%; never above the configured limits |
| Risk-adjusted | Sharpe/Sortino/Calmar, hit rate, average R | Reported daily; catalyst setups reviewed after 5+ trades |
| Qoder | Agents, skills, deployments, Analyst, A2A | 4 agents (3 workers + orchestrator), 5 skills, 14 deployments, Analyst live |
| Reuse | Clean-machine quickstart | A new operator can reach a plan + dashboard without reading code |
| Safety | Live orders, secrets, stale-data trades | 0, 0, 0 |
| Cost | Credits | <= 1,350 of 1,500 |

**Judging map (primary, as recorded):** 25% risk-adjusted return; 30% Qoder/Cloud Agent usage; 30%
strategy and risk design; 15% reusability and documentation. The kickoff summary also framed the split
as roughly 55% moomoo/returns and 45% Qoder; the detailed weights above are used for prioritisation.

**Non-goals**
- Real-money trading, margin, penny stocks, HFT.
- A promise of a fixed return or "standardized returns" in the financial sense.
- Multi-leg options, futures, crypto, non-US markets.
- Copy-trading automation. The moomoo leaderboard Copy button is app-only, has no MCP/OpenAPI feed, and is
  selection-biased and unauditable; it is not part of the strategy (`docs/SOURCES.md` §7).
- Tax, accounting or personalised advice.

## 4. Users and personas

| Persona | What they need | What success looks like |
|---|---|---|
| **Owner/trader (Karthik)** | A desk that runs daily, a clear risk state, an easy account switch, and the ability to stop it instantly | One dashboard, one journal, one command to stop; no surprises |
| **Judge** | Evidence of strategy, risk discipline, Qoder usage and reuse | Can trace any order and ask the Analyst a question |
| **Layman reuser** | A simple path from clone to paper trading | Follows `QUICKSTART.md`, edits one config, sees a plan and a dashboard |
| **Agent developer** | Clear interfaces, tests and a safe change protocol | `pytest` is green; a new feature has an ID, an interface and an acceptance test |

## 5. User stories

1. **Account switch.** As the owner, I can bind the contest account tomorrow with one command, and the
   practice experiments are archived rather than mixed into the contest journal.
2. **Daily operation.** As the owner, I can see the plan, the risk verdict, the orders, the fills and the
   risk mode without reading logs.
3. **Risk control.** As the Risk Officer, I can veto any order and force a kill; I cannot add risk.
4. **Traceability.** As a judge, I can follow an order from the catalyst idea and score through the risk
   approval to the fill and the daily report.
5. **Analyst.** As the owner or judge, I can ask "why did you buy X?" or "what is the open risk?" and get
   a cited, read-only answer.
6. **Reuse.** As a layman, I can copy the repo, edit `config/active.yaml`, connect my paper account, run a
   dry run, and start the schedule.

## 6. Scope and releases

**P0 (contest-critical, must ship)**
- Account binding and switch (FR-01).
- MCP ingest and freshness guard (FR-02, FR-03).
- Core plan and catalyst scoring (FR-04, FR-05).
- Independent risk check and hourly guard kill (FR-06, FR-08).
- Executor-only paper orders (FR-07).
- Journal, daily report, `status.json`, dashboard (FR-09, FR-11).
- Read-only Analyst (FR-10).
- Stop/resume (FR-12).
- Permissions and secrets (FR-14).

**P1 (reuse and evidence)**
- `QUICKSTART.md`, porting guide, spec kit (FR-13).
- Backtest/gate evidence, decision log, final report and deck.
- Cost/observability (FR-15).

**P2 (only if time and evidence support it)**
- Options and shorts as live experiments (already flagged experimental).
- A second broker/data adapter.
- Richer analytics (factor attribution, per-setup R distributions).

## 7. Functional requirements

Status: **built** = code exists and tests pass; **in progress** = being wired for the contest; **spec
ready** = designed, not deployed; **ongoing** = a continuous deliverable.

| # | Requirement | How Ballast meets it | Status |
|---|---|---|---|
| R1 | Trade every session | Rule-based core plus up to four catalyst runs a day; a kill is still a risk decision, not a missing order | built |
| R2 | Risk-adjusted core | Owner limits (D21): 6 positions max, 25% single-position ceiling, 3 stock + 2 ETF dip slots at 15%, rotation when full, idle money in cash | built |
| R3 | Enter only at score >= 70 | `ballast ideas` scores reward:risk, trend, catalyst, liquidity and stop sanity; only >= 70 becomes a ticket (55-69 only with an owner override and a note) | built |
| R4 | Intraday, pre/post, <= 2-day holds | Catalyst `horizon`: intraday (no new entries after 15:10; 12:10 on 27 Nov) or swing (<= 2 sessions); pre/post sessions flagged | built |
| R5 | Long/short; stocks, ETFs, leveraged ETFs, options | Shorts on liquid large caps; leveraged ETFs only through a scored catalyst at 2.5:1 or better, 10% per trade; single-leg options at 2.5:1, 1% premium | built; options/shorts experimental |
| R6 | Independent risk control | Risk Officer can only shrink/veto; kills -2%/-3%/-6%; only Executor places orders | built |
| R7 | Owner monitoring | Dashboard fed by `reports/status.json`, auto-refresh 10-15 min, manual refresh, freshness banner | built (`ballast dashboard`); public mirror needs the token + Pages |
| R8 | Q&A agent | Ballast Analyst in Qoder Forward mode with A2A, read-only, cites status/journal/PRD | built (`scripts/qoder_forward.py`, tested); create on launch night |
| R9 | Visible Qoder usage | 3 workers + 1 orchestrator, 5 skills, 14 deployments, multi-agent delegation, vault, Forward Analyst, IDE iteration | spec ready; deploy on 17 Nov |
| R10 | Deliverables | This PRD, `SKILLS.md`, `docs/SPEC.md`, decision log, journals, daily reports, final deck | ongoing |
| R11 | One-switch account | `bind-account` writes the binding, archives the old journal, freezes the contest start | built |
| R12 | Reusable | One config file, `QUICKSTART.md`, `docs/PORTING.md`, spec kit, tests | in progress |
| R13 | Paper-only permissions | Deny by default; live and crypto order tools disabled everywhere; Executor-only paper orders | built; all 104 tools configured and tested |
| R14 | Stop/resume | `ballast stop` writes `STOP`; next plan is kill mode; `resume` clears it | built |
| R15 | Cost visibility | Deployment usage and credit total recorded by the Orchestrator; target <= 1,350 | in progress |

Detailed acceptance criteria and data contracts are in `docs/SPEC.md` §3-§5.

## 8. Strategy and risk summary

**Core (D21).** The hard limits are the owner's: at most 6 open positions, no position above 25% of
equity, at most 3 single-stock slots, and idle money in cash (no SGOV parking sleeve). The rule-based
core fills up to 3 stock slots and 2 plain-ETF slots at 15% each: RSI(2) < 10 while the close is above
the 200-day average and SPY is above its 200-day average; exit above the 5-day average, after 5
sessions, or on a 3-ATR(10) stop. When the book is full, the plan first takes profit on a winner up 6%+
and otherwise cuts a loser down 3%+ that is running toward its stop. A +10% SPY overlay holds into
25 Nov. Leveraged ETFs are never a core slot; they are only a scored catalyst.

**Catalyst.** The Strategist finds news, theme and opening-range ideas. `ballast ideas` scores each
0-100 (reward:risk 40, trend 20, catalyst 20, liquidity 10, stop sanity 10). Only >= 70 trades; an
owner override in `state/override.json` can accept 55-69 with a note. Reward:risk floor 2.0 (2.5 for
leveraged ETFs and options). Risk 0.5% of equity per trade, 2% open risk, 30% catalyst gross, 2 open,
4 new/day, <= 2 swing sessions. Single-leg options use at most 1% of equity as premium; shorts are
allowed on liquid large caps. If it is 10:00-14:00 ET and no idea has scored 70, `guard` writes
`state/attention.json` and the dashboard raises ACTION REQUIRED instead of the desk silently sitting out.

**Risk.** Soft at -2% (half risk, no new entries), daily kill at -3%, drawdown kill at -6% with a
1-session cool-off; kill mode sells every risk position and holds cash. 40 orders/day, 3% price band,
no margin. The Risk Officer can only shrink or veto.

**Execution.** Marketable LIMIT orders at last +/- 5 bps, sells before buys, one re-price, every order
tagged with the ticket id. Paper orders have no STOP; the hourly Risk Officer `guard` is the stop.

**Backtest (compliant geometry, 10 years, 2,245 step-1 simulated 8-session contests)**
Desk-vs-SPY claims use this same 2,245-window basis. The 502-window step-5 contest sample of the same run gives 45.8% positive and p05 -2.6%; it is used only for the desk's own return distribution. Full JSON: `reports/backtest/gate_active.json`.

| Metric | Result |
|---|---|
| Contests ending positive | 49% |
| Median contest return | 0.0% |
| 1-in-20 good contest | +2.9% |
| 1-in-20 bad contest | -2.8% |
| Drawdown kill hit in an 8-session window | 12% |
| Same window, SPY benchmark: positive / p05 | 63% / -4.6% |
| CAGR | 4.1% |
| Sharpe | 0.45 |
| Max drawdown | -18.7% |
| Average gross exposure | 42% |

For comparison, the old core (10 x 8% + 31% of 3x and ETF slots) scored Sharpe 0.71, but it held 10+
positions and a 70% SGOV sleeve, so it breaks the owner's limits. We trade the compliant geometry and
report the lower numbers honestly.

The gate fails the old Sharpe > 1 and bad-case drawdown > -1.5% criteria; that is the accepted cost of
the owner's higher-return Active choice. The catalyst sleeve has no historical intraday backtest; it is
judged live by hit rate and average R. The stock list is today's names, so the stock backtest has
survivorship bias. Paper results do not predict live results.

## 9. User experience

**Dashboard (owner and judges)**
- One page: equity, contest return, day P&L, drawdown, risk mode, cash, positions, today's orders and
  fills, agent heartbeat, limits, and a "data as of" freshness banner.
- Auto-refresh every 10-15 minutes; manual refresh; no login for the public paper view.
- Red banner if data is stale, the account binding is missing, or `STOP` is on.

**Analyst (owner and judges)**
- Read-only Q&A in Qoder Forward mode with A2A.
- Answers with citations to `reports/status.json`, the journal, the PRD or the decision log.
- Refuses to place, modify or cancel orders; refuses to reveal secrets or account credentials.

**Owner controls**
- Bind/switch account; ingest a fresh MCP snapshot; stop/resume; dry run; edit one config file.
- Daily report and final summary in Markdown; deck material at the end.

**Layman onboarding**
- `QUICKSTART.md` has the shortest path: install, seed, configure, backtest, bind, dry run, start.
- Every command prints JSON; every failure says what to do next.

## 10. Non-functional requirements

- **Safety:** paper only; no margin; deny-by-default permissions; no secret in a prompt, log or file.
- **Reliability:** a failed data or order step stops the chain; no blind retry; atomic state writes.
- **Auditability:** every order maps to an idea/score/risk verdict/fill; journals are append-only.
- **Freshness:** a plan needs a current-session benchmark bar; stale data is a hard error.
- **Cost:** target <= 1,350 credits; cheap models for one-command agents.
- **Portability:** no hardcoded account id; no Yahoo dependency in the cloud; one config file.
- **Explainability:** every position has a thesis and an invalidation; every catalyst ticket has a score
  breakdown and sources.
- **Privacy:** account numbers and raw payloads stay out of git; the public dashboard exposes only what
  the owner chooses.

## 11. Constraints and dependencies

- Qoder Cloud Agents and Forward APIs are beta; interfaces may change.
- moomoo MCP: paper orders are LIMIT/MARKET only; no STOP; placement is not idempotent; ~100 req/min
  shared-IP rate limit; quote snapshots may need a subscription the MCP does not expose.
- The Qoder cloud sandbox cannot reach Yahoo; live planning uses MCP + the shipped seed.
- The contest account arrives 17 Nov; until then the practice account is for experiments only.
- Credits: Pro plan, 1,500 credits, target <= 1,350.
- GitHub: fine-grained token to `Mr-VK/Ballast`, Contents RW + Metadata R, stored in the password manager.
- Calendar: 26 Nov closed; 27 Nov half day (13:00 ET close).

## 12. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| 8 sessions is mostly luck | Raw return may be noisy | Report risk-adjusted metrics; keep the process and limits disciplined; do not chase |
| Catalyst sleeve untested | Live losses | 0.5% risk/trade, 2% open risk, 30% gross, drop a setup after 5 losing trades |
| Options/shorts rejected by the broker | Missed trades | Treat as experiments; fall back to stocks/ETFs; log the rejection |
| Costs erase the dip edge | Lower return | Limit orders, large/mid caps, 40 orders/day, no unnecessary trading |
| Survivorship bias | Optimistic backtest | Disclose it; prefer liquid, well-known names; judge live results |
| Stale or missing data | Bad orders | Hard stale-data guard; `account-check` before every trading step |
| Account switch error | Mixed journals or wrong account | `bind-account` archives and resets; `account-check --require-contest`; no hardcoded id |
| Credits overrun | Desk stops | Cheap models, hourly (not half-hourly) guard, <= 1,350 target, monitor usage |
| API/permission change | Broken run | Deny-by-default allowlist, tests, dry run, documented fallback |
| Dashboard hosting | No public view | Qoder Sites/GitHub Pages with a public `BallastStatus` repo; private fallback |
| Key-person risk | No operator | `SKILLS.md`, `QUICKSTART.md`, spec kit, tests, runbooks |
| Secret leak | Account risk | Fine-grained token, password manager, `.gitignore`, no secrets in prompts/logs |

## 13. Timeline and milestones

| Date | Milestone |
|---|---|
| 16 Nov | Build baseline, account/ingest CLI, risk fixes, docs (`SKILLS.md`, SPEC, PRD, HANDOFF), tests green |
| 17 Nov | Bind contest account, MCP discovery, seed/data refresh, dry run, first live paper session |
| 17-27 Nov | Run the daily loop; daily report, hit rate/average R, tune skills not limits; 26 Nov closed, 27 Nov half day |
| 28-30 Nov | Final report, post-mortem, deck, submission by 30 Nov 23:59 SGT |
| 8 Dec | Finals |

## 14. Decisions and open questions

The canonical decision table is `SKILLS.md` §4; the history is `docs/DECISIONS.md`.

| ID | Decision | Status |
|---|---|---|
| D02 | MCP only; no OpenD | Approved |
| D03 | Active profile: stock dip 10 x 8% + 15% 3x slot | Superseded by D21 |
| D04 | Kills -2% / -3% / -6%; 40 orders/day | Approved |
| D05 | Catalyst score >= 70 and the 0.5%/2%/30% risk stack | Approved |
| D06 | Flat-by 15:10 / 12:10 | Build default; owner confirm |
| D07 | Total gross 98% + 5% cash floor | Build default; owner confirm |
| D08 | Account binding, archive on switch | Approved |
| D10 | Dashboard + read-only Analyst in Qoder | Approved in principle; hosting open |
| D14 | Credits <= 1,350 | Open |
| D15 | Contest account details | Pending 17 Nov |
| D18 | 3 workers + 1 orchestrator (Strategist, Risk Officer, Executor + Orchestrator); 5 skills, 14 deployments | Approved 17 Nov |
| D19 | No copy-trading automation; leaderboard copy is app-only and unauditable | Approved 17 Nov |
| D21 | Owner limits: 6 positions max, 25% single-position ceiling, stock/ETF balance, 2:1 (2.5:1 leveraged) reward:risk, 70 confidence with a recorded owner override for 55-69, slot rotation when full, idle money in cash | Approved 17 Nov |

## 15. Out of scope

Real-money trading, margin, penny stocks, HFT, multi-leg options, futures, crypto, non-US markets, tax
and accounting, personalised investment advice, and any guarantee of return.

## 16. Disclaimer

Ballast is a contest and educational project. It trades a **paper** account. Backtests and paper results
are not indicative of live results. Nothing in this repository or its reports is investment advice. The
owner is responsible for complying with the contest rules and with moomoo's terms.

## 17. Appendix: links

- `SKILLS.md`: shared memory and decisions.
- `docs/SPEC.md`: build contract, interfaces, acceptance.
- `docs/RUNBOOK.md`: the operating calendar and the exceptions log.
- `state/journal/notes.jsonl`: the chronological owner inbox — every instruction and desk note, timestamped.
- `docs/DECISIONS.md`: dated decision history.
- `QUICKSTART.md`: layman path from clone to paper trading.
- `docs/AGENTS.md`: agent roster, tools, schedule.
- `docs/SOURCES.md`: news, sentiment, fundamentals, backtest/simulation sources; copy-trading assessment.
- `docs/PORTING.md`: Qoder API mapping.
- `docs/RESEARCH.md`: strategy research and backtest method.
- `config/active.yaml`: live limits.
