import json

import pytest

from ballast import cli, store
from ballast.config import symbols


def _session(day, capsys):
    assert cli.main(["--day", day, "session-info"]) == 0
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("day", ["2026-11-21", "2026-11-22"])
def test_weekends_never_trade(day, cfg, state_dir, capsys):
    out = _session(day, capsys)
    assert out["is_session"] is False


def test_thanksgiving_is_closed(cfg, state_dir, capsys):
    out = _session("2026-11-26", capsys)
    assert out["is_session"] is False


def test_calendar_closed_day_wins_over_the_default(cfg, state_dir, capsys):
    store.write("calendar.json", {"2026-11-25": {"type": "HOLIDAY", "seconds": 0}})
    out = _session("2026-11-25", capsys)
    assert out["is_session"] is False


def test_half_day_closes_at_one(cfg, state_dir, capsys):
    out = _session("2026-11-27", capsys)
    assert out["is_session"] is True and out["half_day"] is True
    assert out["close_et"] == "13:00"


def test_normal_session(cfg, state_dir, capsys):
    out = _session("2026-11-17", capsys)
    assert out["is_session"] is True and out["half_day"] is False


def test_theme_radar_is_us_only_and_inside_the_universe(cfg):
    research = cfg.get("research") or {}
    assert research.get("market") == "US"
    themes = research.get("themes") or []
    assert len(themes) >= 4
    allowed = set(symbols(cfg))
    for theme in themes:
        assert theme.get("symbols"), theme
        assert set(theme["symbols"]) <= allowed, theme["name"]
    events = {e["date"]: e["event"] for e in research.get("events") or []}
    assert "2026-11-17" in events and "NVDA" in events["2026-11-17"]
    assert "2026-11-18" in events and "FOMC" in events["2026-11-18"]
    assert "2026-11-26" in events
