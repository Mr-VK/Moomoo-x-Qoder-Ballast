# Deck map — `deck/Ballast_Submission.pdf` (10 slides, light theme)

Built page by page in Qoder with the Presentations plugin. Story order: **summary → approach → results →
how others run it**. Every number below is the deck's own; they are all reproduced in `docs/RESULTS.md` and
`reports/deck_data.json`, and the judge-facing index is `SUBMISSION.md`.

| # | Slide | Says | Source of the numbers |
|---|---|---|---|
| 1 | Cover / summary | Third on the leaderboard by returns; 4 agents on the clock, 107 fills, 14 cloud deployments (9 scheduled), 1 dashboard per session, 122 tests, 5 skills, 1,808 Qoder credits | `docs/RESULTS.md`, `qoder/desk.yaml`, `tests/` |
| 2 | Playbooks and limits | 7 playbooks; 6 positions, 25% cap, R:R ≥ 2:1 (2.5:1 leveraged), soft −2% / daily kill −3% / drawdown kill −6%, 40 orders/day, 3% band, no margin, flat by 15:10 ET, score ≥ 70 | `config/active.yaml`, `ballast/risk.py` |
| 3 | Screening funnel | moomoo screens + quotes + news → idea score ≥ 70 → R:R ≥ 2:1 → Risk Officer shrink/veto → owner gate → Executor. 19 symbols, 51 of 158 orders killed at the gate, ≤ 25% ceiling, both directions | `state/journal/orders.jsonl`, broker order list |
| 4 | Sources | moomoo is the only source that could move an order; Finnhub and yfinance proven but unable to trade; EDGAR / Massive-Polygon / CBOE / Finviz / social researched, never wired | `docs/SOURCES.md` |
| 5 | Dashboard | one static file rebuilt after every session, broker-anchored, plain-language why, kill state on the face; live render is the 28 Nov broker read $153,901.02 (+53.90%) | `reports/dashboard.html`, `reports/status.json` |
| 6 | The options call | built for it (playbook, 2.5:1 floor, score gate, Forward-mode analyst) and declined it (no multi-leg field, no quote-grade chain, unverifiable leverage); 0 options executed | `config/active.yaml`, `docs/DECISIONS.md` |
| 7 | Per-session broker marks | 8 sessions, 6 green; bars are `total_asset` at each close: 100,000.00 / 99,136.06 / 107,910.25 / 111,083.84 / 115,212.86 / 148,129.99 / 149,456.85 / 154,350.67; +54.35% window, best +28.57%, worst −0.86%, SPY −0.56%, Calmar 18.1× | `reports/deck_data.json` |
| 8 | Iteration | 4 rewrites inside the window, 0 new market predictions: D28 sizing, D31 exits to the human, D32 entry location, D35 correlated-bet cap, D37 written approval gate, D38 whole-book visibility | `docs/DECISIONS.md` |
| 9 | Risk model | risk-first, fixed fraction, 2:1 by design, three hard kills; backtest tail on one basis (same 2,245 eight-session windows, desk vs SPY: −6% drawdown kill 12.4% vs 30.6% = **0.4×**, p05 DD −3.6% vs −6.1%, 49.4% vs 63.4% positive); the loss-cap breach on 25 Nov | `reports/backtest/gate_active.json`, `docs/RESULTS.md` |
| 10 | Run it | clone → seed-bars → backtest → bind-account → plan / risk-check / eod; `config/active.yaml` is the only file to edit | `QUICKSTART.md`, `docs/PORTING.md` |

This page is the outline the deck was built from. The narration for the talk is not part of this package.
