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
