# Ballast — submission package

**Contest:** Moomoo × Qoder AI Trading Agent Challenge · **Account:** moomoo paper `5829963` (US, `market=100`)
**Trading window:** 17–27 Nov 2026 (7 sessions run, 26 Nov closed) · **Start balance:** $100,000
**Figures read:** 26 Nov 2026, 08:12 ET, straight from the broker (SIM order list + `total_asset`)
**Deliverables:** [`deck/Ballast_Submission.pptx`](deck/Ballast_Submission.pptx) (16 slides, speaker notes on every page) + this runnable package

---

## 1. The two-minute version

- Four Qoder Cloud Agents — Strategist, Risk Officer, Executor, Orchestrator — plus a read-only Forward-mode
  Analyst. One of them can place an order, and it may only place a ticket a human approved in writing.
- **Return: +17.40% fill-verified** over the sessions traded, against **SPY −2.15%**. The moomoo app reports
  **+49.46%**; slide 3 explains why we do not claim it.
- **Risk taken: −1.23%** worst intraday drawdown on a $100k book, worst losing session **−0.86%**, five of six
  sessions closed green, and every green session came *after* the first two lost money.
- **Breadth: 19 symbols, 128 tickets, 85 fills, 43 killed at the gate**, long and short, across index ETFs,
  single names and new listings. No single position above 25% of equity.
- **Process: the desk was rewritten four times inside the window** (D28–D32, D35, D37, D38). Every change was
  about sizing, entry location or who controls the exit — none was a new prediction.

---

## 2. Headline numbers, both bases

| Basis | Equity at 25 Nov close | Window return | Source |
|---|---|---|---|
| As the broker reports it | $149,456.85 | **+49.46%** | `total_asset` from `sim_trade_cash_info` |
| Fill-verified (what we claim) | $117,398.16 | **+17.40%** | broker value minus the $32,058.69 phantom SNDK credit |
| SPY, same dates | — | **−2.15%** | `spy_daily` in [`reports/deck_data.json`](reports/deck_data.json) |
| Alpha | — | **+19.5 pts** | verified return less SPY |

The difference is one record: 100 shares of SNDK priced at $399.394 against an all-time high of $294.30, on an
order (`3319677`) whose own `cum_qty` is 0. It is disclosed on the returns slide, in
[`docs/RESULTS.md`](docs/RESULTS.md) §4, and never spent in our own arithmetic.

---

## 3. Deck → judging criteria

| Criterion | Weight | Slides | Repo evidence |
|---|---|---|---|
| Risk-adjusted return | 25% | 3 two headlines, 4 per-session chart, 5 session table, 6 risk metrics | `docs/RESULTS.md` §2–3, `reports/deck_data.json` |
| Qoder & Cloud Agent usage | 30% | 1 cover, 2 judging map, 8 setup flow, 9 agent roster, 10 sources, 16 closing | `qoder/desk.yaml`, `qoder/analyst.json`, `qoder/skills/`, `scripts/qoder_deploy.py`, `tests/test_qoder.py`, `docs/QODER_BUILD.md` |
| Strategy & risk design | 30% | 7 diversification, 11 iteration arc, 12 playbooks and limits, 15 control page | `config/active.yaml`, `docs/SPEC.md`, `ballast/risk.py`, `docs/DECISIONS.md` |
| Reusability & documentation | 15% | 13 issues and fixes, 14 run-it-in-minutes, plus every page's speaker notes | `QUICKSTART.md`, `SKILLS.md`, `docs/PORTING.md`, `seed/`, `tests/`, `docs/RESULTS.md` |

---

## 4. What the organisers asked for, and where it is

> "a Qoder-generated presentation deck together with a runnable trading-agent package … strategy explanation,
> risk limits, a log of trading decisions, trade fills and results, and a demo showing what worked, what
> failed, and why."

