# Handoff

_Last updated: 17 Nov 2026, morning SGT. Owner: Karthik. Read `SKILLS.md` first._

This is the single coordination ledger for every Ballast agent and human thread. Owner messages are
logged in §1; current work is in §2; decisions waiting on the owner are in §3; the contest-account
cutover and daily runbooks are in §5-§6. If you are an agent, append a note in §7 when you finish.
Read this file and `docs/DECISIONS.md` before changing the desk. At the end of a session, log decisions
in `docs/DECISIONS.md` (newest first; add a new entry, do not edit history), update this file, run
`python -m pytest -q`, then commit and push. Re-test any strategy change with `python -m ballast gate`
and log the result. Never commit secrets, `.env`, or downloaded market data (`data/`).

## 1. Owner input log (newest first)

| Date | Owner input | Status |
|---|---|---|
| 19 Nov | "I had to close some trades manually for whatever glitches... update the dashboard alone with new data. Make note of the trades that took place in the account and learn from it and update the algo to fit that profitability trend. Check Anthropic, Palantir, Spacex trades... NO NEW TRADES until tomorrow (Friday 20th November). Tomorrow you can start trading from premarket and you have to come up with 3 trade suggestions for me to manually review and approve. I need the proposed entry price, reason and proposed exit price." | D35: day trades bank whole at +1R, profit lock 0.25R at +0.75R, `ipo_day1` playbook + fresh-IPO scoring, bars load for any fetched name. Tracker rebuilt on the broker's 19 Nov book (NVDA 120 as guided; ACN/XLF gone) and pushed. No trades placed after 12:43 ET; the three Friday suggestions are staged in §3 |
| 18 Nov | "Salesforce has turned green now. Watch carefully and close it before EOD at profit. Even a minor 50 to 100$ is okay. Watch Amazon with NVDA earnings and Anthropic IPO ... Watch NVDA for sure, whether its an option or a stock purchase, if we get the direction correct right before the earnings, we could get a pop or a crash ... Lets get some profits today though" | Live 13:37 ET: CRM **197.74, still 2.08 under the 199.82 buy** (it bounced +2.2% off the 193.41 low, not to green), so no sale; AMZN holds through 19 Nov via `hold_through` (D30); NVDA at 153.84 is **24.5% under its 200-day** so no long passes the gate and an oversold print is not a failed rally for a put; book is 6/6 so any NVDA trade needs a slot first |
| 18 Nov | "Tighten guided levels, Wait for CRM to rebound to 197+ and watch for crossing above our buy price and then we can cut. There are some chance of little rebound of 2%. So lets watch every position likewise, if it turns out positive and is running up, we can hold, otherwise we will cut the positions with minimal profit." | D29: breakeven-band exit coded (low-water mark, 0.1 ATR under, band up to +0.5 ATR); guided levels moved to AMZN 246.31/273.76 and SPY 723.59/760.59 and logged. CRM not sold: waiting for the rebound to the entry. DIA/XLY trim not executed (owner chose to watch) |
| 18 Nov | "We should maintain a good risk to reward ratio... but we may not exactly hit it all the time at 2:1 or 2.5:1. So we got to take profit when it matters. Its an 8.5 day competition and we are on day 1... A short on salesforce would have been worthwhile looking at 9% down now... Profitable returns are key no matter what. If we got to act fast, we got to do it. We should not do high frequency trading though... Design it to be a winner." Approved the four proposed fixes. | D28 built and tested: 1.0-ATR cushion above the 200-day on every new long, stop under the line, breakeven +0.5 / bank 50% +1.5 / trail 1.0 ATR, 2 new core entries per session and none after a cut, `us_large_beta` 35% bucket. 107 tests pass. Nothing traded; no orders placed |
| 17 Nov | "Start trading. Lets buy minimally of any one or two of the Mag7 stocks or palantir and SPY, QQQ. Pick any of these. Have a very minimal exposure 10 - 20% of the capital per position. Lets see how it goes. This can be a guided trade" | D24: placed **SPY 16 @ 742.50** (`3305679`) and **AMZN 46 @ 260.50** (`3305680`) as DAY limit buys for the open, ~12% each; stops 718.16/242.83 (1.5 ATR10), targets 784.77/292.24 (2R), 10-session limit, enforced by `guard` from `state/guided.json` |
| 17 Nov | "Have the Strategist surface NVDA as a pre-position idea for tonight's earnings so we can go with the override for that with an exception" | Staged before the 08:45 run: `state/watchlist_notes.json` directs a `2026-11-17-NVDA-preposition` idea (catalyst_momentum, swing); `state/override.json` is keyed to **NVDA** for one scoring run, so the first NVDA idea scoring 55-69 (never a hard reject) becomes a ticket; `override --idea-id` now accepts a ticker |
| 17 Nov | Two paper accounts now sit on the owner's moomoo login. The **old practice account belongs to Project Alpha: do not touch it.** The **new account is for the Qoder contest**, connected separately through the MCP. | Old account `1506464` added to `state/blocked_accounts.json`: `bind-account` refuses it and `account-check` fails while it is bound, so every trading step stops until the new account is bound (§5). The five 16 Nov practice trades (EMR, GM, ITT, XLY, SGOV exit) stay in Alpha's account; Ballast will not manage or close them |
| 17 Nov | "Please go ahead with the trades proposed above to exit SGOV and enter the others. Its approved" — explicit authorisation for the five-ticket paper set. | Executed 16 Nov 12:44 ET: SGOV 6,959 @ 100.571; EMR 921 @ 161.64; GM 1,765 @ 84.20; ITT 724 @ 207.62; XLY 1,261 @ 118.31. Fills journaled, account re-ingested, EOD written |
| 17 Nov | Massive key now in `~/AlphaTrading/.env`; asked which history tier it is on and whether the cloud agents are set up. | Probed: **Basic** (499 daily bars, ~2 years, delayed). Cloud agents not deployed: needs `QODER_PAT` + `QODER_GITHUB_TOKEN` |
| 17 Nov | Owner rules: max **4-6 open positions**; no position above **20-25% of equity**; balance **ETFs and stocks**; leveraged ETFs/options only when the reward:risk permits; when the book is full, exit a winning trade (option 1) or a loser running toward its stop (option 2) before opening another; **70% confidence** minimum per trade, and if nothing traded in the first 30 minutes the desk must flag it for a **manual override**; reward:risk at least **2:1 to 3:1**. Owner called the 70% SGOV sleeve a blunder: it was our own config choice and it is now removed. | Implemented as D21: `config/active.yaml`, `plan` rotation, `risk-check` ceilings, `catalyst` score/R:R gates, `override`/`attention`; skills and docs realigned |
| 17 Nov | Polygon, Massive and Finnhub keys are available for quotes if needed; owner prefers terminal commands for keys and setup. Later: use the keys already in `~/AlphaTrading/.env` | Polygon + Finnhub probed OK on 17 Nov (Polygon ~2y daily, 15-min delayed; Finnhub live quote + news); no Massive key present; §4.1 |
| 16 Nov | "Keep a skills.md to handle all the memory and decisions, write a spec kit for the project, create a proper PRD and update it as we take decisions that impact it. Use handoff if and where necessary to coordinate between agents and threads, so we have all information from me flowing in from one place and are not missed. Don't over complicate it much. The idea is to get a credible and meaningful risk adjusted return for the contest, but what we are building must be reusable in a plug and play fashion and should be easier for a layman to understand and replicate/simply copy it and start using to make good, standardized returns." | Done in `SKILLS.md`, `docs/SPEC.md`, `docs/PRD.md`, this file, `QUICKSTART.md`; build continues |
| 16 Nov | "We will have to use MCP and not openD. The paper trading account that you see is different. We can use that to experiment. The actual account will be made available tomorrow and then I will share the account details with you to configure it for the contest. Build the entire thing for the contest, only switching the moomoo account would be required then." | MCP-only path built; account binding built; contest account pending |
| 16 Nov | "As part of the Moomoo x Qoder contest, I have drafted the PRD and how Qoder agents could be put to use ... make full and proper use of [the Skills, MCP and Open API] ... do your full first draft plan, which I review and approve before we proceed to build it entirely." | Plan reviewed; build in progress |

Security and contest constraints that remain in force:
- GitHub token is fine-grained to `Mr-VK/Ballast` (Contents RW, Metadata R) and stays in the password
  manager. Never commit secrets, `.env`, `data/` or `raw/`.
- The moomoo OAuth grant skips `quote:write`.
- Live `trading_order_*` and crypto order tools are disabled for every agent; paper only.
- Only the Executor may place orders; the Risk Officer writes kill/exit tickets and the Orchestrator hands them over.
- Never load live account credentials into an agent.
- No margin, no penny stocks, no HFT.

## 2. State

**Done**
- `SKILLS.md`: shared memory, non-negotiables, decision table, read order, agent rules.
- `docs/SPEC.md`: spec kit with requirements, data contracts, acceptance, reuse and change protocol.
- `docs/PRD.md` v3: proper PRD with personas, judging map, requirements, risks, timeline, disclaimer.
- `QUICKSTART.md`: layman path from clone to paper trading.
- Account abstraction: `bind-account`, `ingest-account`, `ingest-snapshot`, `ingest-bars`,
  `ingest-calendar`, `account-check`, `account`, `seed-bars` CLI commands.
- Risk: combined gross ceiling, cash reserve, flat-by enforcement, kill mode sells every risk position and
  holds cash (no SGOV buys).
- Owner limits (D21): 6 positions total, 25% single-position ceiling, 3 stock + 2 ETF core slots at 15%,
  rotation out of a winner 6%+ or a loser 3%+ when the book is full, catalyst score 70 (override 55-69),
  reward:risk 2.0 (2.5 leveraged/options), attention flag when nothing scores 70 in the first hours.
- Holding period (D26, owner): a loser is cut at the next session; winners may run to 5 sessions;
  anything else leaves at 2. Applies to dip sleeves, guided, catalyst swings and long options.
- Options (D27, owner): long premium only through catalyst ideas, 5-9 DTE, 1% of equity premium per trade
  (1.5% at score 90+), 2 option positions and 2% of equity in premium at most, -40%/+60% exits (D31);
  `ballast put-scan` lists failed rallies for the `failed_rally_put` playbook; short premium unsupported.
- Protection (D28, owner): every new long needs 1.0 ATR of cushion above its 200-day and a stop at
  `max(entry - stop_atr*ATR, sma200 - 0.25*ATR)`; every long ladder is breakeven +0.5 ATR / bank 50% +1.5 ATR
  / trail 1.0 ATR; at most 2 new core entries per session and none on a cut session; `us_large_beta` capped
  at 35% of equity including guided/catalyst stock exposure. Replayed on 16 Nov bars this blocks CRM, SPY
  and DIA and keeps AMZN, XLY and DE.
