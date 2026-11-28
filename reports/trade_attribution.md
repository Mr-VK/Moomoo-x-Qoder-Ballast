# Trade attribution: who originated and who placed each fill

Source: `state/journal/fills.jsonl` (17-20 Nov), `state/owner_orders-2026-11-20.json`, `state/approvals.json`,
`state/journal/ideas.jsonl` and the broker order history quoted in those files. The journals themselves are not
edited; this file only classifies them. Prepared 26 Nov 2026.

| Class | Meaning | Fills |
|---|---|---|
| **A. Desk trade** | The Qoder agents found it, scored it, risk-checked it, and the Executor placed it through the moomoo MCP | 13 |
| **B. Owner-directed, desk-placed** | The owner gave the order in desk chat, it passed the approval gate, and the Qoder Executor placed it | 7 |
| **C. Desk position, closed by the owner** | Opened by the desk (A or B); the owner closed it in the moomoo app | 6 |
| **D. Owner only** | Placed by the owner directly in the moomoo app; the desk recorded and risk-tracked it | 21 |

So 26 of 47 journaled fills (55%) went through the Qoder desk at least on one side. The 47 are the fills this
file can attribute from the desk's own journals; the **107 fills** quoted in `docs/RESULTS.md` and on the deck
come from the broker's full order history, which also contains the owner's app-side round trips the desk never
journalled.

## A. Desk trade (13)
17 Nov: BUY CRM 75, XLY 126, DE 22, DIA 29 (core dip-buy). 18 Nov: SELL CRM, DIA, DE (cut at -3%); BUY AMGN 17 + 16,
ACN 64, XLF 263 (core); BUY DIS 132 (catalyst, score 90). 19 Nov: SELL XLF 263.

## B. Owner-directed, placed by the Qoder Executor (7)
17 Nov: BUY AMZN 46, SPY 16 (guided). 18 Nov: SELL SPY 16. 20 Nov: SELL SHORT TSLA 35 and its profit lock BUY 35 @365,
BUY NVDA 100 @139, BUY TQQQ 240 @47 (owner raised qty/price in the app after the desk placed it).

## C. Desk position, closed by the owner in the app (6)
AMZN 46 and XLY 126 (18 Nov, position left the account), AMGN 33, ACN 64, DIS 132 (19 Nov), NVDA 100 (20 Nov).

## D. Owner only (21)
19 Nov: ANT, NVDA, PLTR, SPCX round trips. 20 Nov: ANT short and cover, ANT long, PLTR long, NVDA long, SNDK 130,
TQQQ 100 average-down.

## 24-25 Nov (journaled after the first version of this file)
Source: `state/approvals.json` (24 Nov `execution` block) and the 24-25 Nov rows of `state/journal/fills.jsonl`.
- **Owner-directed, placed by the Qoder Executor:** 24 Nov pre-market BUY SOXL 230 @38.50 (3319167), BUY TQQQ 210
  @47 (3319168), BUY ANT 130 @83.70 (3319170), SELL SHORT NVDA 80 @165.05 (3319169), from the owner's literal
  orders in desk chat. 25 Nov BUY SNDK 230 @67.395 (3321802) and its sell leg 230 @69 (3321803), "agent on owner
  ticket". The journal tags the 24 Nov entries `owner-manual`; the approvals file shows the Executor placed them.
- **Owner only (in the moomoo app):** every exit and add on 24 Nov (NVDA covers and second short, ANT sells and
  re-entry, SOXL +190, SNDK 120, SOXL/TQQQ trims) and on 25 Nov the SOXL +400 / TQQQ +210 adds and their sells,
  SPCX 130 round trip, NVDA 20, SNDK 20. The 25 Nov ANT 140 and SPCX 120 shorts are recorded as "owner short
  ticket" without saying who placed them: check the order `text` field before classifying them.

## What the desk did with owner-only positions
The Guardian marked them every 30-60 minutes, counted them in equity, drawdown and kill switches, and flagged the
SNDK split corruption (24-25 Nov) before any sizing used the inflated equity.

## Desk ideas the owner did not take
WMT, XLP, HD, INTU (20 Nov), CVS, AAPL, TXN (23 Nov), XLV (24 Nov), DE, GILD, SYK, XLP (25 Nov): scored 78-100 and
held at the owner approval gate. See `reports/suggestions/`.
