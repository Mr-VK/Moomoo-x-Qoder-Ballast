"""Owner-guided sleeve: its own stop/target/time exits, invisible to the rule-based plan."""
import numpy as np

from ballast import guided, live, store


def put(**over):
    g = {"qty": 16, "entry": 740.0, "stop": 718.0, "target": 785.0, "atr10": 14.8,
         "opened": "2026-11-17", "max_sessions": 10, "status": "open", "ticket": "2026-11-17-G-SPY-1"}
    g.update(over)
    store.write("guided.json", {"SPY": g})


def test_stop_hit_becomes_a_sell(cfg, state_dir):
    put()
    ex = guided.exits(cfg, "2026-11-17", {"SPY": 710.0}, {"SPY": 16}, {"SPY": 0})
    assert len(ex) == 1 and ex[0]["side"] == "SELL" and ex[0]["qty"] == 16
    assert "stop" in ex[0]["reason"] and ex[0]["sleeve"] == "guided"


def test_target_reached_closes_it(cfg, state_dir):
    put()
    ex = guided.exits(cfg, "2026-11-17", {"SPY": 790.0}, {"SPY": 16}, {"SPY": 1})
    assert len(ex) == 1 and "target" in ex[0]["reason"]


def test_time_limit_and_kill(cfg, state_dir):
    put()
    assert "held 10 sessions" in guided.exits(cfg, "2026-11-27", {"SPY": 740.0}, {"SPY": 16}, {"SPY": 10})[0]["reason"]
    kill = guided.exits(cfg, "2026-11-17", {"SPY": 740.0}, {"SPY": 16}, {"SPY": 0}, mode="kill_day")
    assert len(kill) == 1 and "kill switch" in kill[0]["reason"]


def test_pending_entry_is_inert_and_sells_cannot_exceed_the_position(cfg, state_dir):
    put(status="pending")
    assert guided.exits(cfg, "2026-11-17", {"SPY": 700.0}, {"SPY": 16}, {"SPY": 0}) == []
    put()
    ex = guided.exits(cfg, "2026-11-17", {"SPY": 700.0}, {"SPY": 6}, {"SPY": 0})
    assert ex[0]["qty"] == 6


def test_core_positions_leave_the_guided_book_alone(cfg, state_dir):
    put()
    acct = {"cash": 76000.0, "positions": {"SPY": 16, "MSFT": 10}, "prices": {"SPY": 740.0, "MSFT": 520.0}}
    hold = live.core_positions(cfg, acct)
    assert "SPY" not in hold and hold["MSFT"] == 10


def test_core_positions_leave_owner_hand_trades_alone(cfg, state_dir):
    """20 Nov: the owner hand-bought 100 NVDA, a core-universe name, and plan read it as a zero-target core
    position and wrote a SELL 100 exit ticket. Owner trades are recorded and marked, never exited."""
    store.write("owner_book.json", {"NVDA": {"qty": 100, "entry": 139.0, "opened": "2026-11-20",
                                             "note": "owner hand trade"}})
    acct = {"cash": 43000.0, "positions": {"NVDA": 100, "MSFT": 10}, "prices": {"NVDA": 140.7, "MSFT": 520.0}}
    hold = live.core_positions(cfg, acct)
    assert "NVDA" not in hold and hold["MSFT"] == 10


def test_reconcile_drops_a_closed_position_only(state_dir):
    put()
    store.write("guided.json", {"SPY": {**guided.book()["SPY"]},
                                "AMZN": {**guided.book()["SPY"], "ticket": "2026-11-17-G-AMZN-1", "qty": 46}})
    b = guided.reconcile("2026-11-17", {"AMZN": 46})
    assert list(b) == ["AMZN"]
    # No exit price is known, so no fake fill: the close is noted, not journaled at price None.
    fills = [r for r in store.read_log("fills") if r.get("symbol") == "SPY" and r.get("side") == "CLOSE"]
    assert not fills
    notes = [n for n in store.read_log("notes") if "SPY" in str(n.get("note"))]
    assert notes and "do not invent one" in notes[-1]["note"]


def test_record_fills_opens_the_guided_entry(cfg, state_dir):
    put(status="pending")
    store.log("orders", {"id": "2026-11-17-G-SPY-1", "sleeve": "guided", "playbook": "owner_guided",
                         "reason": "owner-guided index starter", "stop": 718.16, "target": 784.77})
    store.write("fills.json", [{"day": "2026-11-17", "symbol": "US.SPY", "side": "BUY", "qty": 16, "price": 742.2,
                                "order_id": "3305679", "ticket_id": "2026-11-17-G-SPY-1"}])
    live.record_fills(cfg)
    g = guided.book()["SPY"]
    assert g["status"] == "open" and g["entry"] == 742.2 and g["qty"] == 16
    last = store.read_log("fills")[-1]
    assert last["sleeve"] == "guided" and last["reason"] == "owner-guided index starter"
    assert guided.open_symbols() == {"SPY"}


def test_loser_is_cut_at_the_next_session(cfg, state_dir):
    put(max_sessions=2, winner_max_sessions=5)
    assert guided.exits(cfg, "2026-11-17", {"SPY": 735.0}, {"SPY": 16}, {"SPY": 0}) == []
    ex = guided.exits(cfg, "2026-11-18", {"SPY": 735.0}, {"SPY": 16}, {"SPY": 1})
    assert len(ex) == 1 and "loser at the next session" in ex[0]["reason"]


def test_winner_is_held_inside_the_cap(cfg, state_dir):
    put(max_sessions=2, winner_max_sessions=5)
    assert guided.exits(cfg, "2026-11-18", {"SPY": 745.0}, {"SPY": 16}, {"SPY": 1}) == []
    ex = guided.exits(cfg, "2026-11-24", {"SPY": 745.0}, {"SPY": 16}, {"SPY": 5})
    assert len(ex) == 1 and "hard cap" in ex[0]["reason"]
