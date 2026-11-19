"""Owner rules, 17 Nov: 4-6 positions, 20-25% per position, 2:1 reward:risk, 70 confidence,
slot rotation, and a manual override for 55-69 ideas."""
import numpy as np
import pandas as pd

from ballast import catalyst, live, risk, store
from ballast.strategy import rotation_pick


def t(sym, side, qty, limit):
    return {"id": f"x-{sym}", "day": "2026-11-17", "symbol": sym, "side": side, "qty": qty, "limit": limit}


def flat(price=100.0, n=80, vol=20e6):
    idx = pd.bdate_range("2026-07-01", periods=n)
    c = pd.Series(price, index=idx)
    return pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": vol}, index=idx)


def test_single_position_ceiling(cfg):
    px = {"SPY": 500.0}
    ok, bad = risk.check_orders(cfg, [t("SPY", "BUY", 60, 500.0)], {}, 100_000, px, "normal")
    assert bad and "single-position ceiling" in bad[0]["rejected"]
    ok, bad = risk.check_orders(cfg, [t("SPY", "BUY", 20, 500.0)], {}, 100_000, px, "normal")
    assert ok, "10% of equity is allowed"


def test_six_positions_then_a_seventh_is_rejected(cfg):
    held = {s: 10 for s in ("AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META")}
    px = {s: 100.0 for s in held} | {"KO": 100.0}
    ok, bad = risk.check_orders(cfg, [t("KO", "BUY", 10, 100.0)], held, 90_000, px, "normal")
    assert bad and "open positions" in bad[0]["rejected"]
    ok, bad = risk.check_orders(cfg, [t("AAPL", "SELL", 10, 100.0), t("KO", "BUY", 10, 100.0)],
                                held, 90_000, px, "normal")
    assert len(ok) == 2, "a sell frees the slot first"


def test_rotation_takes_a_winner_first_then_a_loser(cfg):
    df = flat()
    day = df.index[-1]
    df.loc[day] = [110.0, 111.0, 108.0, 110.0, 20e6]
    held = {"AAPL": {"entry_price": 100.0}, "MSFT": {"entry_price": 100.0}}
    pick = rotation_pick(cfg, held, {"AAPL": df, "MSFT": df}, day)
    assert pick[0] in ("AAPL", "MSFT") and "winner" in pick[1]
    df.loc[day] = [95.0, 96.0, 94.0, 95.0, 20e6]
    assert rotation_pick(cfg, held, {"AAPL": df, "MSFT": df}, day)[0] in ("AAPL", "MSFT")
    assert "loser" in rotation_pick(cfg, held, {"AAPL": df, "MSFT": df}, day)[1]
    df.loc[day] = [101.0, 101.5, 100.5, 101.0, 20e6]
    assert rotation_pick(cfg, held, {"AAPL": df, "MSFT": df}, day) is None


def test_reward_risk_floor(cfg):
    # owner, 19 Nov: a day trade banks 0.5-1R, so the floor is a *reachable* 0.6 and a distant target fails
    base = {"id": "i1", "symbol": "NVDA", "side": "long", "instrument": "stock", "entry": 100.0,
            "stop": 99.0, "target": 100.4, "catalyst_strength": 3, "sources": ["https://x"]}
    sc = catalyst.score_idea(cfg, base, flat())
    assert any("reward:risk 0.40 below 0.6" in f for f in sc["fails"]), sc
    lev = base | {"symbol": "TQQQ", "stop": 98.0, "target": 101.2}     # 0.6:1, under the leveraged floor
    assert any("reward:risk 0.60 below" in f for f in catalyst.score_idea(cfg, lev, flat())["fails"])


