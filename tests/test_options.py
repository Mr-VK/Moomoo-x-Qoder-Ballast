"""The options half of the book: long puts/calls, 1-2 session holds, premium-based risk."""
import numpy as np
import pandas as pd

from ballast import catalyst, config, putscan

CFG = config.load("config/active.yaml")


def bars(price=100.0, n=80, trend=0.002, vol=20e6):
    idx = pd.bdate_range("2026-07-01", periods=n)
    c = price * np.cumprod(np.full(n, 1 + trend)) / (1 + trend) ** n
    return pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": vol}, index=idx)


def idea(**k):
    base = {"id": "i1", "symbol": "NVDA", "side": "long", "instrument": "option", "entry": 100.0, "stop": 98.5,
            "target": 104.0, "playbook": "failed_rally_put", "horizon": "swing", "catalyst": "failed rally",
            "catalyst_strength": 3, "sources": ["https://x"], "option_premium": 2.5,
            "option_symbol": "NVDA261124P100000"}
    return base | k


def tickets(idea_obj, day="2026-11-17", equity=100_000):
    return catalyst.tickets_from_ideas(CFG, day, [idea_obj], {"NVDA": bars()}, equity)


def test_expiry_window_is_enforced():
    tk, rows = tickets(idea())
    assert tk and tk[0]["qty"] > 0, rows
    for bad, why in (("NVDA261120P100000", "3 days"), ("NVDA261201P100000", "14 days")):
        tk, rows = tickets(idea(option_symbol=bad))
        assert not tk and why in rows[0]["decision"], rows


def test_premium_sizing_and_the_high_score_bump():
    tk, _ = tickets(idea(catalyst_strength=0, sources=[]))       # score ~74
    assert tk[0]["qty"] == 4                                      # 1% of 100k / $250
    tk, _ = tickets(idea())                                       # score 90+
    assert tk[0]["qty"] == 6                                      # 1.5% of 100k / $250


def test_premium_stop_and_target_are_two_point_five_to_one():
    tk, _ = tickets(idea())
    t = tk[0]
    assert t["stop"] == 1.5 and t["target"] == 5.0                 # -40% / +100% of 2.50


def test_option_slots_and_total_premium_are_capped():
    tk, _ = tickets(idea())
    one = {"SPY261124P700000": {"qty": 1, "entry": 2.0, "instrument": "option", "money_at_risk": 200}}
    ok, bad = catalyst.check(CFG, tk, one, 100_000, 100_000, {"NVDA": 100.0, "SPY": 700.0}, "normal", 0)
    assert ok and not bad
    tight = config.load("config/active.yaml")
    tight["catalyst"]["max_open"] = 4
    tight["catalyst"]["options"]["max_positions"] = 1
    ok, bad = catalyst.check(tight, tk, one, 100_000, 100_000, {"NVDA": 100.0}, "normal", 0)
    assert not ok and "option positions already open" in bad[0]["rejected"]
    heavy = {"SPY261124P700000": {"qty": 7, "entry": 2.0, "instrument": "option", "money_at_risk": 1400}}
    ok, bad = catalyst.check(CFG, tk, heavy, 100_000, 100_000, {"NVDA": 100.0}, "normal", 0)
    assert not ok and "option premium would exceed" in bad[0]["rejected"]


def test_scanner_finds_a_failed_rally():
    idx = pd.bdate_range("2025-11-03", periods=253)
    c = np.concatenate([np.full(240, 100.0), 100 * np.cumprod(np.full(10, 0.99)),
                        (100 * 0.99 ** 10) * np.cumprod(np.full(3, 1.02))])
    df = pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 20e6}, index=idx)
    doc = putscan.scan(CFG, {"NKE": df, "MSFT": bars()}, idx[-1])
    row = next(r for r in doc["rows"] if r["symbol"] == "NKE")
    assert row["setup"] == "failed rally" and row["rsi2"] >= 90
    assert row["underlying_stop"] > row["close"] and row["underlying_target"] < row["close"]
    assert all(r["symbol"] != "MSFT" for r in doc["rows"])
