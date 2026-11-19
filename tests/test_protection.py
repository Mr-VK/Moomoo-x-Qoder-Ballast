"""Owner's 18 Nov rules: enter at a location that has room, bank profit in pieces, stage entries, count
overlapping bets once. These are the rules that would have blocked the six positions opened on 17 Nov."""
import numpy as np
import pandas as pd
import pytest

from ballast import catalyst, config, guided, indicators as ind, store
from ballast.config import Cfg

CFG = config.load("config/active.yaml")


def sleeve(cfg, name="stock_dip"):
    return Cfg(next(sl for sl in cfg["dip_sleeves"] if sl["name"] == name))


def row(close, sma5=None, sma200=90.0, high=None):
    return pd.Series({"close": close, "high": high if high is not None else close,
                      "sma5": sma5 if sma5 is not None else close * 1.02, "sma200": sma200})


def flat_bars(price=100.0, n=250):
    idx = pd.bdate_range("2025-11-03", periods=n)
    c = pd.Series(np.full(n, float(price)), index=idx)
    return pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 20e6})


# --- entry location ---------------------------------------------------------------------------------

def test_catalyst_long_needs_one_atr_of_air_above_the_200_day():
    df = flat_bars()
    idea = {"id": "i", "symbol": "NVDA", "side": "long", "instrument": "stock", "playbook": "catalyst_momentum",
            "catalyst": "x", "catalyst_strength": 3, "sources": ["u"], "target": 103.0, "stop": 99.5}
    sc = catalyst.score_idea(CFG, idea | {"entry": 100.5}, df)
    assert any("ATR above the 200-day" in f for f in sc["fails"]), sc
    sc = catalyst.score_idea(CFG, idea | {"entry": 105.0, "stop": 104.0, "target": 109.0}, df)
    assert not any("200-day" in f for f in sc["fails"]), sc


def test_catalyst_long_rejects_a_stop_far_below_the_200_day():
    df = flat_bars()
    idea = {"id": "i", "symbol": "NVDA", "side": "long", "instrument": "stock", "playbook": "catalyst_momentum",
            "catalyst": "x", "catalyst_strength": 3, "sources": ["u"], "entry": 106.0, "stop": 99.0, "target": 120.0}
    sc = catalyst.score_idea(CFG, idea, df)
    assert any("thesis dies before the stop" in f for f in sc["fails"]), sc


def test_dip_stop_lands_just_under_the_200_day():
    from ballast.strategy import _stop_price
    sl = sleeve(CFG)
    stop = _stop_price(sl, entry=104.0, atr=2.0, sma200=100.0)      # 1 ATR stop lands above the line
    assert stop == 102.0
    sl["stop_atr"] = 3.0                                            # a deep stop is floored under the 200-day
    stop = _stop_price(sl, entry=104.0, atr=2.0, sma200=100.0)
    assert stop == 99.5                                             # the 200-day line minus 0.25 ATR


def test_dip_entry_needs_the_cushion_and_says_why(cfg, bars):
    from ballast.strategy import dip_sleeves
    for sl in cfg["dip_sleeves"]:
        sl["rsi_entry"] = 101                                       # every symbol above its 200-day is a candidate
        sl["min_cushion_atr"] = 50                                  # ... and none has that much air
    _, book, why = dip_sleeves(cfg, bars, bars["SPY"].index[336], {})
    assert book == {}
    assert any(t.startswith("stock_dip entry skipped: only") for t in why.values()), why


# --- profit mechanics -------------------------------------------------------------------------------

def test_half_is_banked_at_the_target_and_the_runner_trails():
    from ballast.strategy import _hold_or_exit
    sl = sleeve(CFG)
    held = {"entry_price": 100.0, "atr": 4.0, "stop_price": 96.0, "high_water": 100.0}
    keep, why = _hold_or_exit(sl, held, row(104.5), "sma5", days=0)
    assert why is None and keep["scaled"] is True                   # +1 ATR: bank half, keep the runner
    assert keep["stop_price"] == 101.5                              # breakeven passed, then a 0.75 ATR trail
    keep, why = _hold_or_exit(sl, keep, row(101.0), "sma5", days=1)
    assert "stop 101.50" in why                                     # the runner gives back 0.75 ATR and leaves


def test_stop_moves_to_breakeven_after_half_an_atr():
    from ballast.strategy import _hold_or_exit
    sl = sleeve(CFG)
    keep, why = _hold_or_exit(sl, {"entry_price": 100.0, "atr": 4.0, "stop_price": 96.0}, row(102.1), "sma5", 0)
    assert why is None and keep["stop_price"] == 100.0 and not keep.get("scaled")