def test_owner_override_accepts_55_to_69(cfg):
    idea = {"id": "i9", "symbol": "NVDA", "side": "long", "instrument": "stock", "entry": 100.0,
            "stop": 98.5, "target": 102.25, "playbook": "trend_continuation",
            "catalyst_strength": 1, "sources": ["https://x"]}
    sc = catalyst.score_idea(cfg, idea, flat())
    assert 55 <= sc["score"] < 70, sc
    tk, rows = catalyst.tickets_from_ideas(cfg, "2026-11-17", [idea], {"NVDA": flat()}, 100_000)
    assert not tk and rows[0]["decision"].startswith("skip")
    tk, rows = catalyst.tickets_from_ideas(cfg, "2026-11-17", [idea], {"NVDA": flat()}, 100_000,
                                           override={"idea_id": "i9", "note": "owner: news desk check"})
    assert len(tk) == 1 and rows[0]["override"] == "owner: news desk check"
    tk, _ = catalyst.tickets_from_ideas(cfg, "2026-11-17", [idea], {"NVDA": flat()}, 100_000,
                                        override={"idea_id": "other", "note": "no"})
    assert not tk, "the override matches one idea id"


def test_override_file_and_attention(cfg, state_dir, monkeypatch):
    day = pd.Timestamp("2026-11-17")
    doc = live.set_override(day, "2026-11-17-NVDA-orb", "owner approved the ORB")
    assert store.read("override.json")["idea_id"] == doc["idea_id"] == "2026-11-17-NVDA-orb"
    live.set_override(day, clear=True)
    assert store.read("override.json") == {}
    monkeypatch.setattr(live, "now_et_hhmm", lambda: "10:15")
    assert live.attention(cfg, day, "normal")["kind"] == "manual_override"
    store.log("fills", {"day": "2026-11-17", "symbol": "EMR", "side": "BUY", "qty": 1, "price": 160.0})
    assert live.attention(cfg, day, "normal") is None
    store.log("ideas", {"day": "2026-11-17", "score": 75, "decision": "take"})
    assert live.attention(cfg, day, "normal") is None


def test_override_by_ticker_covers_one_idea(cfg):
    idea = {"id": "2026-11-17-NVDA-preposition", "symbol": "NVDA", "side": "long", "instrument": "stock",
            "entry": 100.0, "stop": 98.5, "target": 102.25, "playbook": "trend_continuation",
            "catalyst_strength": 1, "sources": ["https://x"]}
    ov = {"idea_id": "NVDA", "note": "owner: earnings pre-position"}
    tk, rows = catalyst.tickets_from_ideas(cfg, "2026-11-17", [idea], {"NVDA": flat()}, 100_000, override=ov)
    assert len(tk) == 1 and rows[0]["override"] == "owner: earnings pre-position"
    twin = idea | {"id": "2026-11-17-NVDA-other"}
    tk, _ = catalyst.tickets_from_ideas(cfg, "2026-11-17", [idea, twin], {"NVDA": flat()}, 100_000, override=ov)
    assert len(tk) == 1, "a ticker override covers the first idea on that symbol only"
    tk, _ = catalyst.tickets_from_ideas(cfg, "2026-11-17", [idea], {"NVDA": flat()}, 100_000,
                                        override={"idea_id": "AMD", "note": "other"})
    assert not tk, "another ticker does not match"


def test_guided_positions_fill_the_six_position_slots(cfg):
    held_all = {"SPY": 16, "AMZN": 46, "CRM": 75, "DE": 22, "DIA": 29, "XLY": 126}
    core = {s: q for s, q in held_all.items() if s not in ("SPY", "AMZN")}
    px = {s: 100.0 for s in held_all} | {"EMR": 100.0}
    ok, bad = risk.check_orders(cfg, [t("EMR", "BUY", 100, 100.0)], core, 50_000, px, "normal",
                                equity=100_000, occupied=held_all)
    assert not ok and "6 open positions" in bad[0]["rejected"]
    ok, bad = risk.check_orders(cfg, [t("XLY", "SELL", 126, 100.0), t("EMR", "BUY", 100, 100.0)],
                                core, 50_000, px, "normal", equity=100_000, occupied=held_all)
    assert len(ok) == 2, "closing a name frees its slot"
