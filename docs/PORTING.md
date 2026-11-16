# Porting Ballast to Qoder Cloud Agents

Step-by-step launch with credit estimates: `docs/LAUNCH.md`. Which agent does what: `docs/AGENTS.md`.
This page is the reference for how the repo maps onto the Qoder API (Managed mode, beta; docs read 15 Nov 2026).

## Pieces
| Qoder object | Ballast | Created by |
|---|---|---|
| Environment (`POST /environments`) | `ballast`: cloud container, pip packages from `requirements.txt`, git identity in `setup_script`; daily bars come from the seed/MCP, not Yahoo | deploy script |
| Skills (`POST /skills`, multipart zip, one top folder = `name`) | `qoder/skills/ballast-{desk,risk,moomoo,report,catalyst}` | deploy script |
| Agents (`POST /agents`) | 4 agents: 3 workers (Strategist, Risk Officer, Executor) + 1 orchestrator that is the only coordinator. `tools` (built-ins + `mcp_toolset` with per-tool `configs`), `mcp_servers`, `skills`, `multiagent` | deploy script |
| Vault + `mcp_oauth` credential | moomoo OAuth for `https://mcp.moomoo.com/mcp` (matched by URL) | owner, via `/oauth/start` |
| Deployment resources | `github_repository` Mr-VK/Ballast mounted at `/data/workspace/ballast`, with a fine-grained token (wired as `GH_TOKEN`) | deploy script |
| Deployments (`POST /deployments`) | 9 scheduled (5-field, `timezone: America/New_York`) + 5 manual = 14; prompt = `initial_events` | deploy script |

## Key API facts we rely on
- **MCP only:** market data, account data and paper orders go through the moomoo MCP. No OpenD, no live order
  tools, no Yahoo dependency inside the cloud sandbox.
- Base URL `https://api.qoder.com/api/v1/cloud`, `Authorization: Bearer <PAT>`. Updates are POST, and agents
  need the current `version` (409 if it's stale). If you send `tools` / `skills` / `multiagent`, that array is
  replaced, not merged.
- MCP permission `configs[].name` is the raw MCP tool name (`sim_trade_input_order`, no prefix). An
  `always_ask` policy pauses a session until someone answers, with no timeout. So unattended agents use only
  `always_allow` or disabled tools.
- Agents have no environment field: `environment_id`, `vault_ids`, `resources` and `environment_variables` (a
  `KEY=VALUE;` string) are set on the deployment.
- Every run of a deployment is a new session with the same `initial_events`. A manual `/run` can't take
  input, which is why the dry run, the kill and discovery are separate deployments.
- Multi-agent: `multiagent: {"type": "coordinator", "agents": [{"type": "agent", "id": ..., "version": "latest"}]}`.
  The coordinator also needs the built-in toolset. Children share the sandbox and the vaults, and run one level
  deep only.
- Outputs: the agents commit `state/` and `reports/` to git. The Orchestrator also calls `DeliverArtifacts`, so
  the dashboard is downloadable from the session (Files API).
- Credits: model tokens times the model's `price_factor`, plus sandbox seconds while running. Each session
  shows `usage.total_credits`.

## Iterating during the contest
- Code or config: edit, `python -m pytest -q`, log in `docs/DECISIONS.md`, push. The next run picks it up
  (each session clones fresh).
- Skills or prompts: edit `qoder/skills/*` or `qoder/desk.yaml`, then
  `python scripts/qoder_deploy.py --apply --update`.
- Stop trading: `python -m ballast stop` and push (kill mode on the next run), or
  `python scripts/qoder_deploy.py --apply --pause`.
