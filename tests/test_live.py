import json

import pandas as pd

from ballast import data, live, store


def _write_bars(folder, bars, end):
    for s, df in bars.items():
        df = df.set_index(pd.bdate_range(end=end, periods=len(df)))
        data.save_symbol(folder, s, df)


def test_end_to_end_session(cfg, bars, state_dir, tmp_path):
    bars_dir = tmp_path / "bars"
    _write_bars(bars_dir, bars, "2026-11-16")
    day = pd.Timestamp("2026-11-17")
    store.write("account.json", {"as_of": "2026-11-17T15:30:00-05:00", "cash": 100_000, "positions": []})
    snap = {f"US.{s}": {"last": float(df["close"].iloc[-1]) * 1.001} for s, df in bars.items()}
    store.write("snapshot.json", snap)

    out = live.plan(cfg, bars_dir, day)
    assert out["mode"] == "normal" and out["tickets"]
    chk = live.risk_check(cfg, bars_dir, day)
    assert chk["approved"] and not chk["rejected"]

    fills = [{"day": "2026-11-17", "symbol": f"US.{t['symbol']}", "side": t["side"], "qty": t["qty"],
              "price": t["limit"]} for t in chk["approved"]]
    store.write("fills.json", fills)
    assert live.record_fills(cfg)["recorded"] == len(fills)

    from ballast.orders import apply_fills
    pos, cash = apply_fills({}, 100_000, [{**f, "symbol": f["symbol"][3:]} for f in fills])
    store.write("account.json", {"cash": cash, "positions": [{"code": f"US.{s}", "qty": q} for s, q in pos.items()]})
    res = live.eod(cfg, bars_dir, day)
    assert res["equity"]["day"] == "2026-11-17"
    assert (store.ROOT / "journal" / "decisions.jsonl").exists()

    g = live.guard(cfg, bars_dir, day)
    assert g["mode"] == "normal" and g["kill_tickets"] == []


def test_guard_kill_flattens_to_sgov(cfg, bars, state_dir, tmp_path):
    bars_dir = tmp_path / "bars"
    _write_bars(bars_dir, bars, "2026-11-16")
    day = pd.Timestamp("2026-11-17")
    store.log("equity", {"day": "2026-11-16", "equity": 100_000})
    spy = float(bars["SPY"]["close"].iloc[-1])
    qty = int(20_000 / spy)
    # equity -4% on the day -> daily kill (Active: soft -2%, kill -3%)
    store.write("account.json", {"cash": 76_000, "positions": {"SPY": qty}})
    store.write("snapshot.json", {"SPY": {"last": spy}})
    g = live.guard(cfg, bars_dir, day)
    assert g["mode"] == "kill_day"
    sides = {(t["symbol"], t["side"]) for t in g["kill_tickets"]}
    assert ("SPY", "SELL") in sides and ("SGOV", "BUY") in sides


def test_stop_file_forces_kill(cfg, bars, state_dir, tmp_path):
    bars_dir = tmp_path / "bars"
    _write_bars(bars_dir, bars, "2026-11-16")
    store.write("account.json", {"cash": 100_000, "positions": {}})
    store.write("snapshot.json", {"SPY": {"last": float(bars["SPY"]["close"].iloc[-1])}})
    store.write("STOP", {"on": True})
    out = live.plan(cfg, bars_dir, pd.Timestamp("2026-11-17"))
    assert out["mode"] == "kill_day" and set(out["weights"]) == {"SGOV"}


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
