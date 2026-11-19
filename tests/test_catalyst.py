import numpy as np
import pandas as pd

from ballast import catalyst, config

CFG = config.load("config/active.yaml")


def bars(price=100.0, n=80, trend=0.002, vol=20e6):
    idx = pd.bdate_range("2026-07-01", periods=n)
    c = price * np.cumprod(np.full(n, 1 + trend)) / (1 + trend) ** n
    return pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": vol}, index=idx)


def idea(**k):
    base = {"id": "i1", "symbol": "NVDA", "side": "long", "instrument": "stock", "entry": 100.0, "stop": 98.5,
            "target": 102.25, "playbook": "catalyst_momentum", "catalyst": "earnings beat",
            "catalyst_strength": 3, "sources": ["https://x"]}
    return base | k


def test_score_good_long_passes_and_sizes_to_risk():
    df = bars()
    sc = catalyst.score_idea(CFG, idea(), df)
    assert not sc["fails"] and sc["score"] >= 70, sc
    tk, rows = catalyst.tickets_from_ideas(CFG, "2026-11-17", [idea()], {"NVDA": df}, 100_000)
    assert len(tk) == 1 and tk[0]["side"] == "BUY"
    assert tk[0]["money_at_risk"] <= 0.005 * 100_000 + 1
    assert tk[0]["qty"] * 100 <= CFG.portfolio.max_position_pct * 100_000


def test_rejects_penny_bad_rr_and_unsourced():
    assert catalyst.score_idea(CFG, idea(entry=3, stop=2.9, target=3.5), bars(3.0))["fails"]
    assert any("reward:risk" in f for f in catalyst.score_idea(CFG, idea(target=100.4), bars())["fails"])
    low = catalyst.score_idea(CFG, idea(sources=[]), bars())
    assert low["parts"]["catalyst"] == 0


def test_short_and_option():
    df = bars(trend=-0.002)
    sc = catalyst.score_idea(CFG, idea(side="short", stop=101.5, target=98.5), df)
    assert not sc["fails"] and sc["parts"]["trend"] == 20
    opt = idea(instrument="option", option_symbol="NVDA261124C100000", option_premium=2.5)
    tk, _ = catalyst.tickets_from_ideas(CFG, "2026-11-17", [opt], {"NVDA": bars()}, 100_000)
    assert tk and tk[0]["qty"] == 6 and tk[0]["stop"] == 1.5 and tk[0]["target"] == 3.5  # 1.5% at score 90+


def test_intraday_trade_is_banked_whole_at_one_r():
    tk, _ = catalyst.tickets_from_ideas(CFG, "2026-11-17", [idea()], {"NVDA": bars()}, 100_000)
    book = catalyst.apply_fill({}, tk[0], {"qty": tk[0]["qty"], "price": 100.0, "day": "2026-11-17"})
    ex = catalyst.exits(CFG, "2026-11-17", book, {"NVDA": 101.2}, "11:00", "normal", "15:45")
    assert ex and "intraday bank" in ex[0]["reason"]
    assert ex[0]["qty"] == abs(book["NVDA"]["qty"])          # the whole day trade, not half


def test_fresh_ipo_scores_on_its_first_day_without_history():
    day = pd.DataFrame({"open": [100.0], "high": [110.0], "low": [95.0], "close": [105.0], "volume": [8e6]},
                       index=pd.bdate_range("2026-11-19", periods=1))
    ip = idea(symbol="ANT", entry=106.0, stop=99.0, target=111.0, playbook="ipo_day1",
              fresh_ipo=True, day_dollar_volume=9e8)
    sc = catalyst.score_idea(CFG, ip, day)
    assert not sc["fails"] and sc["score"] >= 70, sc
    tk, _ = catalyst.tickets_from_ideas(CFG, "2026-11-19", [ip], {"ANT": day}, 100_000, now_hhmm="10:00")
    assert tk and tk[0]["playbook"] == "ipo_day1"


def test_check_limits_and_exits():
    tk, _ = catalyst.tickets_from_ideas(CFG, "2026-11-17", [idea()], {"NVDA": bars()}, 100_000)
    ok, bad = catalyst.check(CFG, tk, {}, 100_000, 100_000, {"NVDA": 100.0}, "normal", 0)
    assert ok and not bad
    ok, bad = catalyst.check(CFG, tk, {}, 100_000, 100_000, {"NVDA": 100.0}, "soft", 0)
    assert bad and "risk mode" in bad[0]["rejected"]
    book = catalyst.apply_fill({}, tk[0], {"qty": tk[0]["qty"], "price": 100.0, "day": "2026-11-17"})
    assert book["NVDA"]["qty"] == tk[0]["qty"]
    ex = catalyst.exits(CFG, "2026-11-17", book, {"NVDA": 98.0}, "11:00", "normal", "15:45")
    assert ex and "stop" in ex[0]["reason"] and ex[0]["side"] == "SELL"
    ex = catalyst.exits(CFG, "2026-11-17", book, {"NVDA": 101.0}, "15:50", "normal", "15:45")
    assert ex and "flat by" in ex[0]["reason"]
    assert catalyst.exits(CFG, "2026-11-17", book, {"NVDA": 101.0}, "11:00", "normal", "15:45") == []
    closed = catalyst.apply_fill(book, ex[0] | {"action": "close"}, {"qty": ex[0]["qty"], "price": 101.0})
    assert closed == {}


def test_two_session_rule_cuts_a_losing_swing_and_lets_a_winner_run():
    swing = {"qty": 10, "entry": 100.0, "stop": 98.5, "target": 104.0, "horizon": "swing",
             "instrument": "stock", "playbook": "catalyst_momentum"}
    book = {"NVDA": dict(swing)}
    assert catalyst.exits(CFG, "2026-11-17", book, {"NVDA": 99.5}, "11:00", "normal", "15:45", {"NVDA": 0}) == []
    ex = catalyst.exits(CFG, "2026-11-18", book, {"NVDA": 99.5}, "11:00", "normal", "15:45", {"NVDA": 1})
    assert ex and "loser at the next session" in ex[0]["reason"]
    assert catalyst.exits(CFG, "2026-11-18", book, {"NVDA": 101.0}, "11:00", "normal", "15:45", {"NVDA": 1}) == []
    ex = catalyst.exits(CFG, "2026-11-24", book, {"NVDA": 101.0}, "11:00", "normal", "15:45", {"NVDA": 5})
    assert ex and "hard cap" in ex[0]["reason"]


def test_same_rule_applies_to_a_long_put():
    put = {"NVDA261120P95000": {"qty": 4, "entry": 2.5, "stop": 1.25, "target": 5.0, "horizon": "swing",
                                "instrument": "option", "underlying": "NVDA", "playbook": "catalyst_momentum"}}
    ex = catalyst.exits(CFG, "2026-11-18", put, {"NVDA261120P95000": 2.4}, "11:00", "normal", "15:45",
                        {"NVDA261120P95000": 1})
    assert ex and "loser at the next session" in ex[0]["reason"] and ex[0]["qty"] == 4