- Config: Active profile is the default; 15:10/12:10 flat-by; 98% total gross; 5% cash floor; idle money
  in cash (`use_ballast: false`); 40 orders/day; 3% price band.
- Docs aligned to the Active profile: README, PRD v3, SPEC, QUICKSTART, LAUNCH, PORTING, AGENTS,
  JUDGING; PLAN keeps its 15 Nov banner and is history.
- Skills v3: desk, risk, moomoo, report, catalyst match the owner limits, account binding and MCP-first data.
- Desk: 3 workers (Strategist, Risk Officer, Executor) + 1 orchestrator; 5 skills, 14 deployments. The
  hourly guard replaces the old 3x Guardian; no separate morning data run. `docs/AGENTS.md` is the roster.
- Sources: `docs/SOURCES.md` maps every news, sentiment, fundamentals, backtest and simulation source with
  its trust tier. Copy trading is a non-goal: the MCP has no leaderboard or copy endpoint.
- Permissions: `qoder/moomoo_tools.txt` lists all 104 servers tools; the deploy script now requires it and
  configures every tool as allow or deny. Tests prove only the Executor allows the three paper order tools
  and nobody allows live/crypto order tools.
- Dashboard: `python -m ballast dashboard` (and every status write) builds a self-contained
  `reports/dashboard.html` with inlined data, freshness banner, agent dots, mode pill, refresh button,
  15-minute refresh, light/dark and phone layout. `tests/test_report.py` covers it.
- Status mirror: `qoder/github/status-mirror.yml` publishes only `status.json` + `dashboard.html`
  to `Mr-VK/BallastStatus` and refuses account ids/secrets. Needs the `STATUS_MIRROR_TOKEN` secret,
  Pages enabled once, and a git token with `workflow` scope before the file is copied to `.github/workflows/`
  (the current token push is rejected for workflow files).
- Analyst: `scripts/qoder_forward.py` (dry run by default) creates the Forward environment, template
  and identity, saves ids to `qoder/analyst.json`, and `--apply --test` asks one question on a 5-credit
  budget. No MCP server, no order tools, no Write/Edit, six A2A skills; `tests/test_forward.py` proves it.
- Seed: `seed/bars.tar.gz` (3 MB, 165 files, last 500 bars each, last date 2026-11-16). `seed-bars`
  restores all 164 symbols; `check-data` on the restored folder is green.
- Live MCP payloads verified on the practice paper account (read-only): cash/positions/snapshot/kline/
  calendar all normalize; `ingest-*` then `account-check` returns ok.
- **First live paper execution (16 Nov 12:44 ET, owner-approved):** SGOV SELL 6,959 filled @ 100.571
  (order 3304291); BUY EMR 921 @ 161.64 (3304292); BUY GM 1,765 @ 84.20 (3304293); BUY ITT 724 @
  207.62 (3304294, limit re-priced 207.02 -> 207.90 because the ask had moved above it); BUY XLY 1,261
  @ 118.31 (3304295). Book: 4 dip names at 15% each (gross 59.8%) + a pre-existing 100-share GDHG
  practice leftover (not ours, untouched). Cash $402,309; equity $999,777.
  `record-fills`, `ingest-account`, `account-check`, `eod`, `guard`, `status` all ran; dashboard rebuilt.
- Two fixes from the live run: `normalize_positions` now reads `cur_price` (it was valuing positions at
  cost basis); `attention()` counts any same-day fill as a trade, so it no longer raises a false
  "no 70+ setup" flag after dip entries. 54 tests pass.
- **Cloud desk deployed (16 Nov 18:05Z).** Environment `env_00voxzutz49hda067vra`, 4 agents
  (strategist, risk-officer, executor, orchestrator), 5 skills, 14 active deployments. Ids live in
  `qoder/deployed.json` (gitignored). Two API issues fixed on the way: `model.effort` is rejected on the
  `auto` model, and a mid-run failure used to orphan resources (state now saved after every create).
  Still open: the moomoo vault `vault_00voy5bi3uo01qq87sxz` has no credential yet, so `QODER_VAULT_IDS`
  is unset; attach it with `--apply --update` after the owner approves the OAuth link. The platform's
  authorize URL asks for `quote:write`; no agent may call the watchlist write tool (denied in every
  roster), so the grant is safe if the consent page does not let you drop the scope.
- Tests: 54 pass (config limits, rotation, reward:risk floor, override, attention, kill-to-cash).

**In progress**
- Skill and doc realignment to D21 is done in the code-adjacent docs; the remaining steps need the owner
  (contest account, tokens, SGOV exit go-ahead).

**Next, in order**
1. Owner completes the moomoo OAuth (vault `vault_00voy5bi3uo01qq87sxz`, link in the session), then the desk
   is attached with `QODER_VAULT_IDS=vault_... python scripts/qoder_deploy.py --apply --update`.
2. Owner binds the contest account and runs the §5 cutover.
3. First session: one 1-share smoke order through the Executor, then reconcile and record the fill.
4. Daily chain; review at 16:10; archive on 28 Nov.

## 3. Decisions waiting on the owner

| ID | Question | Default if not answered |
|---|---|---|
| D06 | Confirm intraday entries stop at 15:10 ET / 12:10 half day | 15:10/12:10 (already in config) |
| D07 | Confirm 98% total gross + 5% cash floor | enabled (already in config) |
| D14 | Confirm Pro credits and model IDs; target <= 1,350 | Pro, cheap/standard tiers |
| D10 | Dashboard hosting: public `BallastStatus` repo + Qoder Sites/GH Pages, or private session files | public mirror implemented; owner adds `STATUS_MIRROR_TOKEN` and enables Pages |
| D15 | Contest account ID/title/equity | no contest trading until bound |
| D39 | **20 Nov: approve today's 3 suggestions** — WMT long 200 sh @127.60 (stop 124.73, target 130.47, score 94); INTU short 95 @281.50 (needs a live re-price after 09:30, risk officer veto: squeeze/collateral/3rd-slot); XLP long 297 @90.75 (risk officer holds it behind WMT — 30% catalyst cap). Detail in `reports/suggestions/2026-11-20-pre-market.md`. Approve by putting the symbols in `state/approvals.json` for 2026-11-20 | no orders today (`require_owner_approval`) |
| D40 | **25 Nov: certify the contest equity base.** Broker total_asset reads 148,799.36; the balance-sheet identity (available cash 110,758.45 + hold 11,133.07 + long MV 20,012.70 − short MV 11,491.90) gives 130,412.32, and the gap is exactly 1.600x the ANT short MV. Separately, ~$32k of cash appeared between the 24 Nov close and the 25 Nov open with no short in the book, 80 SNDK shares gone and no order row. Owner must confirm whether the 160% short collateral sits inside or outside available cash, and whether a deposit/transfer occurred; then peak_equity and day_start_equity are reset off his answer. Until then risk-check certifies no sizing base and vetoes new risk | nothing sized or approved; desk book stays as-is |

## 4. Questions and blockers

- **OPEN (25 Nov): contest equity does not reconcile — see D40.** Every sizing path, the daily P&L and the
  −6% drawdown kill rest on `equity`, and there are two defensible numbers 14% apart (130.4k identity vs
  148.8k broker) plus ~$32k of unexplained cash between the 24 and 25 Nov reads. The risk officer vetoed all
  new risk on 25 Nov for this reason, and `state/peak_equity` / `day_start_equity` are still derived from
  the unreconciled curve, so a correction downward could fire a spurious kill switch. Owner input needed
  before the next sizing run. The desk still does not own any of the book (SOXL +380, TQQQ +190, ANT −140
  are all hand trades).
- **Practice account cleanup: done (16 Nov).** The retired SGOV sleeve (6,959 shares, 70% of equity) was
  sold at 100.571 and the proceeds went into the approved 4 x 15% dip book. No margin used, cash reserve
  $402k. A 100-share GDHG leftover from earlier practice experiments remains; it is not a Ballast
  position, never sized or traded by the desk, and it does not enter the contest book (the contest
  binding archives this state).
- **Data keys (probed 17 Nov, working):** the owner keeps Polygon and Finnhub keys in an env file
  outside the repo (`AlphaTrading/.env`, now `chmod 600`); there is no Massive key in it. Probes:
  Polygon `prev` and daily aggregates return `OK`/`DELAYED` (15-min delayed on this plan, ~500 daily
  bars, i.e. about 2 years, even when asked for 10); Finnhub `/quote` is intraday-live and
  `/company-news` returns 247 NVDA items for a week. So: keep the committed CSVs for the 10-year
  backtest, use Polygon only for recent-bar refresh and Finnhub for quotes/news. No key is copied into
  the repo or into `~/.config/ballast`; the live desk stays MCP-first.
- **QODER_PAT / QODER_GITHUB_TOKEN are deploy-only.** `QODER_PAT` is a Qoder console personal access
  token used by `scripts/qoder_deploy.py` and `scripts/qoder_forward.py` to create agents, skills,
  deployments and the Analyst. `QODER_GITHUB_TOKEN` is the fine-grained GitHub token (Contents RW +
  Metadata R on `Mr-VK/Ballast`; Contents R for the Analyst) that cloud agents use to clone/pull/push.
  Neither is a market-data key; local git already works without them. Both are now in `~/AlphaTrading/.env`
  (17 Nov). The GitHub token was printed in cleartext by an early dry run, so it has been rotated; the
  deploy script now masks secret fields.
- **Cloud repo mount (16 Nov, blocked twice).** Environment `env_00voxzutz49hda067vra` was created with
  the default `networking: limited`, which blocks both `git clone` and pip, so every cloud session saw an
  empty `/data/workspace` and no `ballast` package. The environment is now `networking: unrestricted`
  (patched live and in `scripts/qoder_deploy.py`). The other half is the token: `QODER_GITHUB_TOKEN` is
  rejected by GitHub for `Mr-VK/Ballast` (`403 Write access to repository not granted`), so it must be
  recreated with Contents: Read & Write on that repo only, then attached to the deployments with
  `scripts/qoder_deploy.py --apply --update` (deployment updates re-send `resources`, token included).
- **Contest account:** not available yet. Do not trade the contest until the owner provides the ID and
  `account-check --require-contest` passes.
