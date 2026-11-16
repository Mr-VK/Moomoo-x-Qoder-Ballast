# Build in Qoder: tasks for the Qoder IDE / QCA assistant

This file is the brief for work that must be **built inside Qoder**, so that the judges can see Qoder usage.
Open the repo in the Qoder IDE (or give this file to the QCA assistant) and build each section in order.
Commit the results to the repo. Keep each session's log for the deck.

Context to load first: `docs/PRD.md`, `docs/AGENTS.md`, `qoder/desk.yaml`, `config/active.yaml`.

## 0. Deploy the trading desk (Cloud Agents, Managed mode)
- Follow `docs/LAUNCH.md`. `python scripts/qoder_deploy.py` prints every API request (a dry run). Add
  `--apply` to create them.
- This creates 4 agents (3 workers + 1 orchestrator), 5 skills, 9 scheduled and 5 manual deployments.
- Ask QCA to check each agent's moomoo tool permissions in the console. Only `ballast-executor` may call
  `sim_trade_input_order`, `sim_trade_modify_order` and `sim_trade_cancel_order`. Take a screenshot for the deck.

## 1. Monitoring dashboard (owner's requirement: refresh button plus auto refresh every 10-15 minutes)

**Data.** `reports/status.json` in the repo. The agents rewrite it after every step (`ballast/report.py:write_status`)
and push it. These are its fields:

| Field | What it holds |
|---|---|
| `as_of` | Time of the snapshot |
| `profile` | Strategy profile in use |
| `equity`, `cash`, `start_equity` | Account values |
| `contest_return`, `day_pnl` | Returns as fractions |
| `mode` | `normal`, `soft`, `kill_day` or `kill_dd` |
| `peak_equity`, `drawdown` | Peak equity and distance from it |
| `stop_file` | Whether the manual STOP is set |
| `positions[]` | `symbol`, `qty`, `price`, `value`, `weight`, `sleeve` (`ballast`, `stock_dip`, `lev_dip` or `catalyst`), `entry`, `stop`, `target`, `horizon`, `unrealized`, `reason` |
| `orders_today[]`, `fills_today[]` | Today's orders and fills |
| `ideas_today[]` | `symbol`, `side`, `score`, `decision`, `parts` |
| `notes_today[]` | `role`, `thesis`, `invalidation`, `verdict`, `why` |
| `agents` | Per role: `ts` and `what` (last activity) |
| `equity_curve[]` | `day`, `equity` |
| `limits` | `daily_soft_stop`, `daily_kill`, `drawdown_kill`, `catalyst_min_score` |

**Page.** A single self-contained HTML page, in order:
1. **Header:** the as-of time, a mode pill (green normal, amber soft, red kill or STOP), a **Refresh now** button,
   and an "auto refresh in N min" countdown. Auto refresh runs every 15 minutes.
2. **Tiles:** equity, contest return, today's P&L (with soft and kill lines), drawdown (with the kill line), cash,
   and catalyst money at risk to stops.
3. **Equity curve:** plotted against the starting equity.
4. **Agents panel:** last run per role, with a green dot if within 45 minutes and amber otherwise. This is how
   the owner sees whether the agents are working.
5. **Positions table:** sleeve chip, entry, stop, target and unrealized P&L.
6. **Ideas scored today:** a score bar with the 70 line marked, and the decision.
7. **Desk notes:** the strategist's thesis and invalidation, and the risk verdicts.
8. **Orders and fills today:** a time-ordered tape.

**Hosting.** The repo is private, so the page needs authenticated access to `status.json`. Options (pick one
in Qoder):
- **(a)** An Orchestrator-generated `reports/dashboard.html`, with the data inlined at each run and a
  **Refresh now** button plus a 15-minute auto refresh. This is implemented: `python -m ballast dashboard`
  rebuilds it from `reports/status.json`, and `eod` (and every command that writes status) refreshes it.
  Open it as a Qoder deliverable (`DeliverArtifacts`) or from the repo.
- **(b)** A small page that fetches the GitHub contents API with a read-only token that the owner pastes in once
  (kept in localStorage).
- **(c)** A separate public status repo that receives only `status.json`. This is implemented:
  `qoder/github/status-mirror.yml` (inactive until the git token has `workflow` scope; then copy it to
  `.github/workflows/`) publishes `status.json` + `dashboard.html` (as `index.html`) to
  `Mr-VK/BallastStatus` using the `STATUS_MIRROR_TOKEN` secret, and refuses files with account ids or secrets.
  Turn on GitHub Pages for that repo once; the same dashboard then fetches fresh `status.json` over HTTPS.

