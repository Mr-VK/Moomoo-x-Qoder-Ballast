"""The Qoder desk spec: only the Executor may place orders; nobody may touch the live account."""
import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("qoder_deploy", ROOT / "scripts" / "qoder_deploy.py")
qd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qd)
DESK = yaml.safe_load((ROOT / "qoder" / "desk.yaml").read_text())


def _allowed(name):
    body = qd.agent_body(name, DESK["agents"][name], DESK, {s: s for s in
                         ["ballast-desk", "ballast-risk", "ballast-moomoo", "ballast-report", "ballast-catalyst"]},
                         {n: n for n in DESK["agents"]})
    mcp = [t for t in body["tools"] if t["type"] == "mcp_toolset"]
    if not mcp:
        return set(), set()
    cfg = mcp[0]["configs"]
    return ({c["name"] for c in cfg if c["enabled"]}, {c["name"] for c in cfg if not c["enabled"]})


def test_only_executor_places_orders():
    writes = set(DESK["moomoo_tools"]["order_write"])
    for name in DESK["agents"]:
        allowed, denied = _allowed(name)
        if name == "ballast-executor":
            assert writes <= allowed
        else:
            assert not (writes & allowed), name
            if allowed:
                assert writes <= denied, name


def test_live_tools_disabled_for_everyone():
    live = set(DESK["moomoo_tools"]["forbidden"])
    for name in DESK["agents"]:
        allowed, denied = _allowed(name)
        assert not (live & allowed)
        if allowed:
            assert live <= denied


def test_catalog_covers_every_tool():
    catalog = qd.tool_catalog(DESK)
    assert len(catalog) == 104, "keep qoder/moomoo_tools.txt in step with the server"
    for name in DESK["agents"]:
        allowed, denied = _allowed(name)
        if allowed:
            assert not (allowed & denied), name
            assert allowed | denied == catalog, f"{name} leaves a tool unconfigured"


def test_live_and_crypto_tools_disabled_for_everyone():
    catalog = qd.tool_catalog(DESK)
    never = {t for t in catalog if t.startswith("trading_order_") or t.startswith("crypto_")}
    for name in DESK["agents"]:
        allowed, denied = _allowed(name)
        assert not (never & allowed), name
        if allowed:
            assert never <= denied, name


def test_roster_is_three_workers_and_one_orchestrator():
    agents = DESK["agents"]
    assert set(agents) == {"ballast-strategist", "ballast-risk-officer", "ballast-executor",
                           "ballast-orchestrator"}
    coordinators = [n for n, a in agents.items() if a.get("multiagent")]
    assert coordinators == ["ballast-orchestrator"]
    assert set(agents["ballast-orchestrator"]["multiagent"]) == {
        "ballast-strategist", "ballast-risk-officer", "ballast-executor"}
    assert agents["ballast-orchestrator"]["moomoo"] == []
    assert "order_write" not in agents["ballast-risk-officer"]["moomoo"]


def test_strategist_has_the_research_and_sentiment_sources():
    groups = set(DESK["agents"]["ballast-strategist"]["moomoo"])
    assert {"research", "fundamentals", "sentiment", "screens", "watchlist"} <= groups
    catalog = qd.tool_catalog(DESK)
    for group in ("research", "fundamentals", "sentiment", "screens", "watchlist"):
        assert set(DESK["moomoo_tools"][group]) <= catalog


def test_deployments_reference_agents_and_dates():
    for row in DESK["deployments"]:
        assert row[1] in DESK["agents"]
        if row[2]:
            assert len(row[2].split()) == 5 and row[2].split()[3] == "11"
    for a in DESK["agents"].values():
        for child in a.get("multiagent", []):
            assert child in DESK["agents"] and not DESK["agents"][child].get("multiagent")


def test_snapshot_yfinance_picks_todays_bar(monkeypatch):
    import sys
    import types

    import pandas as pd

    from ballast import data

    idx = pd.to_datetime(["2026-11-16", "2026-11-17"])
    cols = pd.MultiIndex.from_product([["SPY", "OLD"], ["Open", "High", "Low", "Close", "Volume"]])
    df = pd.DataFrame([[1, 2, 0.5, 1.5, 10, 1, 1, 1, 1, 1], [2, 3, 1, 2.5, 20, None, None, None, None, None]],
                      index=idx, columns=cols)
    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(download=lambda *a, **k: df))
    snap = data.snapshot_yfinance(["SPY", "OLD", "NONE"], pd.Timestamp("2026-11-17"))
    assert snap == {"SPY": {"last": 2.5, "open": 2.0, "high": 3.0, "low": 1.0, "volume": 20.0}}
