# Ballast strategist — pre-market, 2026-11-24

Session: pre-market 08:45–09:25 ET. Open 09:30 ET. Thanksgiving week (25 Nov pre-holiday, 26 Nov closed, 27 Nov half day 13:00 ET).
Account 5829963 (contest, market 100), equity $115,610.00, cash $88,247.03, long MV $27,356.00.
Desk placed nothing and approved nothing. Every entry is owner-gated (`execution.require_owner_approval: true`).

## Data freshness

`python -m ballast check-data`: 164 symbols present, 0 missing — **29 fresh (last bar 2026-11-23), 135 stale (last bar 2026-11-16)**.

Fresh: AMD, AMZN, AVGO, BURL, CVS, DIA, DKS, FAS, GLD, IWM, MU, NVDA, QQQ, SPY, TECL, TLT, TNA, TQQQ, UNH, UPRO, WMT, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY.

Stale: everything else in the 165-name universe. **No idea, ticket or size in this run depends on a stale bar.** The one plan ticket is SPY (fresh, 505 rows). DIA adjusted/unadjusted history is inconsistent (~1–3% ATR/SMA error); DIA is not a candidate.

## Tape

The 23 Nov snapback is being given back pre-market. 08:4x ET: SPY 713.69 −1.19%, QQQ 637.53 −2.07%, IWM −0.82%, DIA −0.62%, XLK 157.52 −2.99% (TECL −8.73%, TQQQ −6.19%, UPRO −3.75%). Semis gap down again — NVDA −4.81%, MU −6.73%, AMD −5.10%, AMAT −5.07%, AVGO −4.22%, QCOM −2.89% — on a Korean memory selloff (KOSPI −3.25%). Defensives bid: XLV +0.62%, XLP +0.67%, XLE +0.40%, TLT +0.29%, JNJ +1.10%, ABBV +0.95%, MRK +0.96%, LLY +0.86%, CVS +0.82%.

SPY closed 722.29, **0.44 ATR below its 200-day (730.47)** → core dip sleeve hard-blocked. No US macro prints today. Pre-holiday volume thinning is a real execution cost: gaps do not retest, spreads widen.

## Ideas: 0 submitted, 0 scored

`python -m ballast ideas` → `{"scored": [], "tickets": []}`. Nothing cleared the gates honestly, so nothing was padded in (`state/ideas.json` = `[]`, `state/catalyst_tickets.json` = `[]`).

Candidates examined and rejected:

| Symbol | Real catalyst | Why it failed |
|---|---|---|
| DKS | Q3 beat + FY raise, pre +12.76% to 150.72 | 133.67 is **7.80 ATR below** its 200-day (185.36) → long rejected by `long_min_cushion_atr: 1.0`; cannot short a +13% gap; no 5–9 DTE option |
| BURL | In-line EPS, sales miss, soft Q4 guide, +$750M buyback, pre +1.63% | 5.94 ATR below 200-day (303.22) → long rejected; `gap_fill_fade` short is regular-session `entry_after 09:45` and the gap already faded to +1.6% |
| CVS | 23 Nov CMS/Medicare short thesis, no fresh catalyst today, pre +0.82% | Needs an 80.3–80.4 failed retest; no 5–9 DTE option this week |
| NVDA / MU / AMD / TECL | Korean memory selloff | Below 200-day, no clean short structure after a +31%/+19% snapback, no 5–9 DTE options |

`put-scan` returned 12 breakdown/weak-bounce names (TLT, T, TJX, SCHW, NVDA, CASY, AAON, MCD, MU, XLK, XLU, NEE). **Options are unusable this week:** 27 Nov is 3 DTE, 4 Dec is 10 DTE — neither is inside the 5–9 DTE window, so every long-premium candidate is untradeable.

## Plan output: one ticket

`python -m ballast plan` → weights `{SPY: 0.10}`, reason `pre-holiday hold into 2026-11-25`, risk_scale 1.0, missing_data `[]`.

| Ticket | Side | Qty | Limit | Est value | Sleeve | Playbook |
|---|---|---|---|---|---|---|
| 2026-11-24-SPY-47c466 | BUY | 16 | 722.65 | $11,556.64 | core (calendar overlay) | calendar_overlay |

- SPY pre 713.69 → a 722.65 limit fills at the open near 713–714, better than plan basis. Do not raise the limit.
- Proposed exit: hold through 25 Nov and be out by the 25 Nov close (2-session max, before the holiday). Risk stop 3 ATR below fill (~659) ≈ 0.77% equity at 10% weight.
- No dip tickets: SPY below its 200-day, `require_benchmark_uptrend: true` keeps the sleeve off.
- Owner action: add SPY to `state/approvals.json` for day `2026-11-24` to make it executable. Approvals still read `2026-11-20` (TSLA, SPCX, NVDA, ANT, TQQQ) — stale.

## Owner book vs broker (flag)

Broker truth: **3 positions — ANT 130 @83.70, SOXL 210 @38.051, TQQQ 190 @46.778**, all with `qty_avbl 0` (resting owner sells). Not flat as briefed. `state/owner_book.json` refreshed to broker truth; these symbols (plus NVDA) are excluded from all desk ideas.

## Evidence

- `raw/cash.json`, `raw/positions.json`, `raw/quotes.json` (56 snapshots, pre-market fields), `raw/calendar.json`, `raw/<SYM>_klines.json` (30 files)
- `data/bars/*.csv`, `state/account.json`, `state/snapshot.json`, `state/calendar.json`, `state/events.json`, `state/watchlist_notes.json`, `state/put_candidates.json`, `state/watchlist.json`
- `state/ideas.json`, `state/catalyst_tickets.json`, `state/plan.json`, `state/tickets.json`, `state/owner_suggestions.json`
