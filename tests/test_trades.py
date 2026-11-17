from ballast import trades


def _f(day, ts, side, qty, price, **kw):
    return {"day": day, "ts": ts, "symbol": "AAPL", "side": side, "qty": qty, "price": price, **kw}


def test_long_round_trip_keeps_both_reasons():
    fills = [_f("2026-11-17", "2026-11-17T14:31:00+00:00", "BUY", 10, 100.0,
                reason="stock_dip entry: RSI(2) 4.0", sleeve="core", playbook="pullback_bounce"),
             _f("2026-11-17", "2026-11-17T19:50:00+00:00", "SELL", 10, 110.0,
                reason="stock_dip exit: recovered above 5-day average")]
    rt = trades.round_trips(fills)
    assert not rt["open"] and len(rt["closed"]) == 1
    t = rt["closed"][0]
    assert t["pnl"] == 100.0 and t["ret_pct"] == 10.0 and t["outcome"] == "win"
    assert t["entry_reason"].startswith("stock_dip entry") and "recovered" in t["exit_reason"]
    assert t["playbook"] == "pullback_bounce" and t["hold"] == "5h 19m"


def test_partial_exit_leaves_the_rest_open():
    fills = [_f("2026-11-17", "2026-11-17T14:00:00+00:00", "BUY", 10, 100.0),
             _f("2026-11-17", "2026-11-17T15:00:00+00:00", "SELL", 4, 105.0, reason="trim")]
    rt = trades.round_trips(fills)
    assert len(rt["closed"]) == 1 and rt["closed"][0]["qty"] == 4
    assert rt["closed"][0]["pnl"] == 20.0
    assert len(rt["open"]) == 1 and rt["open"][0]["qty"] == 6


def test_short_round_trip_and_unrealized_mark():
    fills = [_f("2026-11-18", "2026-11-18T14:00:00+00:00", "SELL", 5, 50.0, sleeve="catalyst",
                position_side="short", reason="gap fade"),
             _f("2026-11-18", "2026-11-18T18:00:00+00:00", "BUY", 5, 45.0, reason="target reached")]
    rt = trades.round_trips(fills, marks={"AAPL": 45.0})
    t = rt["closed"][0]
    assert t["side"] == "short" and t["pnl"] == 25.0 and t["ret_pct"] == 10.0

    open_short = trades.round_trips([_f("2026-11-18", "2026-11-18T14:00:00+00:00", "SELL", 5, 50.0,
                                       position_side="short")], marks={"AAPL": 48.0})
    assert open_short["open"][0]["unrealized"] == 10.0


def test_close_row_from_guard_and_stats():
    fills = [_f("2026-11-19", "2026-11-19T14:00:00+00:00", "BUY", 10, 100.0),
             {"day": "2026-11-19", "symbol": "AAPL", "side": "CLOSE", "qty": 10, "price": 98.0,
              "reason": "catalyst exit filled outside the desk (take-profit or manual close)"}]
    rt = trades.round_trips(fills)
    assert rt["closed"][0]["pnl"] == -20.0 and rt["closed"][0]["outcome"] == "loss"
    s = trades.stats(rt["closed"])
    assert s["closed"] == 1 and s["wins"] == 0 and s["win_rate"] == 0.0 and s["realized"] == -20.0
