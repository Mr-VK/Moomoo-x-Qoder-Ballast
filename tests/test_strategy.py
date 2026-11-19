from pathlib import Path

import pandas as pd

from ballast.risk import allowance
from ballast.strategy import build_plan, next_session


def test_weights_sum_to_one_and_respect_caps(cfg, bars):
    day = bars["SPY"].index[400]
    p = build_plan(cfg, bars, day)
    assert "SGOV" not in p.weights, "idle money stays in cash; SGOV is never a sleeve"
    risk = {s: w for s, w in p.weights.items() if s != "SGOV"}
    assert sum(risk.values()) <= cfg.portfolio.max_gross_risk + 1e-6
    assert 1 - sum(risk.values()) >= cfg.portfolio.min_cash_reserve - 1e-6
    for s, w in risk.items():
        assert w <= allowance(cfg, s) + 1e-6
        assert w <= cfg.portfolio.max_position_pct + 1e-6
    assert len(risk) <= cfg.portfolio.max_positions
    assert all(p.reasons[s] for s in p.weights)


def test_no_look_ahead(cfg, bars):
    day = bars["SPY"].index[450]
    full = build_plan(cfg, bars, day)
    cut = {s: df[df.index <= day] for s, df in bars.items()}
    assert build_plan(cfg, cut, day).weights == full.weights


def test_kill_modes_hold_only_cash(cfg, bars):
    day = bars["SPY"].index[400]
    for mode in ("kill_day", "kill_dd"):
        p = build_plan(cfg, bars, day, mode=mode)
        assert p.weights == {} and p.diagnostics["positions"] == 0


def test_soft_mode_halves_risk(cfg, bars):
    day = bars["SPY"].index[420]
    full = build_plan(cfg, bars, day)
    soft = build_plan(cfg, bars, day, mode="soft")
    assert soft.diagnostics["gross_risk"] <= full.diagnostics["gross_risk"] * 0.5 + 1e-3


def test_pre_holiday_overlay(cfg, bars):
    # shift synthetic data so 2026-11-24 is a session; the overlay should add SPY for the hold into 11-25
    shifted = {s: df.set_index(pd.bdate_range(end="2026-11-24", periods=len(df))) for s, df in bars.items()}
    day = pd.Timestamp("2026-11-24")
    assert next_session(day, cfg) == pd.Timestamp("2026-11-25")
    p = build_plan(cfg, shifted, day)
    assert "pre-holiday" in p.reasons.get("SPY", "")
    p2 = build_plan(cfg, shifted, pd.Timestamp("2026-11-23"))
    assert "pre-holiday" not in p2.reasons.get("SPY", "")


def test_next_session_skips_thanksgiving_and_weekend(cfg):
    assert next_session(pd.Timestamp("2026-11-25"), cfg) == pd.Timestamp("2026-11-27")
    assert next_session(pd.Timestamp("2026-11-20"), cfg) == pd.Timestamp("2026-11-23")


def test_growth_core_holds_index_only_in_uptrend(bars):
    from ballast import config
    g = config.load(str(Path(__file__).resolve().parent.parent / "config" / "growth.yaml"))
    day = bars["SPY"].index[450]
    p = build_plan(g, bars, day)
    for sym in ("SPY", "QQQ"):
        c = bars[sym]["close"][bars[sym].index <= day]
        up = c.iloc[-1] > c.rolling(200).mean().iloc[-1]
        assert (p.weights.get(sym, 0) > 0) == bool(up)
    assert sum(w for s, w in p.weights.items() if s != "SGOV") <= g.portfolio.max_gross_risk + 1e-6

def _dip_sleeve(cfg, name="stock_dip"):
    from ballast.config import Cfg
    return Cfg(next(sl for sl in cfg.get("dip_sleeves") if sl.get("name") == name))


def _day_below_sma5(cfg, bars, sleeve):
    from ballast.indicators import frame
    sym = next(s for s in (cfg.universe[sleeve.symbols] if isinstance(sleeve.symbols, str) else sleeve.symbols) if s in bars)
    f = frame(bars[sym])
    for i in range(300, len(f) - 1):
        if f["close"].iloc[i] < f["sma5"].iloc[i] and f.index[i] in bars["SPY"].index:
            return sym, i
    raise AssertionError("synthetic data has no close below its 5-day average")


def test_two_session_rule_cuts_a_loser_at_the_next_session(cfg, bars):
    from ballast.strategy import dip_sleeves
    sleeve = _dip_sleeve(cfg)
    sym, i = _day_below_sma5(cfg, bars, sleeve)
    day = bars[sym].index[i]
    close = float(bars[sym]["close"].iloc[i])
    held = {"sleeve": "stock_dip", "entry_price": close * 1.02, "entry_date": str(bars[sym].index[i - 1].date()),
            "atr": 1.0, "stop_price": close * 0.90}                 # far enough that the time rule fires, not the stop
    _, book, why = dip_sleeves(cfg, bars, day, {sym: held}, allow_entries=False)
    assert sym not in book
    assert "loser on day 1" in why[sym]


def test_two_session_rule_lets_a_winner_run_past_the_limit(cfg, bars):
    from ballast.strategy import dip_sleeves
    sleeve = _dip_sleeve(cfg)
    sym, i = _day_below_sma5(cfg, bars, sleeve)
    day = bars[sym].index[i]
    close = float(bars[sym]["close"].iloc[i])
    held = {"sleeve": "stock_dip", "entry_price": close * 0.5, "entry_date": str(bars[sym].index[i - 1].date()),
            "atr": 1.0}
    _, book, why = dip_sleeves(cfg, bars, day, {sym: held}, allow_entries=False)
    assert sym in book and sym not in why
