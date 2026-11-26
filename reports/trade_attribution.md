# Trade attribution: who originated and who placed each fill

Source: `state/journal/fills.jsonl` (17-20 Nov), `state/owner_orders-2026-11-20.json`, `state/approvals.json`,
`state/journal/ideas.jsonl` and the broker order history quoted in those files. The journals themselves are not
edited; this file only classifies them. Prepared 26 Nov 2026.

| Class | Meaning | Fills |
|---|---|---|
| **A. Desk trade** | The Qoder agents found it, scored it, risk-checked it, and the Executor placed it through the moomoo MCP | 13 |
| **B. Owner-directed, desk-placed** | The owner gave the ticket in desk chat, it passed the approval gate, and the Qoder Executor placed it | 7 |
| **C. Desk position, closed by the owner** | Opened by the desk (A or B); the owner closed it in the moomoo app | 6 |
| **D. Owner only** | Placed by the owner directly in the moomoo app; the desk recorded and risk-tracked it | 21 |

So 26 of 47 recorded fills (55%) went through the Qoder desk at least on one side.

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
TQQQ 100 average-down. Not in the fills journal: the owner's 24 Nov trades (ANT, SNDK, SOXL, TQQQ) are also owner
only; the desk marked them in `state/owner_book.json` and never exited them.

## What the desk did with owner-only positions
The Guardian marked them every 30-60 minutes, counted them in equity, drawdown and kill switches, and flagged the
SNDK split corruption (24-25 Nov) before any sizing used the inflated equity.

## Desk ideas the owner did not take
WMT, XLP, HD, INTU (20 Nov), CVS, AAPL, TXN (23 Nov), XLV (24 Nov), DE, GILD, SYK, XLP (25 Nov): scored 78-100 and
held at the owner approval gate. See `reports/suggestions/`.
