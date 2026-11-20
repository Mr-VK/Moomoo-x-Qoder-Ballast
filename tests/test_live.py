import json

import pandas as pd

from ballast import data, live, store


def _write_bars(folder, bars, end):
    for s, df in bars.items():
        df = df.set_index(pd.bdate_range(end=end, periods=len(df)))
        data.save_symbol(folder, s, df)


def test_end_to_end_session(cfg, bars, state_dir, tmp_path):
    day = pd.Timestamp("2023-11-06")            # SPY above its 200-day average in the synthetic data
    bars = {s: df[df.index <= day] for s, df in bars.items()}
    for s in ("AAPL", "MSFT", "NVDA"):          # a sharp RSI(2) pullback inside the uptrend
        df = bars[s].copy()
        i = df.index.get_loc(day)
        df.iloc[i, df.columns.get_loc("close")] *= 0.93
        df.iloc[i, df.columns.get_loc("low")] *= 0.93
        bars[s] = df
    bars_dir = tmp_path / "bars"
    _write_bars(bars_dir, bars, "2023-11-06")
    store.write("account.json", {"as_of": "2023-11-06T15:30:00-05:00", "cash": 100_000, "positions": []})

    out = live.plan(cfg, bars_dir, day)
    assert out["mode"] == "normal" and out["tickets"]
    assert "SGOV" not in out["weights"]
    assert len([s for s in out["weights"] if s != "SGOV"]) <= cfg.portfolio.max_positions
    store.write("approvals.json", {"day": str(day.date()), "symbols": [t["symbol"] for t in out["tickets"]]})
    chk = live.risk_check(cfg, bars_dir, day)
    assert chk["approved"] and not chk["rejected"]

    fills = [{"day": "2023-11-06", "symbol": f"US.{t['symbol']}", "side": t["side"], "qty": t["qty"],
              "price": t["limit"]} for t in chk["approved"]]
    store.write("fills.json", fills)
    assert live.record_fills(cfg)["recorded"] == len(fills)

    from ballast.orders import apply_fills
    pos, cash = apply_fills({}, 100_000, [{**f, "symbol": f["symbol"][3:]} for f in fills])
    store.write("account.json", {"cash": cash, "positions": [{"code": f"US.{s}", "qty": q} for s, q in pos.items()]})
    res = live.eod(cfg, bars_dir, day)
    assert res["equity"]["day"] == "2023-11-06"
    assert (store.ROOT / "journal" / "decisions.jsonl").exists()

    g = live.guard(cfg, bars_dir, day)
    assert g["mode"] == "normal" and g["kill_tickets"] == []


def test_guard_kill_flattens_to_cash(cfg, bars, state_dir, tmp_path):
    bars_dir = tmp_path / "bars"
    _write_bars(bars_dir, bars, "2026-11-16")
    day = pd.Timestamp("2026-11-17")
    store.log("equity", {"day": "2026-11-16", "equity": 100_000})
    spy = float(bars["SPY"]["close"].iloc[-1])
    qty = int(20_000 / spy)
    # equity -4% on the day -> daily kill (Active: soft -2%, kill -3%)
    store.write("account.json", {"cash": 76_000, "positions": {"SPY": qty}})
    store.write("snapshot.json", {"_day": "2026-11-17", "SPY": {"last": spy}})
    g = live.guard(cfg, bars_dir, day)
    assert g["mode"] == "kill_day"
    assert not g["kill_tickets"] and g["held_kills"], "19 Nov: a kill sell waits for the owner's approval"
    assert ("SPY", "SELL") in {(t["symbol"], t["side"]) for t in g["held_kills"]}
    store.write("approvals.json", {"day": "2026-11-17", "symbols": ["SPY"]})
    g = live.guard(cfg, bars_dir, day)
    sides = {(t["symbol"], t["side"]) for t in g["kill_tickets"]}
    assert ("SPY", "SELL") in sides and ("SGOV", "BUY") not in sides