- **Practice discovery (16 Nov 13:22 ET, read-only):** the US paper account in the MCP list is id
  `1506464`, market 100, title "US Margin Account [Paper Trading]", `account_type 1` (practice) — **no
  `account_type 2` competition account exists in this login**. Cash 402,309.39, long MV 595,890.39,
  total asset 998,200.79, 5 Ballast positions + a 100-share GDHG leftover (penny stock, resting SELL
  7.50 order 3304296 placed outside the desk; untouched). Account type and equity confirm it is not the
  contest account; contest trading stays blocked until `bind-account --contest`.
- **Seed archive:** built and verified on 16 Nov (`seed/bars.tar.gz`, 3 MB, all 164 symbols,
  last date 2026-11-16). Refresh it from MCP during the contest; do not commit `data/`.
- **Dashboard host:** default is the public `BallastStatus` mirror. Owner must add the
  `STATUS_MIRROR_TOKEN` secret (fine-grained, Contents RW on that repo only) and enable Pages once.
- **Analyst tokens:** `QODER_PAT` and a read-only GitHub token (Contents R, same repo) for
  `scripts/qoder_forward.py`. The Analyst template has no MCP server and no order tools, so even the
  Bash tool cannot trade.
- **Options/shorts:** keep only if the paper account accepts them and the first live results are not
  negative after 5+ trades.
- **Credits:** confirm the plan and model IDs on launch night; stop if usage approaches 1,350.

### 4.1 Data keys (already in place)

The owner's env file lives outside the repo at `~/AlphaTrading/.env` (mode 600) and holds
`POLYGON_API_KEY` and `FINNHUB_API_KEY` (plus unrelated OpenAI/Webull entries). Load it per shell only:

```bash
set -a; . ~/AlphaTrading/.env; set +a
curl -s "https://api.polygon.io/v2/aggs/ticker/SPY/prev?adjusted=true&apiKey=$POLYGON_API_KEY"
curl -s "https://finnhub.io/api/v1/quote?symbol=AAPL&token=$FINNHUB_API_KEY"
```

Never copy the keys into the repo, prompts, state or logs. The cloud agents cannot read this file; if
the contest ever needs a provider key, it goes into the Qoder deployment secret store, not git. Massive
is Polygon-shaped: base `https://api.massive.com`, key as `?apiKey=` or `Authorization: Bearer`, daily
bars at `/v2/aggs/ticker/{T}/range/1/day/{from}/{to}?adjusted=true&sort=asc&limit=50000`, history by plan
(Basic 2y, Starter 5y, Developer 10y). **Probed 16 Nov:** the `MASSIVE_API_KEY` in the env file is on the
**Basic** tier — `/prev` returns OK, a 2016-2026 daily request comes back `DELAYED` with 499 bars
(2024-11-18 to 2026-11-13), i.e. about two years. So Massive and Polygon are both ~2-year feeds on the
current plans; the committed CSVs remain the source for the 10-year backtest. The live desk stays
MCP-first (`quote_history_kline`, `quote_market_snapshot`); Polygon/Finnhub/Massive are a local fallback
for bar refresh and news.

## 5. Contest-account cutover (runbook)

Run this after the owner provides the contest account. It archives the practice journal and starts a
clean contest journal; it does not change any strategy or prompt.

1. Ask MCP for the paper account list. Ignore any account in `state/blocked_accounts.json` (Alpha's practice
   account). Confirm the new contest account: US market (`market=100`), type 1 or 2, title contains
   "paper", and the starting equity. Never use a live account.
2. Bind it (this archives the old state under `state/archive/`):
   ```bash
   python -m ballast bind-account \
     --account-id <CONTEST_ACCOUNT_ID> \
     --market 100 --account-type 1 \
     --title "<paper account title>" \
     --equity <STARTING_EQUITY> --cash <STARTING_CASH> \
     --contest
   ```
3. Ingest fresh MCP payloads (the Strategist writes the raw JSON to `raw/`; never commit it):
   ```bash
   python -m ballast ingest-account --cash raw/cash.json --positions raw/positions.json --snapshot raw/quotes.json
   python -m ballast ingest-snapshot --raw raw/quotes.json
   python -m ballast ingest-calendar --raw raw/calendar.json
   ```
4. Verify:
   ```bash
   python -m ballast account-check --require-contest
   python -m ballast session-info
   python -m ballast status
   ```
   `account-check` must print `"ok": true`. If it does not, stop and fix the binding or the ingest.
5. Refresh daily bars from MCP for the universe (one `ingest-bars --symbol ... --raw ...` per symbol;
   paginate history at the source). Then:
   ```bash
   python -m ballast check-data
   ```
6. Run a dry plan (no orders) and read the reasons/limits:
   ```bash
   python -m ballast plan
   python -m ballast risk-check
   ```
7. First session: place one 1-share paper order through the Executor, tag it with the ticket id, then
   reconcile with `sim_trade_history_order_list`; record the fill with `record-fills`.

Never reuse the practice account's state for the contest. Never copy old `state/` files into the new
journal. The archive is for evidence, not for mixing.

## 6. Daily operating runbook (ET)

| Step | Command / action | Owner |
|---|---|---|
| Pre-run | `account-check`; `session-info`; `check-data` | Orchestrator / Strategist |
| Data refresh | Ingest account, quotes, bars, calendar, events; `status` | Strategist (Risk Officer on guard) |
| Pre-market / open / midday | `plan` -> `risk-check` -> Executor places approved tickets -> `record-fills` | Orchestrator -> Strategist -> Risk Officer -> Executor |
| Guard (hourly :15) | `guard`; if kill tickets exist, Executor places them; reconcile | Risk Officer -> Executor |
| Close | `plan` -> `risk-check` -> Executor -> `record-fills`; then `eod` | Orchestrator -> full chain |
| Report | `eod`; check `reports/status.json` and the dashboard | Orchestrator |
| Stop | `python -m ballast stop`; verify `status` shows `stop_file: true`; next plan is kill mode | Owner / Risk Officer |
| Resume | `python -m ballast resume` | Owner |

Rules:
- Sells before buys; one re-price; no blind resend; tag every order with the ticket id.
- No new intraday entry after 15:10 ET (12:10 on 27 Nov).
- 26 Nov is closed; 27 Nov closes at 13:00 ET.
- If any step fails, stop the chain and write the reason in the journal and §7.

## 7. Agent/thread coordination

**Read before acting:** `SKILLS.md` -> `HANDOFF.md` -> `docs/PRD.md` -> `docs/SPEC.md` ->
`config/active.yaml` -> your role skill.

**Single writer per area**
- Strategist: `state/account.json`, `state/snapshot.json`, `state/calendar.json`, `state/events.json`,
  raw MCP payloads under `raw/`.
- Strategist: `state/ideas.json`, `state/plan.json`, `state/tickets.json` (via `plan`/`ideas`).
- Risk Officer: `state/approved.json`, `state/rejected.json` (via `risk-check`).
- Executor: `state/fills.json`, order placement/reconciliation.
- Risk Officer: `state/exit_tickets.json`, `state/kill_tickets.json`, `STOP` (via `guard`/`stop`).
- Orchestrator: `reports/daily/*`, `reports/summary.json`, `reports/status.json`, `reports/dashboard.html`.
- Owner: `config/active.yaml`, account binding, this file's owner log.

Do not edit another agent's files. If two threads need the same file, the Orchestrator assigns one writer.

**Handoff note format** (append to §7.1):
```
### <ISO timestamp> <agent/thread>
- Did:
- Found:
- Next:
- Blocked:
- Evidence:
```

**Escalate, do not improvise**
- A limit change, a new instrument, a new broker or a new data source needs an owner decision in §3.
- A missing/stale data source or a failed account check stops the chain.
- A rejected order is recorded, not retried blindly.
- A live-account credential or a secret is never loaded, printed or committed.

### 7.1 Notes

### 2026-11-25T20:45Z orchestrator (closing chain)
- Did: ran the closing chain at 15:20 ET. Strategist refreshed bars (163 symbols, last 2026-11-25, `check-data` missing none), snapshot (166 names, 3 re-quoted live) and the account (15:30 ET), then built the plan: 0 core tickets (SPY 714.62 vs 200-day 730.80) and 2 catalyst tickets (GILD 210 @176.40 score 94 `catalyst_momentum`; SYK 109 @332.23 score 88 `trend_continuation`). Risk officer ran `risk-check` and vetoed: SYK rejected (catalyst gross > 30%), GILD held (no owner approval for today). Executor skipped, `approved.json` empty. No orders.
- Found: equity does not reconcile — balance-sheet identity 130,412.32 vs broker total_asset 148,799.36, gap exactly 1.600x|short MV|, plus ~$32k of cash appearing between the 24 Nov close and the 25 Nov open with 80 SNDK shares gone and no order row (D40). `peak_equity` and `day_start_equity` are still built on that curve. Also fixed `data.epoch_ms`: an ISO `update_time` written by a hand-merged quote crashed `prices_now` (and therefore `plan`, `risk-check`, `guard`); 122 tests pass.
- Next: owner answers D40 (collateral semantics + the cash credit), then reset peak/day-start, then the 27 Nov half-day pre-market chain. approvals.json is still the 20 Nov set, so nothing can execute without a fresh approval.
- Blocked: no certifiable sizing base → risk veto stands.
- Evidence: `state/journal/notes.jsonl`, `state/rejected.json`, `state/held_orders.json`, `state/plan.json`.

### 2026-11-16T17:50Z orchestrator
- Did: placed the owner-approved five-ticket paper set through the Executor (SGOV sell, then EMR/GM/ITT/XLY buys), journaled the fills, re-ingested the account, ran `eod`, `guard`, `status`, rebuilt the dashboard; probed Massive.
- Found: Massive key is Basic tier (~500 bars, 2 years, delayed). `normalize_positions` ignored `cur_price` and valued the book at cost; `attention()` only counted catalyst trades, so it flagged a fully traded day. Both fixed, test added.
- Next: deploy the desk and Analyst once `QODER_PAT` and `QODER_GITHUB_TOKEN` exist; bind the contest account on arrival.
- Blocked: cloud-agent deploy (owner tokens only).
- Evidence: orders 3304291-3304295; `state/account.json` cash 402,309.39, equity 999,776.91; `reports/daily/2026-11-16.md`; 54 tests pass.

