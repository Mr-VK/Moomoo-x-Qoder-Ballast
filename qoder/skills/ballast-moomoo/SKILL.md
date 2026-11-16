---
name: ballast-moomoo
description: Use the moomoo MCP (https://mcp.moomoo.com/mcp) for Ballast. Exact sim_trade_* and quote_* calls to read the paper account, get bars and quotes, and place approved orders; rate limits, errors and safety rules.
version: 2.0.0
---

# moomoo MCP for Ballast

The MCP server is attached as `moomoo`; its OAuth credential lives in a Qoder Vault (you never see a token).
Paper trading uses the **`sim_trade_*`** tools only. The live tools (`trading_order_*`, `account_*` writes) are
disabled for every Ballast agent; if one ever appears callable, do not call it and report it.

## Facts that shape everything
- Paper account: `sim_trade_account_list` -> the row with `market_id` **100** (US margin paper; title like
  "US Margin Account [Paper Trading]"; `account_type` 2 = competition, 1 = practice). Use its `account_id` as
  `acc_id` (a 64-bit id: keep it as a string) and pass `market: 100` on every call that takes `market`.
  If more than one market-100 account exists, prefer `account_type` 2 and record the choice in
  `state/journal/notes.jsonl`. The discovery run writes it to `state/moomoo.json` (`{"acc_id", "market": 100}`).
- Order types: **limit (1) or market (3) only**. No stop, MOC/LOC or time-in-force input (orders are day orders).
  So Ballast stops are enforced by the Guardian, and closing trades are marketable limits placed ~15:30 ET.
- Sides on input: 1 buy, 2 sell. In records: 3 sell short, 4 buy back (Ballast never shorts).
- Order status: 1 pending new, 2 submitted, 3 partly filled, 4 filled, 5 cancelled, 6 rejected,
  7 partly filled then cancelled. Modify/cancel work only while status is 2.
- Times: trading tools use **microseconds** since epoch; quote tools use milliseconds.
- Rate limit: 100 requests/minute per IP per API family (quote, sim trading), and Qoder calls MCP servers from a
  shared IP range. A rate-limit is usually **HTTP 200 with code -11** (`rate_limited`): wait 2 s (or `Retry-After`),
  then retry a READ up to 3 times with doubling waits. **Never auto-retry an order** (see below).
- Other codes: -3 bad parameter (fix, do not retry blindly), -5 backend error (e.g. market/account mismatch),
  -12 history quota exceeded (stop pulling history; use yfinance).

## Discovery run (once, manual deployment `ballast-discovery`)
1. `sim_trade_account_list`; pick the account as above; write `state/moomoo.json`.
2. `sim_trade_cash_info {acc_id}` and `sim_trade_position_list {acc_id, market: 100}`: record cash and positions.
3. `quote_market_state {code_list: ["US.SPY"]}` and `quote_cur_kline {symbol: "US.SPY", num: 1, ktype: 2}`.
   Note whether quotes work without a subscription (snapshot tools need one; `cur_kline` may not).
4. `quote_trading_days {market: "US", start: "2026-11-16", end: "2026-11-30"}`: confirm 26 Nov is closed and
   27 Nov is a half day (`tradeSecond`).
5. Place **nothing**. Commit `state/moomoo.json` and a note with what worked and what failed.

## Account snapshot -> `state/account.json`
- `sim_trade_cash_info {acc_id}` -> `cash` = `balance` (the cash figure; not `max_power_long`, which includes margin).
- `sim_trade_position_list {acc_id, market: 100}` -> for each row: symbol without the `US.` prefix, `qty`, `cur_price`.
- Write `{"as_of": ISO, "cash": balance, "positions": {"SPY": 40}, "prices": {"SPY": 590.1}}`.

## Bars (Researcher, morning)
1. First choice: `python -m ballast fetch --years 2` then `python -m ballast check-data` (yfinance, free, no
   moomoo quota). Every symbol's `last` must be the previous session.
2. If yfinance is blocked from the sandbox: for missing symbols only, `quote_history_kline {symbol: "US.XXX",
   end: <yesterday>, ktype: 2, autype: 1, num: 260}`; save rows to `data/bars/XXX.json`
   (fields `date/timeKey, open, high, low, close, volume` are understood). History is quota'd per distinct
   symbol over a rolling 7 days (limit unpublished): pull each symbol once, then only append with `quote_cur_kline`.
   On -12 stop and report which symbols are missing.

## Late-session snapshot (Researcher, closing chain ~15:20 ET; 12:20 on 27 Nov)
- First choice: `python -m ballast snapshot` (yfinance, today's partial daily bar for every symbol, one request).
  Check its `missing` list: held symbols and dip candidates must not be missing.
- Otherwise `quote_cur_kline {symbol, num: 1, ktype: 2, autype: 1}` per symbol for the held symbols and today's
  candidates only (keep under ~60 calls), or `quote_market_snapshot {code_list: [...]}` (≤400 codes) if the
  discovery run showed it works.
- Write `state/snapshot.json`: `{"SPY": {"last", "open", "high", "low", "volume"}, ...}`.

## Executor: placing orders
Input: `state/approved.json` (or `state/kill_tickets.json` on a kill). Check `BALLAST_MODE`: if `dry`, print the
calls you would make and stop. Check the file's `day` is today (ET). Then, **sells first, then buys**:
1. For each ticket call `sim_trade_input_order`:
   `{acc_id, market: 100, symbol: "US.<SYM>", order_type: 1, order_side: 1|2, qty: "<int as string>",
   price: "<limit, 2 decimals>", order_trade_time_type: 1, text: "<ticket id>"}`.
   Record the returned `order_id` in `state/orders.json` immediately.
2. **Not idempotent.** On a timeout or unclear error, do not resend: list today's orders first
   (`sim_trade_history_order_list {acc_id, market: 100, time_begin: <today 00:00 ET in µs>, time_end: <now µs>}`)
   and look for the ticket id in `text`. Resend only if it is absent.
3. After ~60 s, read today's orders as above. For each order still status 2 after 10 minutes, re-price **once**:
   `sim_trade_modify_order {acc_id, order_id, market: 100, new_qty: <same qty>, new_price: <last +/- 0.05%>}`.
   Still open at 15:55 ET (12:55 on 27 Nov): `sim_trade_cancel_order {acc_id, order_id, market: 100}` and record.
4. Write fills from the order rows (`cum_qty`, `avg_fill_price`) to `state/fills.json`
   (`day, symbol, side, qty, price, order_id, ticket_id`), run `python -m ballast record-fills`, refresh
   `state/account.json`.
- Never place an order that is not in the file. Never raise a quantity. Never use market orders except kill
  tickets that are still unfilled at 15:50 ET. On a -5 error, record `{"ticket_id", "error"}` and continue.
- Optional pre-check for a buy: `sim_trade_max_buy_sell {acc_id, market: 100, symbol, order_type: 1, price}`;
  if `max_cash_buy_qty_round_lot` is below the ticket qty, place nothing for that ticket and record it.

## Executor: catalyst trades (sleeve "catalyst" in approved.json, and exit_tickets.json)
- Order of work: kill_tickets.json, then exit_tickets.json, then approved.json (sells first).
- `session` "pre" or "post": `order_trade_time_type: 2` (extended hours; LIMIT only). "regular": 1.
- Shorts (`side` SELL with `action` "open"): `order_side: 2` with no position. If the paper account rejects
  it, record the error and move on (no workaround).
- Options (`instrument` "option"): `symbol` is the moomoo option code from the ticket (e.g. `US.NVDA261120C190000`),
  `qty` = contracts, `price` = premium per share. If the code is rejected (-3), record it; never guess another.
- After an entry fills, rest a take-profit LIMIT for the same qty at the ticket `target` (sell for longs, buy
  for shorts; regular session), then `python -m ballast book-set-tp <SYMBOL> <order_id>`.
- Exit tickets carry `tp_order_id`: cancel it first (`sim_trade_cancel_order`), then place the exit. If the take-
  profit already filled, the position is gone: record it and skip the exit.
- Fills for catalyst tickets must carry `ticket_id` in `state/fills.json` so `record-fills` updates
  `state/catalyst_book.json`. A filled take-profit needs nothing: `guard` reconciles the book with the account
  (a position that is gone is closed in the book and logged).

## Safety
- If a call asks for a trade password, a confirmation (`need_order_confirm`), or names a non-paper account: stop.
- Regular-session orders 09:35-15:55 ET (12:55 on 27 Nov). Extended hours (`order_trade_time_type` 2) only for
  catalyst tickets marked `session` pre/post, LIMIT only.