def test_stop_file_forces_kill(cfg, bars, state_dir, tmp_path):
    bars_dir = tmp_path / "bars"
    _write_bars(bars_dir, bars, "2026-11-16")
    store.write("account.json", {"cash": 100_000, "positions": {}})
    store.write("snapshot.json", {"_day": "2026-11-17", "SPY": {"last": float(bars["SPY"]["close"].iloc[-1])}})
    store.write("STOP", {"on": True})
    out = live.plan(cfg, bars_dir, pd.Timestamp("2026-11-17"))
    assert out["mode"] == "kill_day" and out["weights"] == {}


def test_normalize_mcp_style_json(tmp_path):
    rows = {"data": [{"time_key": "2026-11-13 00:00:00", "open": 1, "high": 2, "low": 0.5, "close": 1.5, "volume": 10},
                     {"time_key": "2026-11-14 00:00:00", "open": 1.5, "high": 2, "low": 1, "close": 1.8, "volume": 12}]}
    (tmp_path / "US.SPY.json").write_text(json.dumps(rows))
    df = data.load_symbol(tmp_path, "SPY")
    assert list(df.columns) == ["open", "high", "low", "close", "volume"] and df["close"].iloc[-1] == 1.8


def test_backtest_runs(cfg, bars, state_dir):
    from ballast import backtest
    res = backtest.run(cfg, bars)
    assert res["summary"]["days"] > 200 and res["contest_windows"]["sessions"] == 8
    assert res["curve"]["gross_risk"].max() <= cfg.portfolio.max_gross_risk + cfg.calendar.extra_weight + 0.03


def test_blocked_account_cannot_be_bound_or_pass_check(cfg, state_dir):
    import pytest
    from ballast import live, store
    store.write("blocked_accounts.json", {"accounts": {"111": "Alpha's account"}})
    with pytest.raises(ValueError):
        live.bind_account(cfg, "111")
    store.write("moomoo.json", {"account_id": "111", "market": 100, "account_type": 1, "contest": True})
    assert any("blocked" in p for p in live.account_check(cfg)["problems"])


def test_a_snapshot_only_counts_for_the_session_it_was_taken(cfg, bars, state_dir, tmp_path):
    bars_dir = tmp_path / "bars"
    _write_bars(bars_dir, bars, "2026-11-16")
    spy = float(bars["SPY"]["close"].iloc[-1])
    store.write("snapshot.json", {"_day": "2026-11-17", "SPY": {"last": spy * 2}})
    # 18 Nov: yesterday's late ticks are not an 18 Nov bar, so the bar folder stays the only truth
    out = live.load_bars(cfg, bars_dir, pd.Timestamp("2026-11-18"))
    assert out["SPY"].index[-1] == pd.Timestamp("2026-11-16")
    assert float(out["SPY"]["close"].iloc[-1]) == spy
    px = live.prices_now(cfg, out, {"cash": 0, "positions": {}, "prices": {}}, pd.Timestamp("2026-11-18"))
    assert px["SPY"] == spy
    # the same file read on its own session is the current price
    px = live.prices_now(cfg, out, {"cash": 0, "positions": {}, "prices": {}}, pd.Timestamp("2026-11-17"))
    assert abs(px["SPY"] - spy * 2) < 1e-6


def test_equity_counts_cash_frozen_against_working_orders():
    from ballast import live
    acct = {"cash": 17_380.28, "frozen_cash": 29_222.51, "positions": {"CRM": 75}, "prices": {"CRM": 197.63}}
    assert round(live.equity_of(acct, {"CRM": 197.63}), 2) == round(17_380.28 + 29_222.51 + 75 * 197.63, 2)