def test_entry_day_high_that_precedes_the_fill_never_trails_the_stop():
    from ballast.strategy import _hold_or_exit
    sl = sleeve(CFG)
    held = {"sleeve": "stock_dip", "entry_date": "2026-11-17", "entry_price": 199.82, "atr": 8.15}
    keep, why = _hold_or_exit(sl, held, row(199.82, sma5=214.0, sma200=197.38, high=211.0), "sma5", days=0)
    assert why is None and keep["high_water"] == 199.82            # CRM's 211 print came before the fill
    assert keep["stop_price"] < 199.82                              # the stop stays under the price
    keep, why = _hold_or_exit(sl, held, row(205.0, sma5=214.0, sma200=197.38, high=211.0), "sma5", days=1)
    assert keep["high_water"] == 211.0 and keep["stop_price"] == 204.8875  # held overnight: the high counts


def test_an_entry_never_filled_is_dropped_from_the_book():
    from ballast import live
    notes = []
    mr = {"EMR": {"entry_date": "2026-11-17", "entry_price": 161.24},
          "CRM": {"entry_date": "2026-11-17", "entry_price": 199.82}}
    out = live._prune_book(dict(mr), {"CRM": 75}, pd.Timestamp("2026-11-18"), notes)
    assert "EMR" not in out and "CRM" in out and "never filled" in notes[0]


def test_guided_banks_half_then_trails(cfg, state_dir):
    g = {"qty": 16, "entry": 740.0, "stop": 718.0, "target": 785.0, "atr10": 14.8, "opened": "2026-11-17",
         "max_sessions": 10, "status": "open", "ticket": "T", "winner_max_sessions": 5}
    store.write("guided.json", {"SPY": g})
    ex = guided.exits(cfg, "2026-11-17", {"SPY": 763.0}, {"SPY": 16}, {"SPY": 0})
    assert len(ex) == 1 and ex[0]["qty"] == 8 and "bank half" in ex[0]["reason"]
    assert guided.book()["SPY"]["scaled"] is True
    assert guided.exits(cfg, "2026-11-18", {"SPY": 800.0}, {"SPY": 8}, {"SPY": 1}) == []
    assert guided.book()["SPY"]["stop"] == 785.2                    # 1 ATR under the high
    ex = guided.exits(cfg, "2026-11-18", {"SPY": 780.0}, {"SPY": 8}, {"SPY": 1})
    assert len(ex) == 1 and ex[0]["qty"] == 8 and "stop 785.2" in ex[0]["reason"]


def test_guided_stop_goes_to_breakeven(cfg, state_dir):
    store.write("guided.json", {"SPY": {"qty": 16, "entry": 740.0, "stop": 718.0, "target": 785.0, "atr10": 14.8,
                                       "opened": "2026-11-17", "max_sessions": 10, "status": "open"}})
    assert guided.exits(cfg, "2026-11-17", {"SPY": 748.0}, {"SPY": 16}, {"SPY": 0}) == []
    assert guided.book()["SPY"]["stop"] == 740.0


def test_a_recovery_to_breakeven_banks_the_small_gain():
    from ballast.strategy import _hold_or_exit
    sl = sleeve(CFG)
    held = {"entry_price": 100.0, "atr": 4.0, "stop_price": 96.0, "low_water": 94.0}
    keep, why = _hold_or_exit(sl, held, row(100.5), "sma5", days=1)
    assert "breakeven" in why and "bank the small gain" in why
    keep, why = _hold_or_exit(sl, held, row(102.1), "sma5", days=1)      # running again: let it run
    assert why is None and keep["stop_price"] == 100.0
    keep, why = _hold_or_exit(sl, {"entry_price": 100.0, "atr": 4.0, "stop_price": 96.0}, row(100.5), "sma5", 1)
    assert why is None, "never under the entry means nothing to bank"


def test_guided_banks_a_breakeven_recovery(cfg, state_dir):
    store.write("guided.json", {"SPY": {"qty": 16, "entry": 740.0, "stop": 700.0, "target": 785.0, "atr10": 14.8,
                                       "opened": "2026-11-17", "max_sessions": 10, "status": "open",
                                       "low_water": 715.0}})
    ex = guided.exits(cfg, "2026-11-17", {"SPY": 741.0}, {"SPY": 16}, {"SPY": 0})
    assert len(ex) == 1 and "breakeven" in ex[0]["reason"] and ex[0]["qty"] == 16
    assert guided.exits(cfg, "2026-11-17", {"SPY": 748.0}, {"SPY": 16}, {"SPY": 0}) == []   # +0.5 ATR: hold


def mini(closes):
    idx = pd.bdate_range("2026-11-03", periods=len(closes))
    c = pd.Series(closes, dtype=float, index=idx)
    return pd.DataFrame({"open": c, "high": c * 1.001, "low": c * 0.999, "close": c, "volume": 1e6})


