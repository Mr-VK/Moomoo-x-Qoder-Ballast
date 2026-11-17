"""The Analyst is a question desk: no MCP server, no order tools, no write tools, six A2A skills."""
import importlib.util
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("qoder_forward", ROOT / "scripts" / "qoder_forward.py")
fwd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fwd)
DESK = yaml.safe_load((ROOT / "qoder" / "desk.yaml").read_text())


def test_template_cannot_trade_or_write():
    body = fwd.template_body(DESK, "env_1")
    tools = body["tools"][0]["enabled_tools"]
    assert "Write" not in tools and "Edit" not in tools
    assert "mcp_servers" not in body
    blob = json.dumps(body)
    assert "mcp_toolset" not in blob
    assert "sim_trade_input_order" not in blob and "trading_order_place" not in blob
    assert "crypto_account_create_order" not in blob
    assert "refuse" in body["system"].lower() and "executor" in body["system"].lower()


def test_a2a_has_six_read_only_skills():
    body = fwd.template_body(DESK, "env_1")
    assert body["a2a"]["enabled"] is True
    assert {s["id"] for s in body["a2a"]["skills"]} == {
        "portfolio", "strategy", "risk", "screening", "planning", "sentiment"}


def test_dry_run_redacts_the_github_token(monkeypatch):
    monkeypatch.setenv("QODER_GITHUB_TOKEN", "github_pat_SECRET")
    body = fwd.template_body(DESK, "env_1")
    assert body["github_repositories"]["ballast"]["authorization_token"] == "github_pat_SECRET"
    assert "github_pat_SECRET" not in json.dumps(fwd.redact(body))


def test_model_never_sends_effort_to_the_auto_router():
    assert fwd.model_of(DESK, "standard") == "auto"
    assert fwd.model_of(DESK, "cheap") == "auto"
    desk = DESK | {"models": {"standard": {"id": "sonus", "effort": "high"}}}
    assert fwd.model_of(desk, "standard") == {"id": "sonus", "effort": "high"}