def test_a_short_and_working_orders_do_not_double_count_cash(cfg, state_dir, tmp_path):
    """20 Nov: NVDA long 100, TSLA short -35 and four working orders. moomoo's `balance` is available cash,
    `hold` only covers the working orders and 160% of the short is frozen out of neither, so adding `hold`
    on top of an all-in cash figure invented a +$43k gain."""
    from ballast import live
    (tmp_path / "cash.json").write_text(json.dumps({"data": {
        "balance": "42920.696", "hold": "43278.96", "long_mv": "14070", "mv": "1086.575",
        "short_mv": "-12983.425", "total_asset": "108059.711"}}))
    (tmp_path / "pos.json").write_text(json.dumps({"data": [
        {"symbol": "NVDA", "qty": "100", "cur_price": "140.702", "pstn_type": 0},
        {"symbol": "TSLA", "qty": "-35", "cur_price": "370.86", "pstn_type": 1}]}))
    acct = live.ingest_account(cfg, tmp_path / "cash.json", tmp_path / "pos.json")
    assert abs(acct["equity"] - 108_059.71) < 1.0
    assert abs(acct["frozen_cash"] - 64_049.1) < 5
    assert abs(live.equity_of(acct, acct["prices"]) - acct["equity"]) < 5.0


def test_ingesting_a_sale_the_desk_did_not_make_drops_the_guided_position(cfg, state_dir, tmp_path):
    from ballast import live, store
    store.write("guided.json", {"AMZN": {"qty": 46, "entry": 257.29, "opened": "2026-11-17", "status": "open"}})
    (tmp_path / "cash.json").write_text(json.dumps({"data": {"balance": "1000", "total_asset": "1000"}}))
    (tmp_path / "pos.json").write_text(json.dumps({"data": [{"symbol": "SPY", "qty": "16", "cur_price": "730"}]}))
    live.ingest_account(cfg, tmp_path / "cash.json", tmp_path / "pos.json")
    assert "AMZN" not in (store.read("guided.json", {}) or {})
    assert not any(f.get("symbol") == "AMZN" and f.get("price") is None for f in store.read_log("fills"))
    notes = store.read_log("notes")
    assert any("AMZN" in str(n.get("note")) and "exit price not known" in str(n.get("note")) for n in notes)


def test_an_opening_ticket_needs_the_owner_in_approvals(cfg, bars, state_dir, tmp_path):
    bars_dir = tmp_path / "bars"
    _write_bars(bars_dir, bars, "2026-11-16")
    day = pd.Timestamp("2026-11-17")
    store.write("account.json", {"cash": 100_000, "positions": {}})
    store.write("snapshot.json", {"_day": "2026-11-17", "SPY": {"last": float(bars["SPY"]["close"].iloc[-1])}})
    tix = [{"day": "2026-11-17", "id": f"t-{s}", "symbol": s, "side": "BUY", "qty": 10,
            "limit": round(float(bars[s]["close"].iloc[-1]), 2)} for s in ("AMGN", "ACN")]
    store.write("tickets.json", tix)
    chk = live.risk_check(cfg, bars_dir, day)                    # no approvals file at all
    assert not chk["approved"] and len(chk["rejected"]) == 2
    assert all("owner approval" in r.get("rejected", "") for r in chk["rejected"])
    store.write("tickets.json", tix)                             # the check consumed the tickets
    store.write("approvals.json", {"day": "2026-11-17", "symbols": ["AMGN"]})
    chk = live.risk_check(cfg, bars_dir, day)
    assert [t["symbol"] for t in chk["approved"]] == ["AMGN"]
    assert [t["symbol"] for t in chk["rejected"]] == ["ACN"]


def test_short_collateral_is_not_double_counted_in_equity(cfg, state_dir, tmp_path):
    from ballast import live, store
    # 20 Nov bug: with a short, adding the frozen short collateral on top of the broker's
    # all-in cash inflated equity by exactly frozen_cash (149,642 vs 107,997).
    (tmp_path / "cash.json").write_text(json.dumps(
        {"data": {"balance": "58626.76", "total_asset": "107997.63", "hold": "41644.97"}}))
    (tmp_path / "pos.json").write_text(json.dumps(
        {"data": [{"symbol": "TSLA", "qty": "-35", "cur_price": "365"}]}))
    live.ingest_account(cfg, tmp_path / "cash.json", tmp_path / "pos.json")
    acct = store.read("account.json", {})
    assert round(acct["equity"], 2) == 107997.63
    identity = acct["cash"] + acct["frozen_cash"] + acct["long_mv"] + acct["short_mv"]
    assert abs(identity - acct["equity"]) < 0.05
