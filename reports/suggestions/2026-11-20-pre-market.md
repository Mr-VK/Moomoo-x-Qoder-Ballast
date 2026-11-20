# Owner suggestions — 2026-11-20 (Friday, pre-market 08:45 ET)

Prepared by: strategist. Status: **awaiting the owner's manual approval — nothing has been sent to the broker.**
Account 5829963, equity **$107,910.25**, cash $79,005.27, **0 positions**; $28,904.98 is frozen under the
owner's own working orders (NVDA, TSLA, TQQQ, ANT, SPCX — excluded from all desk suggestions).

Tape: risk-off AI/tech unwind (SPY 7th straight down day risk, VIX >30, 98.5% December hike odds);
SPY closed 715.87, **0.88 ATR below its 200-day**, so the core dip sleeve has no entries today.
Defensives are being bid (XLP +1.16%, XLV +0.57%, COST +1.35%, PEP +1.63%, WMT +1.4% pre-market).

| # | Symbol | Side | Playbook | Session / horizon | Entry (limit) | Stop | Target | Qty | % eq | R:R | Score |
|---|--------|------|----------|-------------------|---------------|------|--------|-----|------|-----|-------|
| 1 | WMT | long (stock) | catalyst_momentum | regular / swing | 127.60 | 124.73 | 130.47 | 211 | 24.9% | 1.00 | **94** |
| 2 | INTU | short (stock) | catalyst_momentum | regular / intraday | 281.50 | 288.40 | 276.33 | 95 | 24.8% | 0.75 | **86** |
| 3 | XLP | long (ETF) | catalyst_momentum | regular / swing | 90.75 | 89.16 | 92.34 | 297 | 25.0% | 1.00 | **84** |

All three cleared `python -m ballast ideas` at the 70 floor (94 / 86 / 84) — no override needed, no padding.
Money at risk: WMT $606 (0.56% eq), INTU $656 (0.61%), XLP $472 (0.44%).

**Portfolio note:** each is sized to risk_per_trade 0.75% and the 25% single-name ceiling, but the catalyst
sleeve caps gross at 30% of equity. At full size only about one fits. To hold all three, trim to ~10% each
(WMT 84, INTU 38, XLP 119) for 30% gross. Rank order 1 → 3 is my preference.

---

### 1. WMT long — buy 211 @ 127.60, stop 124.73, target 130.47 (score 94, R:R 1.0)

Walmart's FY27 Q3 (19 Nov pre-market) beat on revenue ($188.8B, +5.2%) and adj EPS ($0.65 vs $0.62) and
raised the full-year guide, yet the stock closed −1.0% into a risk-off tape. It is bid **+1.4% pre-market
(127.81 vs 126.04)** exactly while staples lead (XLP +1.16%, COST +1.35%, PEP +1.63% on 19 Nov), so the beat
and the rotation are finally being priced together. D28: entry is 3.2 ATR above the 200-day (118.67) and the
stop is 1.03 ATR — the gate passes with room. A defensive large cap with a fresh beat and a raised guide is
the cleanest long in this tape; if the open fades under 127.60 the limit simply does not fill.
Exit: bank 129.75 (+0.75R) or 130.47 (1R), stop 124.73, breakeven at +1R then 1.5 ATR trail; cut next
session if losing.
Sources: `state/events.json` 2026-11-19 WMT FY27 Q3 entry; `raw/quotes_20261120_0845.json`;
`news.futunn.com/post/1005178160000`.

### 2. INTU short — sell 95 @ 281.50, stop 288.40, target 276.33 (score 86, R:R 0.75)

Intuit guided FY revenue **below consensus** and confirmed the **Mailchimp sale**; the stock is −9.4%
pre-market (280.99 vs 310.02) and now trades under its 20-day (339.58), 50-day (317.25) and 200-day (345.97).
The plan is not to short the gap itself but to **sell a weak opening bounce at 281.50** — just above the
pre-market print — with a tight 0.5-ATR stop and the desk's 0.75R intraday bank at 276.33. Fresh, dated, hard
catalyst with a broken trend underneath it; worst case costs $656. Intraday only: hard flat by 15:10 ET.
Sources: `news.futunn.com/post/1005173477`; `benzinga.com/news/63460648`; pre-market print as above.

### 3. XLP long — buy 297 @ 90.75, stop 89.16, target 92.34 (score 84, R:R 1.0)

The AI/tech unwind is pushing money into consumer staples: XLP +1.16% on 19 Nov with SPY down a seventh day,
VIX above 30 and December hike odds at 98.5%, and XLP is 90.90 pre-market. Black Friday / Cyber Week retail
flow starts this week, which keeps the staples/retail tape supported. It is an **ETF** (uses no single-stock
slot), sits 4.1 ATR above its 200-day (84.20), and the 1-ATR stop risks only 0.44% of equity — the cheapest
way to be long the rotation while the tech book is under pressure.
Exit: 91.84 (+0.75R) or 92.34 (1R), stop 89.16, breakeven at +1R then 1.5 ATR trail.
Sources: `news.futunn.com/post/1005178160000`; `raw/quotes_20261120_0845.json` (XLP pre 90.90 vs 89.86).

---

### Rejected / excluded
- **Owner's symbols** (NVDA, TSLA, TQQQ, ANT, SPCX): owner has working orders; the desk never duplicates them.
- **Stale data** (T, TJX, SCHW, NEE, SAIA, GGG, BURL): last bar 2026-11-16 — not tradeable, excluded.
- **Index dip sleeve** (SPY, QQQ, DIA, IWM): SPY 0.88 ATR below its 200-day → no core entries.
- **Tech shorts** (META, MU, AMD, ORCL, INTC, PYPL): downtrending but the gap already happened; no dated
  catalyst today and shorting into a −4-6% pre-market is chasing.
- **Other defensives** (XLV, GILD, UNH, COST, PEP, SBUX): valid but no dated catalyst as strong as the three
  above; kept on the radar for a pullback entry.
