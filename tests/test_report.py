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


def test_dashboard_without_status_is_a_noop(state_dir):
    from ballast import report
    assert report.write_dashboard() is None
