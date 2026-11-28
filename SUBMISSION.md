# Ballast — submission package

**Contest:** Moomoo × Qoder AI Trading Agent Challenge · **Account:** moomoo paper `5829963` (US, `market=100`)
**Trading window:** 17–27 Nov 2026 (8 sessions run, 26 Nov closed) · **Start balance:** $100,000
**Figures read:** 27 Nov 2026 13:26 ET for the session close and 28 Nov 04:01 ET for the carry, straight from
the broker (`sim_trade_cash_info` + `sim_trade_position_list` + `sim_trade_history_order_list`)
**Deliverables:** [`deck/Ballast_Submission.pdf`](deck/Ballast_Submission.pdf) (10 slides, light theme, exported from the deck built in Qoder; the timed
speaker notes are transcribed in [`docs/DECK.md`](docs/DECK.md)) + this runnable package

---

## 1. The two-minute version

- Four Qoder Cloud Agents — Strategist, Risk Officer, Executor, Orchestrator — plus a read-only Forward-mode
  Analyst. One of them can place an order, and it may only place an order a human approved in writing.
- **Return: +54.35% on the broker's own marks** over the eight sessions traded ($100,000 → $154,350.67),
  against **SPY −0.56%**. Reported on a second basis too: **+22.29% fill-verified** — see §2.
- **Risk taken: −1.23%** worst intraday drawdown on a $100k book, worst losing session **−0.86%**, six of eight
  session closes green, and every green session came *after* the first two.
- **Breadth: 19 symbols, 158 orders, 107 fills, 51 killed at the gate**, long and short, across index ETFs,
  single names and new listings. No single position above 25% of equity.
- **Process: the desk was rewritten four times inside the window** (D28–D32, D35, D37, D38). Every change was
  about sizing, entry location or who controls the exit — none was a new prediction.
- **Qoder usage:** 4 agents, 5 shared skills, 14 cloud deployments (9 on a schedule), a dashboard the desk
  rebuilds every session, 122 tests green · **1,808 Qoder credits used.**

---

## 2. Headline numbers, both bases

| Basis | Equity at the 27 Nov close | Window return | Source |
|---|---|---|---|
| As the broker reports it (deck slide 7) | $154,350.67 | **+54.35%** | `total_asset` from `sim_trade_cash_info`, read 13:26 ET after the 13:00 half-day close |
| Fill-verified | $122,291.98 | **+22.29%** | broker value less the $32,058.69 SNDK mark that has no fill behind it |
| SPY, same dates | — | **−0.56%** | `spy_daily` in [`reports/deck_data.json`](reports/deck_data.json) (17 Nov close → 27 Nov close) |
| Alpha | — | **+22.9 pts** | verified return less SPY |
| Carry into the weekend | $153,901.02 | +53.90% | 28 Nov 04:01 ET re-read; three shorts left open, no cover order filled |

The two bases differ by one record: 100 shares of SNDK marked at $399.394 against an all-time high of $294.30,
on an order (`3319677`) whose own `cum_qty` is 0. Both numbers are on the books; we spend neither against the
other, and every risk statistic in §3 is computed on the fill-verified series. Full derivation:
[`docs/RESULTS.md`](docs/RESULTS.md) §"The 32 points between the two headlines".

---

## 3. Risk-adjusted return, and how each figure is computed

| Metric | Value | Where |
|---|---|---|
| Window return, broker marks | +54.35% | slide 7 (big number) |
| Window return, fill-verified | +22.29% | slide 7 (footnote) |
| Best / worst session | +28.57% / −0.86% on broker marks; +8.85% / −0.86% verified | slide 7 |
| Green closes | 6 of 8 bars (1 red, 1 flat open) | slide 7 |
| Calmar (return ÷ max DD) | 18.1× | slide 7 |
| Alpha vs SPY | +22.9 pts (SPY −0.56%) | slide 7 |
| Max drawdown, closes / intraday | −0.86% / −1.23% | `docs/RESULTS.md` §Risk-adjusted return |
| Mean session return / σ | +2.96% / 3.15% | `docs/RESULTS.md` |
| Information ratio, per session / window | 0.94 / 2.48 | `docs/RESULTS.md` |
| Risk method | risk-first, fixed fraction, 2:1 floor, three kill levels | slide 9 |
| Backtest tail | same 2,245 eight-session windows, desk vs SPY: −6% drawdown kill in 12.4% vs 30.6% (0.4×); p05 DD −3.6% vs −6.1%; 49.4% positive vs 63.4% | slide 9 |
| Loss-cap breach | 25 Nov: cap $2,963, deepest −$4,338 (−2.93%) at 11:12 ET, inside by 12:08, closed +$1,326.86 | slide 9 |

