---
name: ballast-moomoo
description: Use the moomoo MCP (https://mcp.moomoo.com/mcp) for Ballast. Exact sim_trade_* and quote_* calls to read the paper account, get bars and quotes, and place approved orders; rate limits, errors and safety rules.
version: 2.3.0
---

# moomoo MCP for Ballast

Read `SKILLS.md`, `HANDOFF.md` and `docs/PRD.md` first. The live limits are in `config/active.yaml`.
The MCP server is attached as `moomoo`; its OAuth credential lives in a Qoder Vault (you never see a token).
Paper trading uses the **`sim_trade_*`** tools only. The live tools (`trading_order_*`, `account_*` writes) are
disabled for every Ballast agent; if one ever appears callable, do not call it and report it.

## Facts that shape everything
- Paper account: `sim_trade_account_list` -> the row with `market_id` **100** (US margin paper; title like
  "US Margin Account [Paper Trading]"; `account_type` 2 = competition, 1 = practice). Use its `account_id` as
  `acc_id` (a 64-bit id: keep it as a string) and pass `market: 100` on every call that takes `market`.
  If more than one market-100 account exists, prefer `account_type` 2 (competition) for the contest and
  `account_type` 1 (practice) for experiments. The discovery run **proposes** the account; the owner binds it
  with `python -m ballast bind-account ...`, which writes `state/moomoo.json` and freezes `state/contest.json`.
  Never assume a binding exists; run `python -m ballast account-check` first.
  Once bound, every `sim_trade_*` call takes `acc_id` and `market` from `state/moomoo.json` — read that file,
  do not re-scan `sim_trade_account_list` at order time (a practice and a contest account can both be
  market-100; the binding is the choice).
- **Two paper accounts exist on the owner's login (17 Nov).** The old practice account belongs to Project Alpha
  and is listed in `state/blocked_accounts.json`: never read, order, modify or cancel on it, even if
  `sim_trade_account_list` shows it. Ballast trades only the new contest account the owner binds. Before every
  order, the `acc_id` you pass must equal `account_id` in `state/moomoo.json`; if it does not, or
  `account-check` fails, place nothing and report it.
- **Shorts:** the Active profile allows shorts through catalyst tickets only (liquid large caps or inverse
  ETFs with a bearish catalyst). The Executor sells short with `order_side: 2` when the ticket says
  `position_side: "short"`. If the paper account rejects it, record the error and move on.
- Order types: **limit (1) or market (3) only**. No stop, MOC/LOC or time-in-force input (orders are day orders).
  So Ballast stops are enforced by the hourly Risk Officer `guard` run, and closing trades are marketable limits placed ~15:30 ET.
- Sides on input: 1 buy, 2 sell. In records: 3 sell short, 4 buy back. Shorts are allowed only through
  catalyst tickets (`position_side: "short"`), never as a core position.
- Order status: 1 pending new, 2 submitted, 3 partly filled, 4 filled, 5 cancelled, 6 rejected,
  7 partly filled then cancelled. Modify/cancel work only while status is 2.
- Times: trading tools use **microseconds** since epoch; quote tools use milliseconds.
- Rate limit: 100 requests/minute per IP per API family (quote, sim trading), and Qoder calls MCP servers from a
  shared IP range. A rate-limit is usually **HTTP 200 with code -11** (`rate_limited`): wait 2 s (or `Retry-After`),
  then retry a READ up to 3 times with doubling waits. **Never auto-retry an order** (see below).
- Other codes: -3 bad parameter (fix, do not retry blindly), -5 backend error (e.g. market/account mismatch),
  -12 history quota exceeded (stop pulling history; use the seed or the bars already in `data/bars/`; do not
  fall back to Yahoo in the cloud).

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
- Write the raw MCP payloads to `raw/` and normalize them with the CLI; do not hand-write cash or positions:
  `python -m ballast ingest-account --cash raw/cash.json --positions raw/positions.json --snapshot raw/quotes.json`.
  The command writes `state/account.json` and freezes the contest start on the first snapshot.

## Bars (Strategist, start of the pre-market chain)
1. First choice: the shipped seed (`python -m ballast seed-bars`) plus the existing `data/bars/`. Run
   `python -m ballast check-data`; every symbol's `last` must be the previous session.
2. For missing symbols only, `quote_history_kline {symbol: "US.XXX", end: <yesterday>, ktype: 2, autype: 1,
   num: 260}`; save the raw payload to `raw/` and run
   `python -m ballast ingest-bars --symbol XXX --raw raw/XXX_klines.json`.
   History is quota'd per distinct symbol over a rolling 7 days: pull each symbol once, then append with
   `quote_cur_kline`. On -12 stop and report which symbols are missing; do not fall back to Yahoo in the cloud.
3. `python -m ballast fetch` (yfinance) is for a laptop only. The Qoder cloud cannot reach Yahoo.

## Late-session snapshot (Strategist, closing chain ~15:20 ET; 12:20 on 27 Nov; Risk Officer on a guard refresh)
- First choice: `quote_market_snapshot {code_list: [...]}` (<= 400 codes) if discovery showed it works;
  otherwise `quote_cur_kline {symbol, num: 1, ktype: 2, autype: 1}` per held symbol and today's candidates
  only (keep under ~60 calls). Save the raw payload and run
  `python -m ballast ingest-snapshot --raw raw/quotes.json`.
- Check the normalized `state/snapshot.json`: held symbols and dip candidates must not be missing. If a held
  symbol is missing, stop and report; do not plan on stale data.
- `python -m ballast snapshot` (yfinance) is for a laptop only.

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
- No new intraday catalyst entry after 15:10 ET (12:10 on 27 Nov). Exits, kills and take-profit orders can
  still be placed; the flat-by rule blocks entries, not risk reduction.

## Link health: record every moomoo call (D25, 17 Nov)
The desktop connector tears the **whole** server down when one trading-plane call is rejected; quotes then fail
too. So treat every moomoo touch as a health probe and record it:
- Success: `python -m ballast link-check --ok --tool <tool>` (writes `state/link.json`; the dashboard shows a
  green "moomoo ok 2m" pill).
- Failure (e.g. `-32603`, or "needs-auth"): do **not** retry in a loop. Run once
  `python -m ballast link-check --fail --tool <tool> --error "<text>"`, stop calling trading tools, and report
  it. The dashboard turns the pill red and raises a banner; the owner re-authorizes.
- Never call account/trade tools speculatively when quotes are working: one rejected call costs the whole link.
- The cloud agents carry a separate vault credential, so the desktop drop does not stop scheduled runs; it only
  blinds the manual session.
