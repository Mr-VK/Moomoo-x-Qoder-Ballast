# Handoff

_Last updated: 16 Nov 2026, night SGT (after the kickoff)._

## State
- Product spec: `docs/PRD.md`. Contest profile: `config/active.yaml` (`BALLAST_CONFIG`), owner's "Active" choice:
  stock dip-buy 10 x 8% + one 3x ETF slot at 15%, SGOV, 30% cash, kills -2% / -3% / -6%.
  Fallbacks: `config/contest.yaml` (3%), `config/conservative.yaml` (2%). Growth profile: shadow only.
- Catalyst sleeve: `ballast/catalyst.py` + skill `qoder/skills/ballast-catalyst`. Strategist writes
  `state/ideas.json`, `ballast ideas` scores 0-100 (70+ trades), `risk-check` sizes and checks, Guardian `guard`
  writes exit tickets (stop, target, flat-by, 2-session max), `book-set-tp` records resting take-profits.
- Gate for Active: CAGR 6.0%, 66% of contests positive, median +0.13%, bad case -3.06%; fails 2 of the old
  criteria (logged in DECISIONS). Method: RESEARCH step 4. The 3x ETF history is synthetic before inception.
- Qoder: `qoder/desk.yaml` (7 agents, 10 scheduled + 5 manual deployments), `scripts/qoder_deploy.py`.
  Schedule and agent map: `docs/AGENTS.md`. Launch and credits (~600-1,650): `docs/LAUNCH.md`.
- **Built in Qoder, not here (owner's rule):** monitoring dashboard and Ballast Analyst (Forward mode, A2A).
  Brief: `docs/QODER_BUILD.md`. The engine writes their data feed, `reports/status.json`, after every command.
- 25 tests pass. Data is not in git (`./scripts/backtest_local.sh`; synthetic 3x bars via
  `research/make_synthetic_leveraged.py`).

## Next
1. Launch per `docs/LAUNCH.md` (models, vault + moomoo OAuth, `qoder_deploy.py --apply`, discovery, dry run).
   First run Tue 17 Nov 08:05 ET (21:05 SGT); pre-market chain 08:45 ET.
2. Owner builds the dashboard and the Analyst in Qoder from `docs/QODER_BUILD.md` §1-2.
3. Daily: catalyst hit rate and average R per setup; tune skills, not risk limits; log changes.

## Watch out
- `report.write_status` writes to the repo's `reports/` even when `BALLAST_STATE` points elsewhere (tests).
- Credits: Guardian runs 90 times; if costs run high, cut it to :45 only, then drop midday.
- Catalyst sleeve is untested on history; shorts and options may be rejected by the paper account.
- Costs: at 10 bps per side the dip-buy edge over T-bills disappears. Limit orders, large/mid caps only.
