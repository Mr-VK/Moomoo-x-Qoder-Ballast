import pandas as pd

from ballast import risk
from ballast.orders import apply_fills, make_tickets


def t(sym, side, qty, limit):
    return {"id": f"x-{sym}", "day": "2026-11-17", "symbol": sym, "side": side, "qty": qty, "limit": limit}


def test_mode_transitions(cfg):
    s = risk.new_state(cfg)
    d = pd.Timestamp("2026-11-17")
    m, s, _ = risk.update_mode(cfg, s, 100_000, d, 100_000)
    assert m == "normal"
    m, s, _ = risk.update_mode(cfg, s, 98_000, d)
    assert m == "soft"
    m, s, _ = risk.update_mode(cfg, s, 99_900, d)
    assert m == "soft", "the worst mode of the day sticks"
    m, s, _ = risk.update_mode(cfg, s, 96_900, d)
    assert m == "kill_day"
    m, s, _ = risk.update_mode(cfg, s, 98_700, pd.Timestamp("2026-11-18"), 98_700)
    assert m == "normal", "new session resets the daily mode"


def test_drawdown_kill_cooloff_and_new_peak(cfg):
    s = risk.new_state(cfg)
    m, s, _ = risk.update_mode(cfg, s, 101_000, pd.Timestamp("2026-11-17"), 100_000)
    m, s, _ = risk.update_mode(cfg, s, 94_900, pd.Timestamp("2026-11-18"), 98_600)
    assert m == "kill_dd" and s["kill_dd_until"] == "2026-11-19"
    m, s, _ = risk.update_mode(cfg, s, 98_500, pd.Timestamp("2026-11-19"), 98_500)
    assert m == "kill_dd"
    m, s, notes = risk.update_mode(cfg, s, 98_500, pd.Timestamp("2026-11-20"), 98_500)
    assert m == "normal" and s["peak_equity"] == 98_500 and notes


def test_check_orders_rules(cfg):
    px = {"SPY": 500.0, "SGOV": 100.0, "QQQ": 400.0}
    pos = {"SPY": 10}
    cash = 95_000.0
    ok, bad = risk.check_orders(cfg, [t("SPY", "BUY", 10, 500.2)], pos, cash, px, "normal")
    assert ok and not bad
    ok, bad = risk.check_orders(cfg, [t("SPY", "BUY", 100, 500.2)], pos, cash, px, "normal")
    assert bad and "ceiling" in bad[0]["rejected"]
    ok, bad = risk.check_orders(cfg, [t("QQQ", "BUY", 5, 400.0)], pos, cash, px, "kill_day")
    assert bad and "flat to cash" in bad[0]["rejected"]
    ok, bad = risk.check_orders(cfg, [t("SPY", "SELL", 10, 499.8), t("SGOV", "BUY", 50, 100.05)], pos, cash, px, "kill_dd")
    assert len(ok) == 1 and ok[0]["side"] == "SELL", "kill mode sells, never parks in SGOV"
    assert bad and "flat to cash" in bad[0]["rejected"]
    ok, bad = risk.check_orders(cfg, [t("SPY", "SELL", 11, 499.8)], pos, cash, px, "normal")
    assert bad and "shorting" in bad[0]["rejected"]
    ok, bad = risk.check_orders(cfg, [t("GME", "BUY", 1, 30)], pos, cash, {**px, "GME": 30}, "normal")
    assert bad and "universe" in bad[0]["rejected"]
    ok, bad = risk.check_orders(cfg, [t("QQQ", "BUY", 5, 430.0)], pos, cash, px, "normal")
    assert bad and "from last" in bad[0]["rejected"]
    ok, bad = risk.check_orders(cfg, [t("SGOV", "BUY", 2000, 100.05)], pos, 1000.0, px, "normal")
    assert bad and "cash" in bad[0]["rejected"]


def test_tickets_drift_and_full_exit(cfg):
    px = {"SPY": 500.0, "SGOV": 100.0, "QQQ": 400.0}
    tk = make_tickets(cfg, "2026-11-17", {"SPY": 0.10, "SGOV": 0.90}, {}, 100_000, px)
    assert {x["symbol"]: x["qty"] for x in tk} == {"SPY": 20, "SGOV": 900}
    small = make_tickets(cfg, "2026-11-17", {"SPY": 0.105, "SGOV": 0.895}, {"SPY": 20, "SGOV": 900}, 0, px)
    assert small == [], "drift under 2% is ignored"
    exit_ = make_tickets(cfg, "2026-11-17", {"SGOV": 1.0}, {"SPY": 1, "SGOV": 990}, 500, px)
    assert any(x["symbol"] == "SPY" and x["side"] == "SELL" and x["qty"] == 1 for x in exit_), "full exits always go"
    assert exit_[0]["side"] == "SELL"


def test_apply_fills():
    pos, cash = apply_fills({"SPY": 10}, 1000, [{"symbol": "SPY", "side": "SELL", "qty": 10, "price": 500},
                                               {"symbol": "SGOV", "side": "BUY", "qty": 50, "price": 100}], fee=1)
    assert pos == {"SGOV": 50} and cash == 1000 + 5000 - 1 - 5000 - 1