Derivations and the order census: [`docs/RESULTS.md`](docs/RESULTS.md) · machine-readable:
[`reports/deck_data.json`](reports/deck_data.json).

---

## 4. Deck → judging criteria

| Criterion | Weight | Slides | Repo evidence |
|---|---|---|---|
| Risk-adjusted return | 25% | 7 per-session broker marks, 9 the risk model and backtest evidence, 1 cover | `docs/RESULTS.md`, `reports/deck_data.json` |
| Qoder & Cloud Agent usage | 30% | 1 cover, 5 dashboard, 3 screening funnel, 8 iteration arc, 4 which source could move an order, 10 the clone path | `qoder/desk.yaml`, `qoder/analyst.json`, `qoder/skills/`, `scripts/qoder_deploy.py`, `tests/test_qoder.py`, `docs/QODER_BUILD.md` |
| Strategy & risk design | 30% | 2 playbooks and limits, 3 screening gates, 6 options call, 8 iteration arc, 9 risk method | `config/active.yaml`, `docs/SPEC.md`, `ballast/risk.py`, `docs/DECISIONS.md` |
| Reusability & documentation | 15% | 10 run-it-in-minutes, 5 the published dashboard, speaker notes on every page | `QUICKSTART.md`, `SKILLS.md`, `docs/PORTING.md`, `seed/`, `tests/`, `docs/RESULTS.md` |

Deck order is a story: summary (1) → approach (2–6) → results (7–9) → how others run it (10).

---

## 5. What the organisers asked for, and where it is

> "a Qoder-generated presentation deck together with a runnable trading-agent package … strategy explanation,
> risk limits, a log of trading decisions, trade fills and results, and a demo showing what worked, what
> failed, and why."

| Required | Where |
|---|---|
| Qoder-generated deck | `deck/Ballast_Submission.pdf` — 10 slides built page by page in Qoder with the Presentations plugin, including a native playbooks-and-limits table; the speaker notes, timed for a five-minute talk, are transcribed per slide in `docs/DECK.md` |
| Strategy explanation | slides 2, 3, 6 and 8 · `config/active.yaml` (`playbooks`, seven of them) · `docs/RESEARCH.md` |
| Risk limits | slides 2 and 9 · `config/active.yaml` (`portfolio`, `risk`, `catalyst`) · `ballast/risk.py` |
| Log of trading decisions | `docs/DECISIONS.md` (D1–D38, dated) · `state/journal/ideas.jsonl` · `state/journal/notes.jsonl` |
| Trade fills | `state/journal/fills.jsonl` · `state/journal/orders.jsonl` · rebuilt from the broker's own order list in `docs/RESULTS.md` |
| Results | `docs/RESULTS.md` · `reports/status.json` · `reports/summary.json` · `reports/deck_data.json` · `reports/daily/` |
| What worked / what failed / why | slides 5, 8, 9 · `state/journal/notes.jsonl` (vetoed and expired orders) · `reports/backtest/gate_active.json` (`"pass": false` on three criteria) |
| Runnable package | `QUICKSTART.md` · `python -m pytest -q` (122 passed) · `seed/` daily bars so it plans with no broker connection |
| Live demo surface | `reports/dashboard.html`, `scripts/dash_server.py` (owner-side desk view with the approval queue) |

---

## 6. Re-running the numbers