### 2026-11-16T18:45Z strategist (discovery run)
- Did: confirmed the bound paper account and every read-only MCP shape the desk uses; wrote `state/calendar.json` from `quote_trading_days`; ingested a fresh cash/positions snapshot. **No orders placed.**
- Found: `state/moomoo.json` 1506464 / market 100 / account_type 1 is the only US paper account (no type-2 competition account); contest is still false. Cash 399,466.23, equity ~990,283 (cash + qty x price), down from 999,777 at the 12:46 ET ingest. Quotes, snapshots, klines and `news_search` all work without a subscription error; `quote_economic_calendar_hot` returns empty for 16 Nov. Calendar: 26 Nov absent (closed), 27 Nov `MORNING` 12,600s (13:00 ET). Non-Ballast activity is live in the account: SGOV BUY 6,959 (3304126, 11:45 ET), GDHG BUY 100 @ 6.52 (3304282) with a resting SELL 7.50 (3304296), and `OD|`-tagged shorts — SPY 1 closed at a small loss, QQQ -1 (3304395) and TSLA -3 (3304405) still open with resting take-profit limits. GDHG is now SUSPENDED at 2.77 (-57%). MCP `total_asset` 994,985.50 vs cash+mv 990,347.22 (~4.6k gap), so trust `balance` + position prices, not `total_asset`.
- Next: Risk Officer should treat TSLA -3 / QQQ -1 / GDHG as owner-side exposure, not desk risk; the desk's own book is still the four 15% dip names. Bind the contest account before any contest trading.
- Blocked: nothing data-side; contest binding still owner-only.
- Evidence: `raw/cash_20261116_1335.json`, `raw/positions_20261116_1335.json`, `raw/trading_days_20261116.json` (gitignored); `state/account.json`, `state/calendar.json`, `state/journal/notes.jsonl`.

### 2026-11-16T21:05Z orchestrator (owner pause)
- Did: paused all 14 deployments (`scripts/qoder_deploy.py --apply --pause`); stopped the local dashboard server. No sessions running, nothing scheduled until unpause.
- Why: owner is waiting for the contest account details before going live.
- Next: on the contest account id/title, run `bind-account --contest`, `account-check --require-contest`, then `--unpause`. If unpause happens after a cron slot, trigger `ballast-premarket` by hand once so the day starts from a fresh state.
- Evidence: 14/14 deployments `status: paused`; local dashboard on 127.0.0.1:8765 stopped.

### 2026-11-17T07:51Z orchestrator (contest account bound)
- Did: found the challenge account in `sim_trade_account_list` — `5829963`, "Moomoo x Qoder AI Paper Trading
  Agent Challenge", `market_id` 100, `account_type` 2 — verified $100,000 cash / no positions, bound it with
  `bind-account --contest` (practice account `1506464` state archived to `archive/bind_1506464_*`), ingested the
  cash/position payloads, `account-check --require-contest` `ok: true`, regenerated `reports/status.json` and the
  dashboard. Made `state/moomoo.json` the single source of `acc_id` in the moomoo skill (2.2.1).
- Found: both market-100 paper accounts now exist (1 = practice, 2 = contest), so an agent that re-scans the
  account list could pick the wrong one; the binding is the only choice the agents use.
- Next: `qoder_deploy.py --apply --update` (skill 2.2.1) then `--apply --unpause`; first cron is
  `ballast-premarket` 08:45 ET today.
- Blocked: cloud calls need `QODER_PAT` in the owner's shell (not stored here).
- Evidence: `state/moomoo.json`, `state/contest.json` (start $100,000), `state/account.json` (cash 100,000,
  0 positions), `state/journal/notes.jsonl` (bind + ingest rows).

### 2026-11-17T08:10Z orchestrator (desk live)
- Did: owner ran `qoder_deploy.py --apply --update` (skills, incl. blocked-account guard) and `--unpause`;
  verified `14 active of 14` deployments. Made `--pause/--unpause/--archive` tolerate HTTP 409 (already in that
  state) so one already-running deployment no longer aborts the loop. Pulled the Project Alpha guard commits
  (`state/blocked_accounts.json`, bind/account-check refusal for 1506464); 55 tests pass.
- Found: the 409 came from a deployment that was already unpaused, not a failure.
- Next: first scheduled run `ballast-premarket` 08:45 ET today (21:45 SGT), then open 09:50, guard hourly,
  close 15:20, report 16:10. Optional 1-3 credit smoke: run `ballast-guard` once by hand.
- Blocked: nothing.
- Evidence: deployments status check `14 active of 14`; `account-check --require-contest` `ok: true`.

### 2026-11-17T12:15Z orchestrator (Forward Analyst created)
- Did: owner ran `scripts/qoder_forward.py --apply --test`. Created the Forward environment
  `env_00vrmr58yf37ltjxge3j`, template `tmpl_557015631c344a28784da2a1` and identity
  `idn_99b0e38c786705e65c3af3b7` (saved in `qoder/analyst.json`); agent card
  `/forward/templates/<tmpl>/a2a/agent-card.json?identity_id=<idn>`. Fixed the first-run 400
  (`model.effort` sent to the auto router), made ids save per step, and made a retry reuse the
  environment by name; `tests/test_forward.py` covers the model shape.
- Found: the agent card and sessions need the PAT, so the test answer has to be read in the Qoder console
  (Forward) or by re-running `--test`, which now takes the reuse path and stays under the 5-credit cap.
- Next: desk unchanged; 08:45 premarket run, NVDA override staged.
- Blocked: nothing.

### 2026-11-17T11:55Z orchestrator (NVDA earnings exception staged)
- Did: owner asked for an NVDA pre-position idea through tonight's Q3 print and pre-approved the sub-70
  exception. Staged `state/override.json` (`idea_id: NVDA`) and a `state/watchlist_notes.json` directive that
  names the idea id `2026-11-17-NVDA-preposition`, playbook `catalyst_momentum`, swing horizon. Extended
  `ballast override --idea-id` to accept a ticker: it covers the **first** idea on that symbol scoring 55-69,
  so the override survives a different id from the Strategist. Dashboard shows the staged override.
- Found: NVDA closes 16 Nov at 159.17, ATR10 12.54 (7.9% - earnings week), RSI2 7.7, 21.9% below its 200-day,
  20-day dollar volume $38B. A 0.5%-equity risk ($500) sizes 80 sh at a 0.5-ATR stop (152.90) or 40 sh at a
  1-ATR stop (146.63); a through-the-print gap can exceed the stop, so the 1-ATR / 40-shape is the sane
  earnings size even though both pass the rules.
- Next: 08:45 premarket run should submit the idea; if the strategy skips it or it lands under 55, re-stage
  before the 09:50 open run (an intraday-session catalyst_momentum entry is still valid; the override is
  one-run-only).
- Blocked: nothing.

