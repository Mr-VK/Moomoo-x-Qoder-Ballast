"""Watchlist: status per name (armed / near / blocked / held / news), the benchmark gate and the dashboard."""
import os

import pandas as pd

from ballast import data, store, watchlist


def write(folder, sym, closes, start="2025-01-02"):
    s = pd.Series(closes, index=pd.bdate_range(start, periods=len(closes)))
    df = pd.DataFrame({"open": s, "high": s * 1.004, "low": s * 0.996, "close": s, "volume": 20e6})
    data.save_symbol(folder, sym, df)


def folder_with(tmp_path, drop=True):
    folder = tmp_path / "bars"
    folder.mkdir()
    for s in ("SPY", "AAPL", "MSFT", "KO"):
        write(folder, s, [100.0 + i * 0.25 for i in range(300)])          # steady uptrend, RSI2 = 100
    if drop:                                                              # a sharp 2-day pullback inside the trend
        write(folder, "AAPL", [100.0 + i * 0.25 for i in range(298)] + [172.0, 166.0])
    return folder


def test_armed_name_is_the_one_a_plan_could_buy(cfg, tmp_path):
    doc = watchlist.build(cfg, pd.Timestamp("2026-11-17"), folder_with(tmp_path))
    rows = {r["symbol"]: r for r in doc["rows"]}
    assert rows["AAPL"]["status"] == "armed" and rows["AAPL"]["rsi2"] < 10
    assert "next plan run" in rows["AAPL"]["trigger"]
    assert rows["SPY"]["status"] == "watch" and rows["SPY"]["rsi2"] == 100.0
    assert doc["benchmark"]["above200"] is True


def test_below_the_200_day_blocks_a_dip(cfg, tmp_path):
    folder = folder_with(tmp_path, drop=False)
    write(folder, "KO", [200.0 - i * 0.25 for i in range(300)])           # downtrend: below the 200-day
    rows = {r["symbol"]: r for r in watchlist.build(cfg, pd.Timestamp("2026-11-17"), folder)["rows"]}
    assert rows["KO"]["status"] == "blocked" and "below its 200-day" in rows["KO"]["trigger"]


def test_held_names_come_first(cfg, tmp_path):
    doc = watchlist.build(cfg, pd.Timestamp("2026-11-17"), folder_with(tmp_path), positions={"MSFT"})
    assert doc["rows"][0]["symbol"] == "MSFT" and doc["rows"][0]["status"] == "held"
    assert doc["rows"][0]["held"] is True


def test_news_note_today_only(cfg, tmp_path, state_dir):
    folder = folder_with(tmp_path)
    store.write("watchlist_notes.json", {"day": "2026-11-17", "notes": [
        {"symbol": "NVDA", "why": "Q3 earnings after the close", "playbook": "catalyst_momentum"}]})
    doc = watchlist.build(cfg, pd.Timestamp("2026-11-17"), folder)
    nvda = next(r for r in doc["rows"] if r["symbol"] == "NVDA")
    assert nvda["status"] == "news" and "earnings" in nvda["trigger"]
    assert nvda["setup"] == "news · catalyst_momentum"
    doc = watchlist.build(cfg, pd.Timestamp("2026-11-18"), folder)
    assert not [r for r in doc["rows"] if r["symbol"] == "NVDA"], "yesterday's notes do not carry over"


def test_events_appear_for_their_symbol(cfg, tmp_path):
    doc = watchlist.build(cfg, pd.Timestamp("2026-11-17"), folder_with(tmp_path))
    assert any("NVDA" in e["event"] for e in doc["events"])
    assert doc["events"][0]["date"] >= "2026-11-17"


def test_status_json_carries_the_watchlist(cfg, tmp_path, state_dir, monkeypatch):
    import json
    from ballast import report
    monkeypatch.setenv("BALLAST_BARS", str(folder_with(tmp_path)))
    store.write("account.json", {"cash": 100_000.0, "positions": {}, "prices": {}, "meta": {}})
    store.write("moomoo.json", {"account_id": "5829963", "account_type": 2})
    p = report.write_status(cfg)
    doc = json.loads(p.read_text())
    assert doc["watchlist"]["rows"] and doc["watchlist"]["basis"]
    assert any('<div class="panel" id="watch">' in line or 'id="watch"' in line
               for line in (report.OUT / "dashboard.html").read_text().splitlines())
