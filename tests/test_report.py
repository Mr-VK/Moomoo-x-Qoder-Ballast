import json


def _status(**over):
    st = {"as_of": "2026-11-17T14:31:00-05:00", "profile": "active", "equity": 100_120.0,
          "cash": 60_000.0, "start_equity": 100_000.0, "contest_return": 0.0012, "day_pnl": 0.0004,
          "mode": "normal", "peak_equity": 100_200.0, "drawdown": -0.0008, "stop_file": False,
          "positions": [{"symbol": "SPY", "qty": 10, "price": 500.0, "value": 5000.0, "weight": 0.05,
                         "sleeve": "core", "entry": 495.0, "stop": None, "target": None,
                         "unrealized": 50.0, "at_risk": 0.0},
                        {"symbol": "NVDA", "qty": 20, "price": 190.0, "value": 3800.0, "weight": 0.038,
                         "sleeve": "catalyst", "entry": 185.0, "stop": 180.0, "target": 200.0,
                         "unrealized": 100.0, "at_risk": 100.0}],
          "orders_today": [], "fills_today": [], "ideas_today": [], "notes_today": [], "agents": {},
          "equity_curve": [{"day": "2026-11-17", "equity": 100_120.0}],
          "limits": {"daily_soft_stop": -0.02, "daily_kill": -0.03, "drawdown_kill": -0.06,
                     "catalyst_min_score": 70}}
    st.update(over)
    return st


def test_dashboard_is_self_contained(state_dir):
    from ballast import report
    report.OUT.mkdir(parents=True, exist_ok=True)
    (report.OUT / "status.json").write_text(json.dumps(_status()))
    p = report.write_dashboard()
    assert p and p.name == "dashboard.html"
    html = p.read_text()
    assert "const MIN" in html and "100120" in html
    assert ">Refresh now<" in html and "auto refresh in" in html
    assert "Market is closed" in html or "Live:" in html or "Aging:" in html


def test_dashboard_escapes_script_breakout(state_dir):
    from ballast import report
    payload = "</script><script>alert(1)</script>"
    st = _status(notes_today=[{"role": "strategist", "thesis": payload}])
    report.OUT.mkdir(parents=True, exist_ok=True)
    (report.OUT / "status.json").write_text(json.dumps(st))
    html = report.write_dashboard().read_text()
    assert payload not in html
    assert "\\u003c/script>" in html


def test_dashboard_has_trade_history_with_rationale(state_dir):
    from ballast import report
    st = _status(trades=[{"symbol": "AAPL", "side": "long", "sleeve": "core", "qty": 10,
                          "entry": 100.0, "entry_day": "2026-11-17", "entry_at": "09:31",
                          "exit": 110.0, "exit_day": "2026-11-17", "exit_at": "15:20", "hold": "5h 49m",
                          "pnl": 100.0, "ret_pct": 10.0, "outcome": "win",
                          "entry_reason": "stock_dip entry: RSI(2) 4.0", "exit_reason": "recovered above 5-day",
                          "playbook": "pullback_bounce", "score": 0}],
                 trade_stats={"closed": 1, "wins": 1, "losses": 0, "win_rate": 1.0,
                              "avg_win": 100.0, "avg_loss": None, "profit_factor": None,
                              "expectancy": 100.0, "realized": 100.0})
    report.OUT.mkdir(parents=True, exist_ok=True)
    (report.OUT / "status.json").write_text(json.dumps(st))
    html = report.write_dashboard().read_text()
    assert "Trade history" in html and "Why entered" in html and "Why exited" in html
    assert "function tradeHistory" in html and "trade_stats" in html


def test_dashboard_without_status_is_a_noop(state_dir):
    from ballast import report
    assert report.write_dashboard() is None


def test_guided_position_carries_entry_stop_and_plan(state_dir, cfg):
    from ballast import report, store
    store.write("account.json", {"as_of": "2026-11-17T14:31:00+00:00", "cash": 88_120.0,
                                 "positions": {"SPY": 16}, "prices": {"SPY": 740.0}})
    store.write("guided.json", {"SPY": {"qty": 16, "entry": 739.5, "stop": 718.16, "target": 784.77,
                                        "max_sessions": 10, "status": "open",
                                        "note": "owner-guided starter: index dip"}})
    p = report.write_status(cfg)
    st = json.loads(p.read_text())
    row = next(r for r in st["positions"] if r["symbol"] == "SPY")
    assert row["sleeve"] == "guided" and row["entry"] == 739.5
    assert row["unrealized"] == round((740.0 - 739.5) * 16, 2)
    assert row["stop"] == 718.16 and row["target"] == 784.77
    assert st["positions_summary"]["count"] == 1


def test_dashboard_positions_sit_under_the_headline_cards(state_dir):
    from ballast import report
    report.OUT.mkdir(parents=True, exist_ok=True)
    (report.OUT / "status.json").write_text(json.dumps(_status()))
    html = report.write_dashboard().read_text()
    assert html.index('id="tiles"') < html.index('id="positions"') < html.index('id="curve"')
    assert "positions_summary" in html and "Flat: all cash" in html
