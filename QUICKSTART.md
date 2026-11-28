# Ballast quickstart

Ballast is a **paper-trading desk** for US stocks and ETFs. A rule-based core buys short-term pullbacks
in liquid large/mid caps; a scored catalyst sleeve takes selected news/event trades; an independent risk
layer can only shrink or veto. It runs on a moomoo **paper** account through MCP and can be operated by
Qoder Cloud Agents or by hand with the commands below.

This is not investment advice. Paper and backtest results do not predict live results. The goal is a
repeatable, risk-controlled process, not a guaranteed return.

## What you need

- macOS or Linux, Python 3.11+.
- A moomoo account with MCP/OpenAPI access and a **paper** trading account.
- A Qoder account if you want the agents and the dashboard (optional for the CLI).
- About 15 minutes for the first run.

## 1. Install

```bash
git clone https://github.com/Mr-VK/Ballast.git
cd Ballast
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
```

You should see `122 passed` (or more as tests are added).

## 2. Get daily bars

The live desk needs daily bars for the universe. Use the shipped seed if it is present:

```bash
python -m ballast seed-bars
python -m ballast check-data
```

If the seed is not present, put one CSV per symbol in `data/bars/` (columns: date, open, high, low,
close, volume) or ingest raw MCP klines:

```bash
python -m ballast ingest-bars --symbol SPY --raw raw/SPY_klines.json
```

The Qoder cloud cannot reach Yahoo Finance; live planning must use MCP or the seed.

## 3. Choose your universe and limits

Open `config/active.yaml`. The main knobs:

| Knob | What it does |
|---|---|
| `universe.stocks` | The stock list for the dip-buy core |
| `portfolio.max_positions` | Open positions allowed at once (Active: 6) |
| `portfolio.max_position_pct` | Single-position ceiling (Active: 25%) |
| `dip_sleeves[*].weight` | Slice size per slot (Active: 15% for the 3 stock and 2 ETF slots) |
| `dip_sleeves[*].max_positions` | Slots per sleeve (Active: 3 stocks + 2 ETFs) |
| `portfolio.use_ballast` | Parking sleeve (Active: false, idle money stays in cash) |
| `risk.daily_soft_stop` / `daily_kill` / `drawdown_kill` | The three kill levels |
| `catalyst.min_score` | Minimum score to take a catalyst trade (Active: 70) |
| `catalyst.min_reward_risk` | Reward:risk floor (Active: 2.0; 2.5 for leveraged/options) |
| `catalyst.risk_per_trade` | Equity risked per catalyst trade |
| `catalyst.flat_by_et` | No new intraday entries after this time |

Keep the defaults for the contest. Change them only if you understand the trade-off.

## 4. Test the strategy before risking anything

```bash
python -m ballast backtest --start 2016-01-01
python -m ballast gate
```

`gate` writes `reports/backtest/gate_active.json` and the contest-window table. Read the risk metrics,
not just the return. The Active profile targets a higher return and accepts a lower Sharpe than the
conservative profile; the catalyst sleeve has no historical intraday backtest.

## 5. Connect your paper account

Ask MCP for the paper account list and confirm the account is US (`market=100`), type 1 or 2, and the
title contains "paper". Then bind it:

```bash
python -m ballast bind-account \
  --account-id <YOUR_PAPER_ACCOUNT_ID> \
  --market 100 --account-type 1 \
  --title "<your paper account title>" \
  --equity <STARTING_EQUITY> --cash <STARTING_CASH> \
  --contest
```

Ingest a fresh account snapshot and quotes from MCP (the raw JSON files are produced by the Strategist;
keep them in `raw/`, which is gitignored):

```bash
python -m ballast ingest-account --cash raw/cash.json --positions raw/positions.json --snapshot raw/quotes.json
python -m ballast ingest-snapshot --raw raw/quotes.json
python -m ballast ingest-calendar --raw raw/calendar.json
python -m ballast account-check --require-contest
```

`account-check` must print `"ok": true`. If it does not, stop and read the `problems` list.

## 6. Run a day

```bash
python -m ballast session-info        # is today a session? when is the plan?
python -m ballast status              # binding, risk state, latest plan
python -m ballast plan                # target weights + orders
python -m ballast risk-check          # approve/shrink/veto
python -m ballast guard               # intraday kills/stops/flat-by
python -m ballast eod                 # daily report + status.json
```

The CLI produces the orders. The **Executor** places them through the moomoo MCP as paper LIMIT orders,
tagging each with its order id, and then reconciles fills. The Qoder deployments run the same steps in
the scheduled chain.

To stop new risk immediately:

```bash
python -m ballast stop
python -m ballast status              # stop_file should be true
```

To resume:

```bash
python -m ballast resume
```

## 7. Switch accounts later

Changing the paper account is one binding change, not a strategy change:

```bash
python -m ballast bind-account --account-id <NEW_ID> --market 100 --account-type 1 \
  --title "<title>" --equity <EQUITY> --cash <CASH> --contest
python -m ballast ingest-account --cash raw/cash.json --positions raw/positions.json --snapshot raw/quotes.json
python -m ballast account-check --require-contest
```

The old journal is archived under `state/archive/`. The new account starts a clean contest journal; do
not copy old state files into it.

## 8. Where to look

| What | Where |
|---|---|
| Live account, equity, positions, mode, orders | `reports/status.json` and `reports/dashboard.html` (rebuild with `python -m ballast dashboard`) |
| Daily Markdown report | `reports/daily/<date>.md` |
| Every decision, idea, order, fill, risk event | `state/journal/*.jsonl` |
| Backtest and gate output | `reports/backtest/` |
| Why a choice was made | `docs/DECISIONS.md` |
| What the desk decided, and when | `docs/DECISIONS.md` |

## 9. Safety rules

- **Paper only.** Never enable live `trading_order_*` or crypto order tools.
- **Only the Executor places orders.** The Risk Officer writes kill/exit orders; the Orchestrator hands them
  to the Executor; every other agent is read-only.
- **No margin, no penny stocks, no HFT.**
- **No secrets in the repo.** The GitHub token stays in the password manager; `.env`, `data/` and `raw/`
  are gitignored.
- **No trade on stale data.** If the benchmark has no current-session bar, stop.
- **No guarantee.** The process is standardized; the return is not.

## 10. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `stale data: SPY last bar ...` | No current-session quote | Ingest a fresh MCP snapshot or wait for the next session |
| `no state/moomoo.json binding` | Account not bound | Run `bind-account` |
| `no state/account.json` | No account snapshot | Run `ingest-account` |
| `account snapshot is for X, binding is Y` | Wrong or stale payload | Re-ingest the correct account |
| `no daily bars` / `check-data` missing | Seed or ingest missing | Install the seed or ingest bars |
| Order rejected: `price band` | Limit too far from the last price | Re-price inside 3% |
| Order rejected: `cash after trade...` | Cash floor or gross cap | Shrink the order or sell first |
| Rate limit / code `-11` | Too many MCP calls | Back off; never auto-retry an order |
| Dashboard stale | The last step did not write `status.json` | Check the agent log and rerun `eod` |

## 11. Read next

- `SKILLS.md`: the decisions and non-negotiables.
- `docs/PRD.md`: what the product is and how it is judged.
- `docs/SPEC.md`: the build contract and data shapes.
- `docs/AGENTS.md`: who does what.
- `docs/PORTING.md`: how the repo maps to Qoder.