Keep both light and dark themes, and make it readable on a phone. The shipped page follows the OS theme,
has a theme toggle, and uses a responsive grid with horizontal scroll for wide tables.

**Done when:** the owner opens one link and sees numbers no older than 30 minutes during market hours.

## 2. Ballast Analyst (Forward mode, with A2A switched on)

**Requirement.** An agent that answers questions about screening, portfolio, strategy, risk, planning, sentiment
and fundamentals. It is read-only and cannot place orders.

**Implemented here:** `scripts/qoder_forward.py` (dry run by default). It creates the environment, template and
identity, saves ids to `qoder/analyst.json`, and `--test` asks one question on a 5-credit budget. The template has
no moomoo MCP server, no order tools, no Write/Edit, and six A2A skills; `tests/test_forward.py` proves it. Run it
on launch night after the PAT and read-only GitHub token are set.

**Forward API** (base `https://api.qoder.com/api/v1/forward`, `Authorization: Bearer <PAT>`). Steps:
1. Create an environment: `POST /environments`, with the same body as the Managed one (pip: pandas, numpy,
   pyyaml, yfinance).
2. Create a template: `POST /templates` with:
   - `name: "ballast-analyst"`, `model`, `environment_id`, `system` (below) and `max_tool_rounds: 30`.
   - `tools: [{"type": "agent_toolset_20260401", "enabled_tools": ["Bash","Read","Glob","Grep","WebSearch","WebFetch"]}]`.
   - `managed_tool_config: {"enabled_tools": ["schedule"]}`, which lets the owner create schedules from chat.
   - `github_repositories: {"ballast": {"url": "https://github.com/Mr-VK/Ballast", "authorization_token": "<read-only token>", "mount_path": "/data/workspace/ballast"}}`.
   - `environment_variables: {"BALLAST_CONFIG": "config/active.yaml"}`.
   - `a2a: {"enabled": true, "description": "...", "skills": [...]}`, using the six capabilities below.
3. Create an identity: `POST /identities {"external_id": "ballast-owner", "name": "Ballast owner"}`.
4. Chat: `POST /sessions {"identity_id", "template_id", "budget": {"type": "limit", "max_credit_cost": "5"}}`,
   then `POST /sessions/{id}/events` with a `user.message`. Read the `agent.message` events from
   `GET /sessions/{id}/events`.
5. The A2A agent card is at `/templates/{template_id}/a2a/agent-card.json?identity_id=...`.

**System prompt** (starting point; tune it in Qoder):
> You are the Ballast Analyst, the question desk of the Ballast trading agents. You never trade. First
> `cd /data/workspace/ballast && git pull -q`. Answer from these sources:
> - Portfolio: state/account.json, state/catalyst_book.json, reports/status.json, state/journal/equity.jsonl.
> - Plan: state/plan.json, state/journal/decisions.jsonl, notes.jsonl and ideas.jsonl.
> - Risk: state/state.json and config/active.yaml.
> - Strategy: docs/PRD.md, PLAN.md, RESEARCH.md and DECISIONS.md.
> - Screening: score an idea with the functions in ballast/catalyst.py, without writing to state/.
> - Sentiment and fundamentals: WebSearch, with sources cited.
>
> Answer with numbers and their source, and say when data is stale.

**A2A skills:**

| id | What it answers |
|---|---|
| portfolio | Positions, cash and P&L |
| strategy | Dip-buy core and catalyst sleeve, and why |
| risk | Mode, kills, limits and money at risk |
| screening | Score an idea 0-100 |
| planning | Today's plan, approvals and rejections |
| sentiment | News, macro and sector context, with sources |

**Done when:** "What is open right now and what is at risk?" gets a correct answer citing `reports/status.json`.

## 3. Iterate during the contest (in the Qoder IDE)
- **Daily, after the report:** review hit rate and average R per setup (`state/journal/ideas.jsonl` against
  fills). Tune the skills (`qoder/skills/*`), not the risk limits.
- **Log every change** in `docs/DECISIONS.md` with the reason.
- **Strategy changes:** re-run `python -m ballast --config config/active.yaml gate` and log the numbers.
- **Push skill changes:** `python scripts/qoder_deploy.py --apply --update`.

## 4. Deck (end of contest, in Qoder chat)
Generate the deck in Qoder chat from `docs/PRD.md`, `docs/DECK.md`, `reports/summary.json`, `docs/DECISIONS.md`
and the journals. It should cover:
- strategy
- risk against return
- position sizing
- the rules
- what changed and why
- what failed
