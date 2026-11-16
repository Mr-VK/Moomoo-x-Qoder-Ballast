# Launch-night checklist (16-17 Nov 2026)

Goal: the desk runs unattended from Tue 17 Nov, 08:45 ET (21:45 SGT), without spending credits on experiments.
Creating environments, skills, agents and deployments costs nothing; only sessions (runs) use credits.

## Credit budget (estimates; the docs give ~1-3 credits for a simple Q&A and ~20-50 for multi-turn tool work)

| Run | Per run | Runs | Total |
|---|---|---|---|
| Pre-market chain (data refresh + full chain) | 15-40 | 8 | 120-320 |
| Open and midday chains | 10-30 | 15 | 150-450 |
| Guard (cheap; no kill) | 1-3 | 45 | 45-135 |
| Closing chain (full chain) | 20-50 | 8 | 160-400 |
| Report (standard) | 8-20 | 8 | 64-160 |
| Discovery + 1 dry run + 1 kill drill | 30-70 | once | 30-70 |
| Final report | 15-30 | once | 15-30 |
| **Contest total** | | | **~580-1,565** |

- Target **<= 1,350 credits** on the Pro plan (1,500 + bonus). The intraday runs roughly doubled the estimate,
  so there is less room than before. If usage runs high, cut the guard to every two hours, then drop the midday run.
  **Do not run it on the 300-credit trial:** it would run out by about day 3, and a run that runs out of credits
  stops mid-task.
- Sandbox time is billed per second while a session runs. The Executor's 10-minute wait for fills is the
  longest stretch (docs: sandbox time is typically 5-10% of a session's credits).
- Each session reports `usage.total_credits`. After day 1, check the real numbers
  (`GET /sessions?limit=20`, or the console), and if they're running high, cut the guard to every two hours first,
  then drop the midday run.

## Before kickoff (no credits)
- [ ] Repo up to date (`git pull`), `python -m pytest -q` green.
- [ ] `seed/bars.tar.gz` present; `python -m ballast seed-bars` and `python -m ballast check-data` agree.
- [ ] `python scripts/qoder_deploy.py` (dry run) and read the requests.
- [ ] Fine-grained GitHub token for Mr-VK/Ballast only: Contents read/write, Metadata read. Keep it in your
      password manager, never in the repo.

## At kickoff: ask first (`docs/KICKOFF_QUESTIONS.md` 13-18)
The two blockers: **do contest credits work for Cloud Agents in personal mode** (the docs say Cloud Agents
uses Teams add-on credits), and **does the moomoo MCP serve quotes and the competition account** to contest
entrants.

## Launch (on the account with the contest credits)
1. **Token.** Qoder console -> Settings -> Personal access tokens. Set `QODER_PAT` in your terminal only.
2. **Models.** `curl -s -H "Authorization: Bearer $QODER_PAT" https://api.qoder.com/api/v1/cloud/models | jq '.data[] | {id, price_factor}'`.
   Put a low-price id under `models.cheap` and a mid one under `models.standard` in `qoder/desk.yaml`, then commit.
3. **Vault + moomoo OAuth.**
   - Create a vault: `POST /vaults {"display_name": "ballast"}` (or use the console).
   - Then `POST /oauth/start {"vault_id": "...", "mcp_server_url": "https://mcp.moomoo.com/mcp"}`, open the
     `authorization_url`, log in to moomoo and grant `quote:read`, `trade:read` and `trade:write` (not
     `quote:write`).
   - If it returns 400 (no dynamic registration), use the console's MCP OAuth credential flow, or ask moomoo
     for a client id.
   - Check the credential: `POST /vaults/{id}/credentials/{cred}/mcp_oauth_validate` should give `"status": "valid"`.
   - Set `QODER_VAULT_IDS`.
4. **Deploy.** `export QODER_GITHUB_TOKEN=...`, then run `python scripts/qoder_deploy.py --apply`. This creates
   the environment, 5 skills, 4 agents and 14 deployments, and writes the ids to `qoder/deployed.json`
   (gitignored local state; re-runs reuse it instead of duplicating resources).
5. **Permissions check.** In the console, open each agent's moomoo tools. Only `ballast-executor` should show
   `sim_trade_input_order` / `modify` / `cancel` as allowed, and the `trading_order_*` tools should be disabled
   everywhere. **Take a screenshot for the deck.**
6. **Discovery** (about 3-5 credits). Run `ballast-discovery` (Run button) as the Strategist. It should identify
   the market-100 paper account and say which quote tools work; the owner then binds it with `bind-account`. Check
   `python -m ballast account-check` and the note. The cloud uses MCP + the seed, not Yahoo; if a data tool is
   blocked, record it in `docs/DECISIONS.md`.
7. **Dry run** (about 15-40 credits). Run `ballast-desk-dryrun` with the market open, ideally Mon 16 Nov
   15:20 ET (04:20 SGT Tue). If the market is closed, the chain stops at session-info, which still tests setup,
   the clone and the delegation. Expect a snapshot, a plan with a thesis, a risk verdict and "would place ..."
   lines, but no orders. Read the session's events in the console.
8. **Kill drill** (optional, about 10-20 credits; good demo material). Run `python -m ballast stop` and push,
   run `ballast-kill-now` with the account flat (nothing to sell), then run `python -m ballast resume` and push.
   Keep the session log.
9. **Go.** The schedules are already active and first fire on Tue 17 Nov at 08:45 ET (21:45 SGT). Look at the first
   pre-market run, then check the dashboard once a day (`docs/RUNBOOK.md`).

## If something breaks
- Pause everything: `python scripts/qoder_deploy.py --apply --pause` (`--unpause` to resume).
- Flatten now: `python -m ballast stop`, push, then run `ballast-kill-now`.
- Expired OAuth (the `vault_credential.refresh_failed` event, or tool errors): run step 3 again on the same
  vault. That returns 409 while the old credential is active, so archive the old credential first.
- Changed a skill or prompt: `python scripts/qoder_deploy.py --apply --update` (new skill versions; agents
  follow the latest version).
- After 27 Nov: run `ballast-final`, then `python scripts/qoder_deploy.py --apply --archive`.

## After the desk is live (in Qoder)
The dashboard is generated by the Orchestrator (`python -m ballast dashboard`); the public mirror needs the
`STATUS_MIRROR_TOKEN` secret and Pages enabled once on `Mr-VK/BallastStatus`. Create the read-only Analyst with
`python scripts/qoder_forward.py` (dry run first, then `--apply --test`), following `docs/QODER_BUILD.md` §2.