| Required | Where |
|---|---|
| Qoder-generated deck | `deck/Ballast_Submission.pptx` — 16 slides built page by page in Qoder with the Presentations plugin, including the two native editable tables and speaker notes on every slide |
| Strategy explanation | slides 11–12 · `config/active.yaml` (`playbooks`, seven of them) · `docs/RESEARCH.md` |
| Risk limits | slide 12 (bottom strip) · `config/active.yaml` (`portfolio`, `risk`, `catalyst`) · `ballast/risk.py` |
| Log of trading decisions | `docs/DECISIONS.md` (D1–D38, dated) · `state/journal/ideas.jsonl` · `state/journal/notes.jsonl` |
| Trade fills | `state/journal/fills.jsonl` · `state/journal/orders.jsonl` · rebuilt from the broker's own order list in `docs/RESULTS.md` §5 |
| Results | `docs/RESULTS.md` · `reports/status.json` · `reports/summary.json` · `reports/daily/` |
| What worked / what failed / why | slides 11, 13, 15 · `state/journal/notes.jsonl` (vetoed and expired tickets) · `reports/backtest/gate_active.json` (`"pass": false` on three criteria) |
| Runnable package | `QUICKSTART.md` · `python -m pytest -q` · `seed/` daily bars so it plans with no broker connection |
| Live demo surface | `reports/dashboard.html`, `scripts/dash_server.py` (owner-side desk view with the approval queue) |

---

## 5. Re-running the numbers

Every figure in the deck is reproducible from committed files:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q                    # engine, risk, Qoder permissions, dashboard
python -m ballast gate                 # rewrites reports/backtest/gate_active.json
python -m ballast eod                  # rebuilds reports/status.json + dashboard
```

- Daily equity, both bases and per-session returns: `reports/deck_data.json`
- Order and fill counts (128 / 85 / 43 across 19 symbols): rebuilt from the broker's
  `sim_trade_history_order_list`, paged until `has_more: false` — not from our own journal, which re-bases
  cost after partial sells.
- Backtest figures quoted in the deck (502 simulated contest windows, 45.8% positive against SPY's 63.4%,
  Sharpe 0.45, max drawdown −18.7%): `reports/backtest/gate_active.json`.

---

## 6. The two things we got wrong, published anyway

1. **A $2,000 loss cap was breached on 25 Nov.** It was −$4,338 on an open basis at the prior close, reached
   its worst point of −$2,275 at 04:33 ET, and closed **+ $1,326.86 inside the limit**. The cause was a single
   380-share SOXL entry, and the reason it was visible at all is that shorts and `total_asset` were added to
   the dashboard the same morning (D38). Timeline: `docs/RESULTS.md` §6.
2. **We reported a return we could not defend, then corrected it.** The +49.46% figure comes from a broker
   field, not from fills. The desk now treats a broker field as a claim rather than a fact: a fill outside the
   instrument's own traded range is reported as a data error and excluded from our own arithmetic
   (`SKILLS.md` §2, `docs/RESULTS.md` §4).

---

## 7. Run this desk on your own account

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

Nothing reaches the broker until a person approves the ticket. That is the design, not a missing feature: the
moomoo paper API has no STOP order type, so an automated exit is a limit order nobody is watching.

---

## 8. Package contents

```
deck/Ballast_Submission.pptx   the 16-slide submission deck (editable, native tables, speaker notes)
docs/RESULTS.md                the audit document behind every number in the deck
docs/DECISIONS.md              D1–D38, dated, with the owner's input recorded verbatim where it changed us
docs/{PRD,SPEC,AGENTS,SOURCES,RESEARCH,PORTING,JUDGING}.md
QUICKSTART.md                  the 15-minute path from clone to first plan
SKILLS.md                      shared memory: the non-negotiables every agent loads
config/active.yaml             universe, position limits, three kill levels, seven playbooks
ballast/                       strategy, risk, orders, MCP ingest, backtest, reports, CLI
qoder/                         desk.yaml (4 agents, 5 skills), role skills, deploy manifests
scripts/                       qoder_deploy.py, qoder_forward.py, dash_server.py
state/journal/*.jsonl          append-only audit trail: ideas, orders, fills, equity, notes
reports/                       daily reports, status.json, dashboard.html, backtest gates
seed/                          recent daily bars so the desk plans without any data dependency
tests/                         engine, risk, limits, playbooks, Qoder permissions, dashboard
```

`data/` and `raw/` are gitignored: they hold raw broker payloads. No credentials, tokens or account URLs are
in this repository.

---

## 9. What is deliberately not claimed

- No edge on market direction. The backtest says so (45.8% of windows positive against SPY's 63.4%), and the
  realised reward:risk was 0.66 against a designed 2.0 — which is why exits moved to the human.
- No fully autonomous trading. Orders require a written approval per session; the ledger proves it, and the
  contest rule is `docs/DECISIONS.md` D34 and D37.
- No live capital, no margin, no penny stocks, no HFT, no short premium.
- Paper results, a 7-session window and a stock list chosen in Nov 2026 (survivorship-biased). Nothing here is
  investment advice, and a copy of this desk can lose money.
