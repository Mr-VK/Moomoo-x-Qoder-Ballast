"""Per-setup playbooks: the plan an idea claims must fit the session, horizon, stop and reward:risk,
and the guard trails the stop the way that plan says."""
import numpy as np
import pandas as pd

from ballast import catalyst, config, orders, playbooks, trades

CFG = config.load("config/active.yaml")


def bars(price=100.0, n=80, trend=0.002, vol=20e6):
    idx = pd.bdate_range("2026-07-01", periods=n)
    c = price * np.cumprod(np.full(n, 1 + trend)) / (1 + trend) ** n
    return pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": vol}, index=idx)


def idea(**k):
    base = {"id": "i1", "symbol": "NVDA", "side": "long", "instrument": "stock", "entry": 100.0, "stop": 98.5,
            "target": 102.25, "playbook": "catalyst_momentum", "catalyst_strength": 3, "sources": ["https://x"]}
    return base | k


def test_every_catalyst_idea_needs_a_known_playbook():
    df = {"NVDA": bars()}
    tk, rows = catalyst.tickets_from_ideas(CFG, "2026-11-17", [idea(playbook=None)], df, 100_000)
    assert not tk and "playbook must be one of" in rows[0]["decision"]
    tk, rows = catalyst.tickets_from_ideas(CFG, "2026-11-17", [idea(playbook="yolo")], df, 100_000)
    assert not tk and "playbook must be one of" in rows[0]["decision"]
    tk, rows = catalyst.tickets_from_ideas(CFG, "2026-11-17", [idea(playbook="pullback_bounce")], df, 100_000)
    assert not tk, "a rule-based sleeve is not a catalyst playbook"


def test_session_horizon_and_stop_bands_are_enforced():
    df = {"NVDA": bars()}
    pb = playbooks.check(CFG, idea(playbook="gap_fill_fade", session="pre"), 2.0, 0.75, 3.0)
    assert any("regular session" in f for f in pb["fails"])
    pb = playbooks.check(CFG, idea(playbook="opening_range_break", horizon="swing"), 2.0, 0.75, 3.0)
    assert any("holds intraday" in f for f in pb["fails"])
    pb = playbooks.check(CFG, idea(playbook="opening_range_break"), 2.0, 2.5, 3.0)
    assert any("outside the opening_range_break band" in f for f in pb["fails"])
    pb = playbooks.check(CFG, idea(playbook="catalyst_momentum"), 2.0, 0.75, 2.2)
    assert any("ceiling 1.5" in f for f in pb["fails"]), pb["fails"]


def test_after_hours_and_opening_range_windows():
    df = {"NVDA": bars()}
    tk, rows = catalyst.tickets_from_ideas(CFG, "2026-11-17", [idea(session="post")], df, 100_000)
    assert tk, rows                                               # strength 3 is enough for after hours
    tk, rows = catalyst.tickets_from_ideas(CFG, "2026-11-17", [idea(session="post", catalyst_strength=2)],
                                           df, 100_000)
    assert not tk and "after-hours" in rows[0]["decision"]
    tk, rows = catalyst.tickets_from_ideas(CFG, "2026-11-17",
                                           [idea(playbook="opening_range_break", target=101.5)],
                                           df, 100_000, now_hhmm="08:45")
    assert not tk and "start at 09:45" in rows[0]["decision"]
    tk, rows = catalyst.tickets_from_ideas(CFG, "2026-11-17",
                                           [idea(playbook="opening_range_break", target=101.5)],
                                           df, 100_000, now_hhmm="09:50")
    assert tk, rows


def test_ticket_carries_the_plan_and_guard_trails_by_it():
    df = {"NVDA": bars()}
    tk, _ = catalyst.tickets_from_ideas(CFG, "2026-11-17", [idea()], df, 100_000)
    t = tk[0]
    assert t["playbook"] == "catalyst_momentum" and t["playbook_rules"]["trail_atr"] == 1.5
    book = catalyst.apply_fill({}, t, {"qty": t["qty"], "price": 100.0, "day": "2026-11-17"})
    assert book["NVDA"]["playbook"] == "catalyst_momentum" and book["NVDA"]["atr"] > 0
    # +1R: the profit lock keeps 0.25R, so the winner is never handed back ...
    moves = catalyst.trail_stops(book, {"NVDA": 101.6})
    assert book["NVDA"]["stop"] == 100.38 and moves
    # ... and then trails 1.5 ATR behind the high
    catalyst.trail_stops(book, {"NVDA": 104.0})
    assert book["NVDA"]["stop"] == round(104.0 - 1.5 * book["NVDA"]["atr"], 2)
    # a losing trade keeps its original stop
    short = catalyst.apply_fill({}, t | {"position_side": "short", "stop": 101.5}, {"qty": 5, "price": 100.0})
    assert short["NVDA"]["stop"] == 101.5
    assert catalyst.trail_stops(short, {"NVDA": 100.8}) == []


def test_rule_sleeve_and_cli_tickets_name_their_playbook():
    tk = orders.make_tickets(CFG, "2026-11-17", {"NVDA": 0.15}, {}, 100_000, {"NVDA": 100.0},
                             reasons={"NVDA": "stock_dip entry"}, equity=100_000,
                             playbooks={"NVDA": "pullback_bounce"})
    assert tk and tk[0]["playbook"] == "pullback_bounce"


def test_playbook_stats_group_closed_trades():
    closed = [{"playbook": "catalyst_momentum", "pnl": 100.0}, {"playbook": "catalyst_momentum", "pnl": -50.0},
              {"playbook": "opening_range_break", "pnl": -20.0}, {"playbook": None, "pnl": 10.0}]
    rows = {r["playbook"]: r for r in trades.playbook_stats(closed)}
    assert rows["catalyst_momentum"]["closed"] == 2 and rows["catalyst_momentum"]["realized"] == 50.0
    assert rows["opening_range_break"]["win_rate"] == 0.0
    assert rows["unlabeled"]["closed"] == 1
