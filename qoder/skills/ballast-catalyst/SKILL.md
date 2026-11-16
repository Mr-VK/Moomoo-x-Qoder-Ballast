---
name: ballast-catalyst
description: Strategist playbook for Ballast catalyst trades. How to find news, opening-range, earnings and theme setups in liquid US stocks/ETFs/options, write them as scored ideas, and let `ballast ideas` decide (70+ only).
version: 1.0.0
---

# Catalyst trades (Ballast Active)

Goal: a few high-quality trades a day with a clear stop and take-profit, on top of the rule-based dip-buy core.
Every idea is scored 0-100 by `python -m ballast ideas` (formula in `ballast/catalyst.py`); only 70+ is traded.
You propose; the score, the Risk Officer and the limits decide. Never pad an idea to reach 70.

## Rules that never bend
- Liquid names only: price $5+ (no penny stocks), 20-day average dollar volume $50M+. Prefer mega caps and
  index/sector ETFs. Leveraged ETFs are allowed (smaller cap per trade). No margin beyond cash.
- Every idea has an entry, a stop and a target. Reward:risk at least 1.5, aim for 2+. Stop 0.5-2 x ATR(10).
- Holding: `intraday` (closed by 15:45 ET) or `swing` (at most 2 sessions). Nothing longer.
- Options: single-leg calls/puts only, 1-2 day expiry, near the money, only for a strong dated catalyst
  (strength 3). Premium paid is the whole risk (max 1% of equity per trade). Exit at -50% or +100% premium.
- Shorts: only liquid large caps or inverse ETFs, only with a bearish catalyst and a downtrend.
- Max 5 ideas per run; 0 is a fine answer when nothing is clean.

## Where ideas come from (by run)
| Run (ET) | Look for |
|---|---|
| Pre-market 08:45 | Overnight headlines on the theme radar; earnings gaps; pre-market movers with volume. `session: "pre"` |
| Opening 09:50 | Opening range (first 15 min high/low) breaks on movers; gap-and-go vs gap-fill; prior-day high/low breaks |
| Midday 12:30 | Bull/bear flags after a morning trend; sector rotation; news since the open |
| Closing 15:20 | Swing into next day for a dated catalyst (earnings after the close, Black Friday); `horizon: "swing"` |

Theme radar (headline keywords that moved liquid names this month): Anthropic IPO (watch listed AI names and
cloud partners: AMZN, GOOGL), OpenAI, SpaceX / Musk (TSLA), xAI, Trump / tariffs, NVDA earnings (18 Nov after the
close: NVDA, AMD, AVGO, SMCI, SOXL, QQQ), Black Friday retail (27 Nov: WMT, AMZN, TGT, COST, BBY, XRT), macro (CPI,
PPI, FOMC minutes 18 Nov). A headline only counts if a liquid ticker is named and price/volume confirm it.

Evidence from earlier research (owner's intraday study, 123 days of 1-minute data): an opening-range breakout by
10:00 ET (15-min range, 1% stop, 0.7% trailing exit after +1%) was positive only on TSLA (+2.6% over 93 trades,
59% winners); NVDA, AMD, META, AAPL, AMZN, QQQ and others lost. So: opening-range ideas on TSLA get normal size;
on other names they need a real catalyst to score. Which headline matters beats how many headlines.

## How to research quickly (keep tool calls few)
1. `news_search` and `quote_economic_calendar_hot` (moomoo), plus 1-3 WebSearch queries on the theme radar.
2. For candidates: `python -m ballast fetch --years 1 --symbols A B C` (daily bars), then today's price from
   `python -m ballast snapshot` output or moomoo `quote_cur_kline` (ktype 1 = 1-minute bars for the opening range).
3. Write `state/ideas.json`:
```json
[{"id": "2026-11-17-TSLA-orb", "symbol": "TSLA", "side": "long", "instrument": "stock",
  "entry": 351.2, "stop": 347.6, "target": 358.4, "horizon": "intraday", "session": "regular",
  "catalyst": "Opening-range break on SpaceX valuation headline, 2x average volume",
  "catalyst_strength": 2, "sources": ["https://..."]}]
```
   Option example: add `"instrument": "option", "option_symbol": "NVDA261120C190000", "option_premium": 3.10`
   (entry/stop/target stay on the underlying for the score). `catalyst_strength`: 0 none, 1 generic news,
   2 specific named catalyst with price/volume confirmation, 3 dated hard catalyst (earnings, IPO, FDA, macro print).
   No source URL means strength 0.
4. `python -m ballast ideas` and paste its decisions into your note. Tickets go to the Risk Officer.