Every figure in the deck is reproducible from committed files:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q                    # engine, risk, Qoder permissions, dashboard: 122 passed
python -m ballast gate                 # rewrites reports/backtest/gate_active.json
python -m ballast eod                  # rebuilds reports/status.json + dashboard
```

- Daily equity, both bases and per-session returns: `reports/deck_data.json`
- Order and fill census — **158 orders, 107 fills, 51 cancelled or expired across 19 symbols** — comes from the
  broker's own `sim_trade_history_order_list`, paged until `has_more: false`, not from our journal.
- Backtest figures quoted on slide 9, all on the same 2,245 eight-session window basis so desk and SPY are
  like-for-like: 49.4% positive vs SPY's 63.4%, −6% drawdown kill in 12.4% of the desk's windows vs 30.6% of
  SPY's, p05 drawdown −3.6% vs −6.1%. Run-level Sharpe 0.45 and max drawdown −18.7%; the 502-window contest
  sample (`contest_simulation`) gives 45.8% positive. All in `reports/backtest/gate_active.json`.

---

## 7. Two disclosures

1. **A broker mark we do not spend.** The 24 Nov `total_asset` step carries a 100-share SNDK position priced
   above the instrument's all-time high on an order whose `cum_qty` is 0. It is worth 32 percentage points of
   the reported return, so the fill-verified series ($122,291.98 / +22.29%) is published next to it. Nothing in
   this package uses the phantom value as earned return: `docs/RESULTS.md` §"The 32 points between the two headlines".
2. **One loss-cap breach, on the day the tape gapped.** The owner's allowance is 2% of the day's equity floor —
   $2,962.60 off the 24 Nov close, not a flat $2,000. The 25 Nov deepest mark was −$4,338.41 (−2.93%) at 11:12
   ET, back inside the limit by 12:08, closing +$1,326.86. A limit-only book in a gap is the cause: the SIM
   account exposes no STOP order type, which is why exits are human-approved. Timeline:
   `docs/RESULTS.md` §"Loss cap".

The three short positions open at the 27 Nov close (SNDK −240, SPCX −100, ANT −280) carried into the weekend
against tape that ran +15.9% / +4.8% / +11.0%; all three cover orders expired unfilled at 20:01 ET. That is the
state the desk was left in, not a settled result: `docs/RESULTS.md` §"The book the contest ended with".

---

## 8. Run this desk on your own account

```bash
git clone https://github.com/Mr-VK/Ballast.git && cd Ballast
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m ballast seed-bars && python -m ballast check-data
open config/active.yaml          # universe, position ceiling, three kill levels, reward floor
python -m ballast backtest --start 2016-01-01 && python -m ballast gate
python -m ballast bind-account --account-id <PAPER_ID> --market 100 --account-type 1 \
  --title "<paper title>" --equity 100000 --cash 100000 --contest
python -m ballast plan && python -m ballast risk-check && python -m ballast eod
```

Nothing reaches the broker until a person approves the order. That is the design, not a missing feature: the
moomoo paper API has no STOP order type, so an automated exit is a limit order nobody is watching.

---

## 9. Package contents

```
deck/Ballast_Submission.pdf    the 10-slide submission deck, in story order: summary (1) · approach — playbooks, screening, sources, dashboard, options call (2-6) · results — broker marks, iteration, risk model (7-9) · run it yourself (10) (light theme, editable, timed speaker notes)
docs/RESULTS.md                the audit document behind every number in the deck
docs/DECISIONS.md              D1–D38, dated, with the owner's input recorded verbatim where it changed us
docs/{PRD,SPEC,AGENTS,SOURCES,RESEARCH,PORTING,JUDGING,DECK}.md
QUICKSTART.md                  the 15-minute path from clone to first plan
SKILLS.md                      shared memory: the non-negotiables every agent loads
config/active.yaml             universe, position limits, three kill levels, seven playbooks
ballast/                       strategy, risk, orders, MCP ingest, backtest, reports, CLI
qoder/                         desk.yaml (4 agents, 5 skills), role skills, deploy manifests
scripts/                       qoder_deploy.py, qoder_forward.py, dash_server.py
state/journal/*.jsonl          append-only audit trail: ideas, orders, fills, equity, notes
reports/                       daily reports, status.json, dashboard.html, deck_data.json, backtest gates
seed/                          recent daily bars so the desk plans without any data dependency
tests/                         engine, risk, limits, playbooks, Qoder permissions, dashboard (122)
```

`data/` and `raw/` are gitignored: they hold raw broker payloads. No credentials, tokens or account URLs are
in this repository.

---

## 10. What is deliberately not claimed

- No edge on market direction. The backtest says so — 49.4% of windows positive against SPY's 63.4% (45.8%
  on the 502-window contest sample) — and the realised reward:risk was 0.66 against a designed 2.0, which is
  why exits moved to the human.
- No fully autonomous trading. Orders require a written approval per session; the ledger proves it, and the
  contest rule is `docs/DECISIONS.md` D34 and D37.
- No options executed, no live capital, no margin, no penny stocks, no HFT, no short premium.
- Paper results, an 8-session window and a stock list chosen in Nov 2026 (survivorship-biased). Nothing here is
  investment advice, and a copy of this desk can lose money.