def test_guided_day_two_cut_needs_the_five_day_too(cfg, state_dir):
    store.write("guided.json", {"SPY": {"qty": 16, "entry": 740.0, "stop": 700.0, "target": 800.0, "atr10": 14.8,
                                       "opened": "2026-11-17", "max_sessions": 2, "status": "open"}})
    up = mini([720, 722, 724, 726, 728, 730, 732, 734, 736, 738])   # 5-day 734: below entry, above the 5-day
    assert guided.exits(cfg, "2026-11-18", {"SPY": 738.0}, {"SPY": 16}, {"SPY": 1}, bars={"SPY": up}) == []
    down = mini([760, 762, 764, 766, 768, 770, 772, 774, 776, 738])  # 5-day 765: below both
    ex = guided.exits(cfg, "2026-11-18", {"SPY": 738.0}, {"SPY": 16}, {"SPY": 1}, bars={"SPY": down})
    assert ex and "loser at the next session" in ex[0]["reason"]


# --- staging and correlation ------------------------------------------------------------------------

def test_entries_are_staged_two_per_session(cfg, bars):
    from ballast.strategy import dip_sleeves
    for sl in cfg["dip_sleeves"]:
        sl["rsi_entry"] = 101
        sl["min_cushion_atr"] = -99
    day = bars["SPY"].index[336]                                    # SPY above its 200-day that week
    _, book, why = dip_sleeves(cfg, bars, day, {})
    assert len(book) == 2, book
    assert any("staged" in t for t in why.values())


def test_a_cut_blocks_new_entries_in_the_same_session(cfg, bars):
    from ballast.strategy import dip_sleeves
    for sl in cfg["dip_sleeves"]:
        sl["rsi_entry"] = 101
        sl["min_cushion_atr"] = -99
    sym = "CRM"
    f = ind.frame(bars[sym])
    i = next(i for i in range(300, len(f)) if f["close"].iloc[i] < f["sma5"].iloc[i])
    day = f.index[i]
    close = float(f["close"].iloc[i])
    held = {"sleeve": "stock_dip", "entry_price": close * 1.02, "entry_date": str(f.index[i - 1].date()),
            "atr": 2.0, "stop_price": close - 6.0}                  # red and below the 5-day: cut today
    _, book, why = dip_sleeves(cfg, bars, day, {sym: held})
    assert book == {}, book
    assert "loser on day 1" in why[sym]
    assert any("no new risk in the same session" in t for t in why.values())


def test_correlation_cap_counts_overlapping_names():
    from ballast.strategy import correlation_cap
    w = {"SPY": 0.20, "DIA": 0.15, "XLY": 0.15, "NVDA": 0.20}
    notes = []
    out = correlation_cap(CFG, w, {"AMZN": 0.12}, notes)
    assert out["SPY"] + out["DIA"] + out["XLY"] <= 0.35 - 0.12 + 1e-9
    assert out["NVDA"] == pytest.approx(0.20)                       # a different bet is untouched
    assert notes and "us_large_beta" in notes[0]


def test_a_dated_event_holds_a_position_through_the_breakeven_band(cfg, state_dir):
    store.write("guided.json", {"AMZN": {"qty": 46, "entry": 257.29, "stop": 246.31, "target": 273.76,
                                         "atr10": 10.98, "opened": "2026-11-17", "max_sessions": 2,
                                         "status": "open", "low_water": 256.0, "hold_through": "2026-11-19"}})
    assert guided.exits(cfg, "2026-11-18", {"AMZN": 258.0}, {"AMZN": 46}, {"AMZN": 1}) == []
    ex = guided.exits(cfg, "2026-11-20", {"AMZN": 258.0}, {"AMZN": 46}, {"AMZN": 3})
    assert len(ex) == 1 and "breakeven" in ex[0]["reason"]
    assert guided.exits(cfg, "2026-11-18", {"AMZN": 250.0}, {"AMZN": 46}, {"AMZN": 1}) == []
    ex = guided.exits(cfg, "2026-11-18", {"AMZN": 245.0}, {"AMZN": 46}, {"AMZN": 1})
    assert len(ex) == 1 and "stop" in ex[0]["reason"]       # the stop is never held back


def test_a_better_fill_becomes_the_book_entry(cfg, state_dir):
    from ballast import live
    store.write("state.json", {"mr": {"CRM": {"sleeve": "stock_dip", "entry_date": "2026-11-17",
                                              "entry_price": 199.815, "atr": 8.15}}})
    store.write("fills.json", [{"ticket_id": "t1", "day": "2026-11-17", "symbol": "US.CRM", "side": "BUY",
                                "qty": 75, "price": 197.771}])
    store.log("orders", {"id": "t1", "sleeve": "core", "side": "BUY", "symbol": "CRM", "qty": 75})
    live.record_fills(cfg)
    assert store.read("state.json")["mr"]["CRM"]["entry_price"] == 197.771
    assert any(r.get("kind") == "entry_price_corrected" for r in store.read_log("notes"))