### 2026-11-17T11:45Z orchestrator (watchlist on the dashboard)
- Did: owner asked to see what the desk is watching. Added `ballast/watchlist.py` + `ballast watchlist`
  (`state/watchlist.json`): every rule-sleeve and theme name with RSI(2), distance to the 200-day, day move,
  ATR% and one status — `held`, `news` (Strategist's `state/watchlist_notes.json`, today only), `event`
  (dated catalyst within two sessions), `armed` (RSI2 under the sleeve threshold inside the 200-day uptrend,
  SPY gate checked), `near`, `watch`, `blocked` (below the 200-day) — plus the exact trigger text. Sorted
  held/news/event/armed first, capped at 24 of 163. The dashboard renders it under Equity with an (i) panel
  per name and live Finnhub prices from `scripts/dash_server.py`. Tests: `tests/test_watchlist.py` (6), 72 pass.
- Found: this morning's bars put EMR, GM, ITT, XLY and DE armed (RSI2 6.4-8.5 above their 200-day) and NVDA
  in `event` for tonight's Q3 — the 08:45 plan run is the first that can act on them.
- Next: deploy the updated skills (catalyst 1.6.0, desk 3.3.1) before the pre-market run.
- Blocked: nothing.

### 2026-11-17T08:40Z orchestrator (playbooks and trade history)
- Did: added the owner's per-setup playbook policy (`config/active.yaml` -> `playbooks:`; `ballast/playbooks.py`)
  with `catalyst_momentum`, `opening_range_break`, `gap_fill_fade`, `trend_continuation` and the rule-based
  `pullback_bounce`; `ballast ideas` now rejects an idea whose session, horizon, stop band or R:R breaks the
  plan it names, and the guard moves a catalyst stop to breakeven at +1R then trails it by the plan's ATR.
  Added the trade history the owner asked for: reasons/playbook/score travel from ticket to fill,
  `ballast/trades.py` rebuilds FIFO round trips, the dashboard shows every closed trade with an (i) panel
  (entered, why, playbook/score, exited, why, result, tickets) and a per-playbook P&L table. Plan tickets and
  the dip-sleeve book carry their playbook too. Catalyst skill 1.5.0, risk 3.1.0, desk 3.3.0; DECISIONS D22.
- Found: an idea without `playbook` is now a hard reject, so any Strategist run on an old prompt will produce
  skipped ideas until the new skill is deployed. The trailing stop needed the original 1R stored on the book;
  without it, the first breakeven move reset the risk to zero and the trail stopped.
- Next: `qoder_deploy.py --apply --update` (skills 1.5.0 / 3.1.0 / 3.3.0) with the owner's PAT; dashboard is
  served on 127.0.0.1:8766 by `scripts/dash_server.py` (8765 belongs to Project Alpha's own dashboard).
- Blocked: nothing.
- Evidence: 66 tests pass; `/tmp/dash_sample.html` reviewed in the browser (trade detail panel, playbook table);
  `reports/dashboard.html` regenerated.

### 2026-11-18T02:10Z orchestrator (D28 protection, profit ladder, staging, correlation cap)
- Did: owner approved the four fixes from the "profit when it matters" thread. (1) Location gate + stop cap:
  `strategy._stop_price` and the dip-sleeve candidate filter need 1.0 ATR of cushion above the 200-day;
  `catalyst.score_idea` hard-rejects a long that fails the cushion or whose stop sits >0.25 ATR under the
  line. (2) Profit ladder on core and guided longs: breakeven at +0.5 ATR of high-water, 50% banked at
  +1.5 ATR (runner re-sized to half weight, still under D26), 1.0 ATR trail from +1.0 ATR; guided levels are
  now 1 ATR stop / 1.5 ATR target via the new `guided:` config block. (3) `max_new_core_entries: 2` per plan
  plus a cut latch that blocks new entries on a session where the book cut a position. (4)
  `portfolio.correlation_buckets` -> `us_large_beta` (SPY, DIA, QQQ, XLY, AMZN) capped at 35% of equity
  including guided and catalyst stock exposure; `live.plan` applies it and writes the note to `risk_notes`.
  Docs: DECISIONS D28, SKILLS D28 row + build state, SPEC 5.1 and 6, skills updated.
- Found: replayed on the 16 Nov close, three of the six contest entries fail the cushion gate - CRM 0.05 ATR,
  SPY 0.59, DIA 0.78 - and CRM is the one that broke its 200-day the next morning. AMZN (1.15), XLY (1.18)
  and DE (2.16) pass. The new AMZN levels would be stop 241.94 (+0.25 ATR under the 200-day is loose) and
  target 273.76 (1.5 ATR), not 292.24; breakeven arms at 262.78.
- Next: owner approval is still required for any order (a CRM short, banking AMZN, trimming the flanks).
  Deploy the three skills once the owner runs `qoder_deploy.py`.
- Blocked: nothing code-side.
- Found (live replay): three defects the D28 replay exposed - the trail was armed by a same-day high that
  printed before the fill (CRM was being sold on a "stop 202.85 hit" that never existed), an approved-but-unfilled
  entry (EMR) stayed in the book as if held, and `check_orders` counted only core positions against the six-name
  cap (EMR as a 7th name passed risk-check). Fixed in `strategy._hold_or_exit`, `live._prune_book`,
  `risk.check_orders(occupied=...)` and `live.risk_check`.
- Evidence: 110 tests pass (`tests/test_protection.py` adds 14, `tests/test_limits.py` 1); a temp-state replay
  of today's plan now holds CRM, approves the DIA/XLY trim and rejects BUY EMR with "6 open positions already".

### 2026-11-18T03:05Z orchestrator (breakeven-band exit, D29)
- Did: owner asked to bank small gains when an underwater trade comes back to the buy price. Added a low-water
  mark to every book entry and to `state/guided.json`; when a trade has been 0.1 ATR under its entry and comes
  back into `[entry, entry + 0.5 ATR)`, `_hold_or_exit` (core, at plan time) and `guided.exits` (every guard
  run) sell it with reason "... bank the small gain". Above +0.5 ATR the ladder owns it and it runs. Owner
  also approved the guided ladder: SPY stop 723.59 / target 760.59, AMZN stop 246.31 / target 273.76, written
  to `state/guided.json` with a `levels` journal note.
- Found: CRM is 7.8% under its entry and below its 200-day; under D29 plus the D26 next-session loser cut it
  leaves on the first close back at/above 199.82, or at the next-session cut if it stays under. The
  correlation trim (DIA 18, XLY 78) was proposed but the owner chose to watch instead, so the bucket is still
  53.8%.
- Next: 15:25 ET closing plan re-runs D29 over every core name; no orders until the owner approves the tickets.
- Evidence: 112 tests pass; `state/guided.json` carries the new levels.

### 2026-11-18T12:35Z orchestrator (live dashboard: stale page, slow build, wrong day)
- Did: owner reported the dashboard showing old data. It was opened from disk, where the page's own reload is
  disabled unless served over HTTP, and nothing was listening. `scripts/dash_server.py` now runs on
  127.0.0.1:8766 (8765 is Project Alpha's) and rebuilds `status.json` per request. Quotes are fetched side by
  side - a page load went from 10.5s to 0.7s - and the page refreshes every minute instead of every 15.
- Fixed while in there: the "Today P&L" tile compared a broker-marked equity (17 Nov) against Finnhub closes,
  so a flat book showed -0.60%. The day baseline now comes from the same source as the mark, and before the
  session's first print the per-name day column reads "no session yet" rather than repeating yesterday's move.
- Found: at 07:30 ET Finnhub's newest print is the 17 Nov close, so the page is correct but static until
  09:30; pre-open "live" means "marked at yesterday's close".
- Evidence: browser screenshot of http://127.0.0.1:8766 (Today P&L +0.00%, Day column empty, avg costs from
  the corrected book), no console errors, status.json 200 in 1.2s cold / 0.03s warm.

### 2026-11-18T15:55Z orchestrator (the cuts landed; the cloud desk did not)
- Did: on the owner's "Cut all three at market", cancelled the two resting sells above the market and sold
  CRM 75 @ 189.225, DIA 29 @ 502.33, DE 22 @ 648.245 — -$1,032.30 realised. Then bought AMGN 17 @ 446.90 at
  market (owner: "enter with real-time market price"), stop 411.72, -0.6% at risk, half the plan's 33 shares.
  The ACN ticket was refused twice by the auto-mode guard as a duplicate of itself and never reached the
  broker; the order list has no ACN order. Book: SPY 16 + AMGN 17, cash $79.9k, equity $99.2k.
- Fixed: `portfolio.entries_after_cut` (default off here) so a cut no longer suppresses every entry that
  session; refused tickets now show their reason in the dashboard's orders table.
- Fixed: broker marks used to win for up to 30 minutes after an ingestion, so a 3-minute-old account read
  outranked a 24-second-old print and the page sat still. Each symbol now takes the newer of the two prints.
- Found: **no cloud chain has committed since 17 Nov 13:39 ET** (`origin/main` newest `27762dd`). Today's
  08:45, 09:50 and 10:15 runs did not complete, which is why the CRM/DIA stops were never submitted. The
  desk must be run by hand from this thread until the deployments are checked in the console.
- Evidence: raw order rows for 3308593/3308597/3308599, fills journaled, account ingested at 10:47,
  115 tests pass, `status.json` showing AMGN finnhub-marked at the live print.

### 2026-11-18T16:30Z orchestrator (guard run 11:15 ET)
- Did: guard chain — Risk Officer refreshed account/snapshot (16:20:37Z) and ran `guard`; Executor placed the one
  guided exit ticket (SELL 16 SPY LIMIT 727.14, order 3308810, filled 727.815, 11:21:53 ET) then `record-fills`
  + `ingest-account`. No kill tickets. Equity 99,172.45, cash 91,579.15, book {AMGN 17}.
- Found: **today's broker history is missing from the journal** — 3308593 CRM sell 75 @189.225, 3308597 DIA sell 29
  @502.33, 3308599 DE sell 22 @648.245, 3308335 XLY sell 126 @119, 3308350 AMZN sell 46 @264, 3308632 AMGN buy 17
  @446.90 (10:15-10:25 ET) were placed before this task and never written to `state/journal/fills.jsonl`, so the
  trade history still shows AMZN/CRM/XLY/DE/DIA as open lots. `state/state.json` `mr` book is likewise stale
  (CRM/DE/EMR/XLY/DIA). `data/bars` is absent in this sandbox — `check-data`/`plan` need `seed-bars` first.
  BRK-B is rejected by the MCP quote tools as invalid_symbol.
- Next: a `record-fills` backfill pass over those six orders (owner of the earlier run, or the Strategist on the
  next pre-market/plan run); seed bars before any plan.
- Blocked: nothing for the guard chain; the missing fills block accurate trade-history reporting.
- Evidence: `state/exit_tickets.json`, `state/orders.json`, `state/account.json`, `reports/dashboard.html`; commit be21683.

### 2026-11-18T19:17Z risk-officer (guard run 14:15 ET)
- Did: refreshed `state/account.json` and `state/snapshot.json` read-only from paper account 5829963 (cash_info,
  position_list, 164-symbol market snapshot at 14:16 ET), recorded the link as ok, ran `python -m ballast guard`.
  `guard` wrote `exit_tickets.json []`, `kill_tickets.json []`, `attention.json {}`. **No orders placed.**
- Found: broker book ACN 64, AMGN 33, DIS 132; cash 53,499.23, equity 99,071.47 (guard mark, DIS 122.79 /
  AMGN 443.00 / ACN 230.39). Day P&L -0.93% (soft stop -2% clear), drawdown -1.11% from peak 100,186.08 (-6%
  clear), mode normal — no kill switch. DIS catalyst long 132 @121.92: last 122.79, stop 118.31 and target
  131.40 both intact, +1R breakeven 125.53 not reached, no trail move (high_water 122.79). Core stops intact:
  ACN 207.151, AMGN 411.72. DIS's 132 shares show `qty_avbl 0` because the resting take-profit 3309014 holds
  them — expected, not an exit. `attention.json` stays empty because the book has an open catalyst position
  and fills today.
- Found (broker vs journal): they agree this time. `state/journal/fills.jsonl` now carries the 10:15-10:25 ET
  CRM/DIA/DE sells, the AMGN buy 17 @446.90 and the later 16 @446.774 (33 total), ACN 64 and DIS 132, so the
  book at 14:16 ET matches the broker exactly — the gap flagged in the 11:15 ET note has been backfilled.
  `data/` does not exist in this checkout (bars absent), so `guard` priced from the snapshot only.
- Next: orchestrator commits this working tree. The 15:20 ET closing chain plans off this refresh; the
  Strategist must `seed-bars` first (`data/` is missing, so `check-data` and `plan` cannot run yet).
- Blocked: nothing for the guard — no exit/kill tickets, so the Executor has no work from this run.
- Evidence: `raw/cash_20261118_1416.json`, `raw/positions_20261118_1416.json`,
  `raw/quotes_20261118_1416_full.json` (gitignored); `state/account.json` as_of 19:17:05Z;
  `state/snapshot.json` 164 symbols, `_day` 2026-11-18; `state/journal/notes.jsonl` risk-officer guard row;
  `account-check` ok:true.

**The owner trades alongside the desk (19 Nov).** Account 5829963 is not desk-only: the owner buys and sells
manually between runs (19 Nov: ANT day-1 IPO, PLTR, two SPCX round trips, NVDA 120). Rules for every agent:
- A position the desk did not size is the owner's. Record it (guided book or `sleeve: owner` fills) and keep
  the chain running — an owner fill is not a reason to halt planning or the executor.
- Never place an order on an owner symbol or override his working orders; a symbol with a working owner order
  has `qty_avbl` 0, so a duplicate could open a short.
- Entries still need `state/approvals.json` for the session (`execution.require_owner_approval`). Sells never
  wait. The desk proposes; the owner approves.

### 2026-11-20T13:58Z strategist (pre-market run 08:45 ET)
- Did: MCP-first refresh into `raw/` (quotes 96 names, cash, positions, 30 kline files) then
  `ingest-account` / `ingest-snapshot` / `ingest-bars` / `ingest-calendar`; `check-data` 164 files present,
  0 missing, 30 fresh to 2026-11-19 and 134 still at 2026-11-16 (excluded from trade ideas); `account-check
  --require-contest` ok:true. Scored three ideas with `python -m ballast ideas` (WMT 94, INTU 86, XLP 84 —
  none padded, no override needed), wrote `state/owner_suggestions.json` and
  `reports/suggestions/2026-11-20-pre-market.md`, ran `python -m ballast plan` (no core tickets), `put-scan`
  and `watchlist`, and filled `state/events.json` + `state/watchlist_notes.json` for 2026-11-20.
  **No orders placed, no approvals.json / override.json written.**
- Found: flat desk book on 5829963 — cash 79,005.27, equity 107,910.25, **0 positions**, and 28,904.98 frozen
  under the owner's own working orders (TQQQ buy 140@45, ANT buy 100@87, NVDA buy 100@139, SPCX sell 120@135,
  TSLA sell 35@370). Those five symbols are excluded from every desk idea. Tape is a risk-off AI unwind: SPY
  708.91 pre (-1.0%, 0.88 ATR below its 200-day), QQQ -1.9% pre, VIX >30, Dec hike odds 98.5%; INTU -9.4% on a
  guide cut and AMD/MU/META/ORCL -3.7 to -6.2% pre, while staples are bid (WMT +1.4%, COST +1.35%, XLP +1.2%).
  `plan` returned `tickets: []` — correct, the dip sleeve cannot open while SPY is under its 200-day.
- Next: orchestrator commits `state/owner_suggestions.json`, the suggestion report, `state/events.json`,
  `state/watchlist_notes.json` and this note. **The three suggestions await the owner's manual approval**;
  `execution.require_owner_approval` is true so nothing moves until he reviews `state/catalyst_tickets.json`.
  The catalyst sleeve caps gross at 30% of equity, so at full size only ~1 of the 3 fits — rank WMT > INTU >
  XLP, or trim to ~10% each (84 / 38 / 119 sh).
- Blocked: nothing. Caveats: 134 symbols (incl. T, TJX, SCHW, NEE, SAIA, GGG, BURL) have stale 11-16 bars and
  `put-scan` lists them off that old data — do not trade them; the moomoo US economic calendar had no dated
  entry for 20 Nov, so UMich final at 10:00 ET comes from the news wrap only.
- Evidence: `raw/quotes_20261120_0845.json`, `raw/cash_20261120_0845.json`,
  `raw/positions_20261120_0845.json`, `raw/calendar_20261120.json`, `raw/<SYM>_klines_20261120.json` (30);
  `state/account.json` as_of 13:49:19Z; `state/snapshot.json` `_day` 2026-11-20, 96 names;
  `state/catalyst_tickets.json` (WMT 211 @127.60 / INTU 95 @281.50 / XLP 297 @90.75);
  `state/journal/ideas.jsonl` score rows; `state/plan.json` day 2026-11-20.

### 2026-11-20T13:58Z risk-officer (pre-market risk check, 08:55 ET)
- Did: ran `account-check --require-contest` (ok:true), `check-data` (164 present, 0 missing) and
  `python -m ballast risk-check` on the three owner-review catalyst tickets. Re-computed ATR10, SMA20/50/200,
  RSI(2) and 20-day dollar volume from `data/bars` for WMT, INTU, XLP and SPY instead of trusting the ticket
  fields. **No orders placed, no `approvals.json`, no config edit, no commit.**
- Found (risk-check): `approved.json` **[]** — `execution.require_owner_approval` is true and there is no
  `state/approvals.json` for 2026-11-20. WMT 211 @127.60 is in `held_orders.json` (only ticket under the 30%
  catalyst gross cap). **INTU rejected**: "entry 281.5 more than 3% from last 310.02". **XLP rejected**:
  "catalyst gross would exceed 30%". Mode normal, day P&L 0.00%, drawdown 0.00%, equity 107,910.25 matches
  `plan.json`, 0 positions, 0 core tickets.
- Found (independent vet): bars fresh to 2026-11-19 for all three; WMT +2.57 ATR above its 200-day (3.11 ATR
  at the 127.60 entry), XLP +3.56 (4.12 at 90.75), INTU -2.61 (short side, gate N/A); SPY -0.88 ATR → dip
  sleeve correctly out. Every ticket is inside 25% on paper (24.95 / 24.78 / 24.98%), 0% in `us_large_beta`,
  2 stocks + 1 ETF, 74.8% combined gross, 1.61% open catalyst risk. But: (1) all three at full size is
  **74.8% catalyst gross vs the 30% cap**, and the sleeve's `max_open: 2` rejects a third name **at any
  size**, so the Strategist's "~10% each fits all three" fallback is not compliant; (2) WMT at 24.95% has
  0.05% ceiling headroom — a 0.2% equity drop puts it over the owner's 25% rule; (3) INTU's short freezes
  ~160% collateral (~$42.8k) of the $79.0k free cash for $655 of risk, and `catalyst.check` does not model
  that at all; (4) INTU's 0.75R **is** allowed (config `catalyst.min_reward_risk: 0.6`, D37) — the 2.0 floor
  still printed in the risk skill table is stale; (5) `prices_now` ignores the snapshot's pre-market `pre`
  field, so an intraday ticket priced off the gap is compared with the 19 Nov close; (6) WMT+XLP at full
  size ($53,876) cannot be funded with the owner's three working buy orders ($28,905) out of $79,005 free
  cash — the pair would end below the 5% floor.
- Recommendation: **approve WMT only, shrunk 211 → 200 sh** @127.60 ($25,520, 23.65% eq, $574 / 0.53% at
  risk, stop 124.73, target 130.47, R:R 1.0). **Veto INTU** (unplaceable price band; 160% collateral on an
  RSI2 8.6 squeeze; thinnest reward). **Hold/veto XLP** for today (30% cap eats it after WMT; same
  defensive-rotation factor as WMT; cash test fails at full size). Compliant alternative if the owner wants
  the stock/ETF mix: WMT 140 sh + XLP 148 sh = 29.0% gross, 0.59% open risk.
- Next: owner decides in `state/owner_suggestions.json` / `state/held_orders.json`; the Strategist re-emits
  tickets at the approved sizes (risk-check consumed `catalyst_tickets.json` — it is `[]` now), risk-check
  re-runs, then the Executor places. Any WMT ticket needs a second approval for its stop exit (D37).
- Blocked: nothing to trade — `state/approvals.json` absent, so every desk ticket is held by design.
- Evidence: `state/approved.json` [], `state/rejected.json` (INTU, XLP, WMT-held), `state/held_orders.json`,
  `state/journal/orders.jsonl` rows at 13:55:04Z, `state/journal/notes.jsonl` risk row,
  `state/owner_suggestions.json`, indicators recomputed from `data/bars/{WMT,INTU,XLP,SPY}.csv`.

### 2026-11-20T15:05Z strategist (opening run, 10:05 ET)
- Did: refreshed account/cash/positions from moomoo (09:50 and 10:05 ET pulls), snapshot (163 names, `_day`
  2026-11-20), bars through 2026-11-19 for 25 names (SPY, QQQ, IWM, DIA, XLP, XLV, XLK, XLF, XLU, XLI, XLY,
  XLE, WMT, INTU, COST, PEP, GILD, HD, LOW, UBER, TJX, UNH, MRK, CASY, NOW), calendar/events and news for
  the opening; wrote `state/owner_book.json` for the owner's hand trades; re-scored three opening ideas with
  `python -m ballast ideas` (WMT 94, XLP 94, HD 94 — nothing padded, no override), ran `risk-check`
  (WMT held, XLP+HD rejected on the 30% catalyst gross cap), `plan` (`tickets: []`) and `watchlist`; rewrote
  `state/owner_suggestions.json` and added `reports/suggestions/2026-11-20-opening.md`. **No orders placed, no
  `approvals.json`, no `override.json`, no config edit, no commit.**
- Found (book): the pre-market "flat book" is stale. At 10:05 ET equity **108,120.10**, cash 76,229.88, one
  position: the owner's **TSLA short −35 @370.425** (resting buy 35 @365, `qty_avbl 0`); frozen 44,949.77 =
  24,059.01 under the owner's working buys (TQQQ 240 @47, TSLA 35 @365) + 20,890.76 of 160% short collateral.
  The owner also hand-bought NVDA 100 @139 and sold it 100 @142 at 10:00 (+$300 booked by him — flat now), and
  has working sells ANT 120 @95 / SPCX 150 @134 (his earlier SPCX sell 120 @135, SPCX buy 120 @128 and ANT buy
  100 @87 are cancelled). **NVDA/TSLA/TQQQ/ANT/SPCX excluded from every desk proposal.**
- Found (two code bugs, both fixed): (1) `ingest_account` added moomoo's `hold` on top of an all-in cash figure
  with a short open, producing a phantom **$151,338.67 equity vs the broker's 108,059.71**; `frozen_cash` is
  now reconciled off `total_asset` and equity anchors on `total_asset` (regression test added). (2) `plan`
  read the owner's hand-bought NVDA (a core-universe name absent from catalyst/guided books) as a zero-target
  core position and wrote a **SELL 100 @140.63 exit ticket**; `core_positions()` now subtracts
  `owner_book.json` the way report.py already does ("owner: the desk records and marks it, never exits it"),
  with a test. `python -m pytest -q` → **121 passed**.
- Found (tape/ideas): risk-off semis unwind funded a defensive rotation — NVDA −2.7% at 142.11 on a new
  52-week low (138.84), MU/AMD −5–6%, QQQ −0.4%, while DIA +1.0%, XLP +1.6%, XLV +1.3%. WMT (FY27 Q3 beat,
  OR 127.22–129.80), XLP (opening-range break 90.80–91.57) and HD (FY26 Q3 beat, OR 339.26–346.90) all score
  94 with stops 0.64–0.88 ATR, but each sizes to ~25% of equity so the **30% catalyst cap ($32,436) admits
  one**: WMT is in `held_orders.json` (209 @129.30, stop 127.10, target 131.50); XLP (295 @91.60) and HD
  (78 @344.50) are rejected on the cap. The pre-market INTU short (281.50) is **dead** — it opened 284.34,
  never traded the entry and reversed to 298.12.
- Next: the owner reviews `state/owner_suggestions.json` / `reports/suggestions/2026-11-20-opening.md`; on
  approval the WMT ticket must be re-emitted (risk-check consumed `catalyst_tickets.json` → `[]`) and pass a
  fresh risk-check before the Executor places it. If he wants two or three names, trim to ~15% each: WMT 125 +
  XLP 177 + HD 47 = 30.0% gross, ~$0.9k at risk. `plan` has no core entries while SPY sits ~1.4 ATR under its
  200-day; `watchlist` arms GM/ITT/DE (RSI2 <10) but dip entries stay paused until SPY recovers.
- Blocked: nothing stale for the names acted on. Caveats: 139 universe symbols still carry 2026-11-16 bars
  (`data/` is gitignored, `seed-bars` seeds through 11-16) — not tradeable off this plan; `snapshot.json`
  prices are the 09:51 ET pull (the 10:06 quotes are in this note and the report).
- Evidence: `raw/cash_20261120_1005.json`, `raw/positions_20261120_1005.json`, `raw/quotes_20261120_0951.json`,
  `raw/<SYM>_klines_20261120.json` (25); `state/account.json` as_of 15:01:07Z; `state/owner_book.json`;
  `state/held_orders.json` (WMT 209), `state/rejected.json` (XLP, HD, WMT-held), `state/approved.json` [],
  `state/catalyst_tickets.json` [], `state/tickets.json` [], `state/watchlist.json`;
  `state/journal/ideas.jsonl` (three 94 rows at 15:02Z); `state/journal/notes.jsonl` 15:02:56Z strategist row.

### 2026-11-20T15:05Z risk officer (opening chain, 10:10 ET)
- Did: `account-check --require-contest` (ok, paper contest 5829963) and `risk-check` against the empty
  `tickets.json`/`catalyst_tickets.json` — nothing to approve, `approved.json` `[]`. Independently re-read the
  paper account (cash, positions, today's order history) and recomputed WMT/SPY/XLP/HD indicators from
  `data/bars` rather than trusting ticket fields; judged WMT as a proposal only. No guard run, no orders.
- Found: broker at 10:10 ET cash 76,290.36, short MV -13,014.23, total_asset 108,157.90 vs `account.json`
  108,120.10 (+0.035%), so the journal/account/broker agree; TSLA -35 matches `owner_book.json` and the NVDA
  100@139→100@142 in/out matches orders 3313723/3314118; four working orders (ANT 120@95, SPCX 150@134,
  TSLA 35@365, TQQQ 240@47) match `hold` 24,059.01; the other 20,823 of the frozen bucket is the 160% TSLA
  short collateral. WMT 209 @129.30 / stop 127.10 / target 131.50 (score 94) passes score, R:R 1.0 (band
  0.6-1.5), stop 0.88 ATR (band 0.5-1.5), location 3.97 ATR above the 200-day (118.99), 24.99% of equity vs the
  30% catalyst gross cap and leaves 45.6% cash — but it is **held**: there is no `state/approvals.json` for
  2026-11-20. Also 209 sh is 24.985% at its limit and **25.045% at the 129.61 mark** (only $16 of headroom at
  the limit), so on approval it should be re-emitted at **200 sh** (23.97%). XLP (295 @91.60) and HD (78 @344.50)
  stay rejected on the 30% catalyst gross cap. SPY 716.15 is 1.24 ATR under its 200-day, so no core entries.
- Next: owner writes `state/approvals.json` `{"day": "2026-11-20", "symbols": ["WMT"]}` if he wants the trade;
  the ticket must be re-emitted at <= 200 sh, pass a fresh risk-check, then the Executor places it (limit
  129.30 is 0.24% under the last, so it would rest until a pullback).
- Blocked: nothing approvable today — the owner gate is closed, so `approved.json` stays `[]` and the Executor
  has nothing to place.
- Evidence: `state/approved.json` [], `state/rejected.json` (XLP, HD, WMT-held + re-check notes),
  `state/held_orders.json` (WMT 209 + `risk_review`), `state/journal/notes.jsonl` risk row, broker reads
  5829963 (cash/positions/orders at 10:04-10:10 ET), quotes WMT 129.61 / SPY 716.15 / XLP 91.52 / HD 344.93.

### 2026-11-20T17:20Z risk officer (guard run, 12:15 ET)
- Did: refreshed `state/account.json` (as_of 17:16:12Z) and `state/snapshot.json` (163 names, 12:15:52 ET) read-only from paper 5829963 via `sim_trade_cash_info`, `sim_trade_position_list` and `quote_market_snapshot`; recorded the link (`link-check` ok, `quote_market_snapshot`); `account-check --require-contest` ok; ran `python -m ballast guard`; verified today's order book and every open position; seeded bars (absent in this sandbox) for SMA200 context only. No orders placed.
- Found: **mode normal** — cash 79,746.91, frozen 3.06, long MV 29,393.90, equity **109,143.87** (= broker `total_asset` 109,143.869); positions **TQQQ 340 @46.323 (13.6% eq)** and **PLTR 100 @146 (13.4% eq)**, no shorts. Day P&L **+1.14%** vs 107,910.25, drawdown **-0.61%** from peak 109,817.09, so the -2/-3/-6 kill lines are untouched. Desk books (catalyst/guided) are empty and `core_positions()` is `{}`, so guard wrote `kill_tickets.json` **[]**, `exit_tickets.json` **[]**, `held_kills`/`held_exits` **[]**, `trail_moves` **[]**; `attention.json` {} (WMT/XLP/HD scored 94 today). Journal → account → broker reconcile: the 11:32 row (109,468.17) minus the TQQQ mark fall 44.48→43.535 (-321.30) and PLTR 145.95→145.92 (-3.00) plus cash +2.02 = 109,143.87. **Flags (owner orders, not touched):** (1) owner **ANT SELL 115 @90.50 (3314869)** is working with ANT qty 0 — a fill opens a naked short 115 (~$9.7k, 8.9% of eq) that no desk ticket can see or manage; (2) the entire book is owner hand trades, so a kill would emit **zero** tickets — the desk cannot flatten TQQQ/PLTR, the owner's resting sells do (TQQQ 340 @47.50 `3314785`, PLTR 100 @148.50 `3314945`); (3) TQQQ is -6.02% / -$947.92 against his 46.3235 entry, 3x and ~33.6% under its 200-day (65.52 on 11-16 bars) — owner rule is no stops, so flag only.
- Next: Executor has nothing to place at 12:15. Owner should cancel the naked ANT sell and decide on TQQQ (the only live risk); next guard slot 13:15 ET re-reads both positions.
- Blocked: nothing. Caveat: `data/bars` was absent and is now the 11-16 seed (stale); every guard mark came from the 12:15 snapshot, so no decision used stale bars.
- Evidence: `raw/cash_20261120_1215.json`, `raw/positions_20261120_1215.json`, `raw/quotes_20261120_1215.json`; `state/account.json` as_of 17:16:12Z; `state/snapshot.json` `_day` 2026-11-20 (163); `state/exit_tickets.json` [], `state/kill_tickets.json` [], `state/held_exits.json` [], `state/held_kills.json` [], `state/attention.json` {}; `state/state.json` last_check; broker orders 3314945/3314869/3314785/3314678/3314766; `state/journal/notes.jsonl` 17:2xZ risk guard row.

### 2026-11-24T14:00Z orchestrator (pre-market chain, 08:45 ET)
- Did: session setup (account-check --require-contest ok, paper 5829963), then Strategist refreshed MCP data (balances, 164-symbol snapshot, 30 klines, calendar, events) and reseeded+refreshed bars, scored catalysts, ran plan/put-scan/watchlist; Risk Officer independently reconciled broker vs journal and ran risk-check. **Executor skipped: `state/approved.json` is empty, nothing placeable. No orders placed this run.**
- Found: 29 symbols fresh to 2026-11-23, 135 still at 2026-11-16 and excluded (no decision used a stale bar). Semis gapped down again (NVDA -4.8%, MU -6.7%, AMD -5.1%) on a Korean memory selloff with defensives bid; SPY 722.29 close is 1.12% (0.47 ATR10) below its 200-day, so the dip sleeve is hard-blocked. Zero catalyst ideas reached 70; options unusable this week (no 5-9 DTE expiry: 27 Nov=3d, 4 Dec=10d). One core ticket, SPY 16 @722.65 (10%, calendar overlay for 25 Nov), **held by the owner gate** — approvals.json still reads 2026-11-20.
- Found: the book is **not** flat. Broker holds the owner's ANT 130 @83.70, SOXL 210 @38.051, TQQQ 190 @46.778 (23.6% of equity, all qty_avbl 0 with resting sells above market), matching account.json and owner_book.json after the Strategist's refresh. Equity 115,610.00 journal vs 115,531.32 broker = mark drift. Mode normal, day +0.34%, drawdown 0.
- Next: owner must add SPY to `state/approvals.json` for 2026-11-24 to act on the proposal (proposed hard stop ~670 / 20 Nov low 686.75 recommended before approval). Open interpretation recorded for the owner: literal D28 prose ("a new core long needs the close >= 1 ATR above its 200-day") reads against the pre-holiday calendar overlay ticket, though the gate is coded only on dip sleeves and catalyst.
- Evidence: `reports/suggestions/2026-11-24-pre-market.md`, `state/owner_suggestions.json`, `state/held_orders.json`, `state/rejected.json`, `state/approved.json` [], `state/plan.json`, `state/journal/notes.jsonl`.

### 2026-11-24T17:17Z risk officer (guard run, 12:15 ET)
- Did: refreshed `state/account.json` (as_of 17:16:08Z) and `state/snapshot.json` (28 names, 12:16:08Z) read-only
  from paper contest 5829963 via `sim_trade_cash_info`, `sim_trade_position_list` and `quote_market_snapshot`
  (raw payloads `raw/cash_20261124_1215.json`, `raw/positions_20261124_1215.json`,
  `raw/quotes_20261124_1215.json`); recorded the link (`link-check` ok, `quote_market_snapshot` 17:16:07Z);
  `account-check --require-contest` ok; ran `python -m ballast guard`; read today's broker order book. No orders
  placed, no approvals touched, no commit.
- Found (guard): **mode normal, no tickets.** Equity **$115,593.87** (cash 59,666.38 + frozen 16,917.68 + long MV
  39,009.80 = broker `total_asset` 115,593.868 to the cent), day P&L **+0.33%** vs 115,212.86, drawdown **-0.26%**
  from peak 115,890.16; the -2% soft, -3% daily and -6% drawdown lines are untouched. `kill_tickets.json` **[]**,
  `exit_tickets.json` **[]**, `held_kills` **[]**, `held_exits` **[]**, `trail_moves` **[]**, `catalyst_open` **{}**,
  `guided_open` **{}** — `catalyst_book.json` and `guided.json` are empty, so the desk holds nothing and there is no
  desk stop, target, ladder or trail action to take. `attention.json` written at 12:16 (`kind: manual_override`,
  `best_score: 0`, no 70+ setup).
- Found (book, owner hand trades — desk never touches): SOXL 400 @35.889 cost / 32.77 mark, mv $13,108 (11.3% eq),
  **-8.69% / -$1,247.60**, `qty_avbl` 400 so **no resting exit** (his SOXL sell 210 @40.50 was cancelled 10:29 ET);
  SNDK 120 @79 / 77.48, $9,297.60 (8.0%), -1.92%, all reserved by sell 120 @80.25; TQQQ 190 @46.778 / 46.08,
  $8,755.20 (7.6%), -1.49%, reserved by sell 190 @47.50; ANT 100 @75.94 / 78.49, $7,849 (6.8%), +3.36% (+$255),
  reserved by sell 100 @81.00. Gross 33.8% of equity; leveraged SOXL+TQQQ 18.9%. No stop exists on any of them
  (owner "no stops" rule) — SOXL is the one live, unprotected risk and a 3x semis name.
- Found (order flow / flags): all 18 owner orders today are extended-hours type 2. Working now: **TQQQ BUY 210 @44.50
  (3319942)** and **SNDK BUY 100 @75.00 (3319939)** placed 11:30-11:31 ET, below market, reserving the $16,845
  `hold`; if both fill the book is TQQQ 400 / SNDK 220 / SOXL 400 / ANT 100 (~56% gross). Trades today: NVDA in
  110 @154 / 80 @155 out 110 @159.07 (+$557.70) and a short 80 @162; ANT 130 @83.70 out 130 @85.812, bought 200
  @79.50; SNDK 120 @79; SOXL 230 @38.50 + 190 @33.50; TQQQ 210 @47. The broker position list is unchanged since
  the 11:15 refresh and is the authority for marks, but it does **not** fully reconcile to today's fills
  (SOXL +420 bought vs 400 held; ANT +200 bought vs 100 held after the 130 sale) and `owner_book.json` still
  records SOXL 210 / ANT 130 / SNDK 130 — owner-side ledger drift, recorded, no desk action.
- Next: Executor has nothing to place at 12:15 (no kill, no exit, no approval). 13:15 ET guard re-reads the four
  owner positions and the two resting AH buys; the 15:20 closing chain needs bars ingested before plan/risk-check.
- Blocked: none for the guard. Caveat: `data/bars` is absent in this checkout (`check-data` 164/164 missing), which
  the guard does not need (every mark came from the 12:16 broker read + snapshot) but the closing chain does.
- Evidence: `raw/*_20261124_1215.json`; `state/account.json` as_of 17:16:08Z; `state/snapshot.json` 28 names
  `_day` 2026-11-24; `state/kill_tickets.json` [], `state/exit_tickets.json` [], `state/held_kills.json` [],
  `state/held_exits.json` [], `state/attention.json` (12:16, manual_override, best_score 0); `state/state.json`
  last_check {equity 115,593.86, dd -0.0256, day +0.0331, normal}; broker orders 3319167-3319942 (18);
  `state/journal/notes.jsonl` 17:16:35Z risk guard + data-quality rows.

### 2026-11-25T14:05Z orchestrator (pre-market chain, 08:45 ET — STOPPED on data integrity)
- Did: session setup (`session-info` 25 Nov full session, pre-market; `account-check --require-contest` ok on paper
  5829963), then the Strategist refreshed MCP data (46-symbol snapshot, 40 of 165 bar files to 2026-11-24, calendar,
  events), scored two catalysts (DE short 96, XLV long 78), ran `plan` (0 core tickets, SPY 0.67 ATR under its
  200-day), `put-scan` and `watchlist`. **Chain stopped before risk-check; no orders anywhere.**
- Found (why stopped): broker cash/equity do not reconcile. 24 Nov close: cash 87,167.01, equity 115,999.90, book
  SNDK 100 / SOXL 380 / TQQQ 190. 25 Nov 08:49 ET: cash **125,403.82 (+38,236.81)**, equity **145,325.20
  (+29,325.30, +25.3%)**, book SNDK 20 / SOXL 380 / TQQQ 190. The only position change is 80 SNDK (~$5.8k) and the
  25 Nov order window returned 0 rows, so ~$32k of cash credit is unexplained. Corroborating broker anomalies:
  SNDK `cost_price` -1522.976 / `profit` 31,908.52, an order row with a 399.394 fill on a $72 stock, `max_power_long`
  270,725 (margin, which the desk does not model). Risk sizing, the 25% ceiling and the kill switches all key off
  equity, so nothing can be sized until this ties out.
- Found (also): `state/approvals.json` still reads day 2026-11-20, so every entry/exit is held at the owner gate by
  design; 125 of 165 symbols still carry 2026-11-16 bars (MDT, ADBE, T, SCHW, CASY, UBER, AAON, MCD, EMR, GM, ITT and
  all leveraged except TQQQ) and were excluded from every idea; no 5-9 DTE option expiry this week (27 Nov = 3 DTE).
  `reports/status.json` now carries the unreconciled equity (peak 145,325.20, day +25.28%, contest +45.3%) — the
  16:10 report run must verify against the broker before it publishes those numbers.
- Next: owner/desk must reconcile the $38,236.81 cash credit and the SNDK lot with the broker (order history for
  24 Nov is incomplete); re-score DE/XLV and re-size them on a reconciled equity (on ~116k they are ~49 DE / ~157
  XLV, not the 61/197 sized on 145.3k); then risk-check on a fresh `state/approvals.json` for 2026-11-25.
- Blocked: the two held catalyst tickets. `state/approved.json` is `[]` and the Executor has nothing to place.
- Evidence: `state/account.json` as_of 13:49:12Z, `state/journal/equity.jsonl` (24 Nov vs 25 Nov rows),
  `raw/cash_20261125_0850.json`, `raw/positions_20261125_0850.json`, `raw/orders_20261124_25_extract.json`,
  `state/catalyst_tickets.json` (DE, XLV), `state/rejected.json`, `reports/suggestions/2026-11-25-pre-market.md`,
  `state/journal/notes.jsonl` 14:05Z orchestrator row.

### 2026-11-25T15:00Z strategist (opening run, 09:50 ET)
- Did: reconciled the 24->25 Nov broker jump (no tie-out: DO NOT SIZE), refreshed 23 of 164 universe symbols to 2026-11-25 plus account/snapshot/calendar/events, re-scored DE and XLV (both discarded), wrote 1 idea -> `python -m ballast ideas` 1 ticket (XLP 94), ran `plan` / `put-scan` / `watchlist`, updated events.json and watchlist_notes.json.
- Found: zero filled order rows explain neither the +$38,236.81 cash credit nor SNDK 100->20; only three working SELLs exist (3320606 TQQQ 190@47.50, 3320607 SOXL 380@37, 3320619 SNDK 20@72, all cum_qty 0, created 23:26-23:28 ET). The 8-for-1 SNDK split (ex 20 Nov, 755.16->79.24) is real but would leave 12.5 shares, not 20, and never moves cash. Best-supported equity $105,864.51 (ledger cash 87,167.01 + the broker's 20 SNDK) to $111,410.91 (ledger cash + 100 SNDK); the broker's $144,140.19 is rejected. DE opened 590.00, printed 580.51 then 621.13 (last 612.08) - the 602 stop is breached; XLV printed 184.60 then 181.71 (182.52), back under its 20-day. XLP's 91.86-92.48 opening range is the only clean opening-range follow-through; semis OR shorts rejected as chasing.
- Next: owner reconciles the cash credit and the SNDK lot with moomoo, then writes state/approvals.json for 2026-11-25; on reconciled equity the XLP ticket must be re-sized to 286 sh (25% ceiling), not the 389 the scorer emitted on 144.1k. Re-check DE only if it loses 613.76/580.51 on volume.
- Blocked: 1 catalyst ticket, **re-emitted 15:15Z at 286 sh** (XLP BUY 286 @92.50, stop 91.78, target 93.22, $205.92 at risk = 0.19%, 24.95% of the $106,030.61 conservative base; the scorer's 389 was 25.0% of the inflated 144,140.19) held at the owner gate (approvals day 2026-11-20); core plan hard-blocked (SPY 2.1 ATR below its 200-day); 141 of 164 universe symbols still carry 2026-11-16 bars and were excluded from every idea (3 armed watchlist names EMR/GM/ITT are stale).
- Evidence: raw/quotes_20261125_0950.json, raw/cash_20261125_0950.json, raw/positions_20261125_0950.json, state/catalyst_tickets.json (XLP only), state/put_candidates.json (6 names, 4 on stale bars), state/watchlist.json, state/events.json, state/watchlist_notes.json, state/journal/ideas.jsonl (XLP parts 40/20/14/10/10 = 94).

### 2026-11-25T15:25Z orchestrator (opening chain, 09:50 ET - STOPPED on data integrity, 2nd run today)
- Did: session setup (`session-info` 25 Nov full session, market open 09:50 ET; `account-check --require-contest`
  ok on paper 5829963), then the Strategist re-read the broker, refreshed 23/164 universe symbols to 2026-11-25,
  re-scored DE (discarded, gap redeemed through the 602 stop) and XLV (discarded, back under its 20-day), and
  left one ticket: XLP BUY 286 @92.50 (opening_range_break, score 94, stop 91.78, target 93.22, $205.92 at risk).
  **Chain stopped before risk-check; no orders anywhere.**
- Found (why stopped, unchanged from 08:45): the 24->25 Nov jump still does not reconcile - cash 87,167.01 ->
  125,403.82 (+38,236.81) with SNDK 100 -> 20 and **zero filled order rows** between the two reads; a new
  intraday anomaly (cash read 95,784.83 with a 29,640.26 frozen bucket matching neither the working sells nor
  the equity jump). Broker equity 144,140.19 / 145,325.20 is rejected; the desk sizes off the conservative
  **$106,030.61** base (ledger cash 87,167.01 + broker's 20 SNDK + SOXL 380 + TQQQ 190 at 09:53 marks).
- Found (consequence to action): on that conservative base the day is **about -8.6%** against the 24 Nov close of
  116,003.70 - past the -3% day and -6% drawdown kill lines - while `state.json` still carries peak 145,325.20 and
  day +24.3% and the dashboard reports them. Mode, peak, day P&L and every kill figure must be recomputed after
  the owner reconciles and re-ingests. The desk holds nothing (the book is owner hand trades), so no kill/exit
  ticket was due; the owner's three working sells (TQQQ 47.50 / SOXL 37.00 / SNDK 72.00) are his.
- Next: owner must (1) reconcile the $38,236.81 credit and the SNDK lot with moomoo and re-ingest cash/positions,
  (2) write `state/approvals.json` for 2026-11-25 if he wants the XLP opening-range trade. Then risk-check on the
  reconciled equity, and re-emit the ticket only if it still fits the 25% ceiling on that base (286 sh = 24.95%).
  `/data/bars` was reseeded this run (164 present) but 141 names are still 2026-11-16-stale and excluded.
- Blocked: the XLP ticket is at the owner gate; `state/approved.json` is `[]` so the Executor had nothing to place.
- Evidence: `reports/suggestions/2026-11-25-opening.md`, `state/catalyst_tickets.json` (XLP 286 only),
  `state/journal/notes.jsonl` 15:25Z orchestrator row, `state/account.json` (unreconciled), `state/state.json`
  (invalid peak), `reports/status.json` + `reports/dashboard.html` (rebuilt, numbers still unreconciled).
