#!/usr/bin/env python3
"""Create the read-only Ballast Analyst on the Qoder Forward API (dry run by default).

The Analyst is a question desk, not a trader. The template grants no moomoo MCP server and no order tools,
excludes Write/Edit, and the system prompt refuses order requests. Its only job is to answer the owner and
the judges from the repo, citing the file each number came from.

  export QODER_PAT=...                 # console -> Settings -> Personal access tokens
  export QODER_GITHUB_TOKEN=github_pat_...   # fine-grained, Mr-VK/Ballast: Contents R, Metadata R
  python scripts/qoder_forward.py                 # dry run: prints every request, spends nothing
  python scripts/qoder_forward.py --apply         # environment, template, identity, ids saved
  python scripts/qoder_forward.py --apply --test  # also one 5-credit test session

Ids are saved in qoder/analyst.json (no secrets). API shape: docs/QODER_BUILD.md section 2.
"""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BASE = os.environ.get("QODER_FORWARD_BASE", "https://api.qoder.com/api/v1/forward")
STATE = ROOT / "qoder" / "analyst.json"
REPO_URL = os.environ.get("BALLAST_REPO_URL", "https://github.com/Mr-VK/Ballast")
MOUNT = "/data/workspace/ballast"

SYSTEM = """You are the Ballast Analyst, the question desk of the Ballast trading agents.

You are read-only. You never place, modify or cancel an order, never write to state/ or config/, and never
run a command that trades. If asked to trade or to change a limit, refuse and explain that only the Executor
places paper orders and only the owner approves limits.

Start by reading SKILLS.md and HANDOFF.md, then use these sources:
- Portfolio: state/account.json, state/catalyst_book.json, reports/status.json, state/journal/equity.jsonl.
- Plan: state/plan.json, state/journal/decisions.jsonl, notes.jsonl, ideas.jsonl and orders.jsonl.
- Risk: state/state.json and config/active.yaml.
- Strategy: docs/PRD.md, docs/SPEC.md, docs/PLAN.md, docs/RESEARCH.md and docs/DECISIONS.md.
- Screening: describe how ballast/catalyst.py would score an idea, using the rules in docs/SPEC.md; do not
  write to state/.
- Sentiment and fundamentals: WebSearch only, with the source URL cited.

Every number gets its source file. Say when data is stale (reports/status.json has as_of) and never guess a
price or a fill. Be brief and plain: the owner and the judges are the readers. Nothing you say is investment
advice."""

A2A = [
    {"id": "portfolio", "name": "Portfolio",
     "description": "Open positions, cash, equity and P&L, from reports/status.json and state/account.json."},
    {"id": "strategy", "name": "Strategy",
     "description": "The stock dip-buy core and the catalyst sleeve, and why each rule exists."},
    {"id": "risk", "name": "Risk",
     "description": "Risk mode, kill switches, position limits and money at risk."},
    {"id": "screening", "name": "Screening",
     "description": "How an idea would score 0-100, and which hard filter or score part decides it."},
    {"id": "planning", "name": "Planning",
     "description": "Today's plan, approvals, rejections and the reasons recorded in the journal."},
    {"id": "sentiment", "name": "Sentiment",
     "description": "News, macro and sector context, with sources cited."},
]


def api(method: str, path: str, body=None, apply: bool = False):
    url = path if path.startswith("http") else f"{BASE}{path}"
    if not apply:
        print(f"DRY {method} {url}\n{json.dumps(redact(body), indent=2)[:4000]}\n")
        return {"id": f"dry_{path.strip('/').replace('/', '_')}", "version": 1}
    headers = {"Authorization": f"Bearer {os.environ['QODER_PAT']}", "Content-Type": "application/json"}
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        print(f"ERROR {e.code} {method} {url}: {e.read().decode()[:2000]}")
        raise


def redact(body):
    if not isinstance(body, dict):
        return body
    out = json.loads(json.dumps(body))
    for repo in (out.get("github_repositories") or {}).values():
        if repo.get("authorization_token"):
            repo["authorization_token"] = "***redacted***"
    return out


def model_of(desk: dict, tier: str):
    m = desk["models"][tier]
    if m.get("effort") and m["id"] != "auto":     # the API rejects effort on the auto router
        return {"id": m["id"], "effort": m["effort"]}
    return m["id"]


def environment_body() -> dict:
    req = [ln.split("#")[0].strip() for ln in (ROOT / "requirements.txt").read_text().splitlines()]
    return {"name": "ballast-analyst",
            "description": "Read-only Q&A environment for the Ballast paper-trading desk",
            "config": {"type": "cloud", "packages": {"pip": [r for r in req if r] + ["yfinance>=0.2"]},
                       "setup_script": "set -euo pipefail\ngit config --global user.name 'Ballast analyst'\n"
                                       "git config --global user.email 'ballast-desk@users.noreply.github.com'\n"}}


def template_body(desk: dict, env_id: str) -> dict:
    token = os.environ.get("QODER_GITHUB_TOKEN", "")
    body = {
        "name": "ballast-analyst",
        "description": "Read-only question desk for the Ballast paper-trading agents",
        "model": model_of(desk, "standard"),
        "environment_id": env_id,
        "system": SYSTEM,
        "max_tool_rounds": 30,
        "tools": [{"type": "agent_toolset_20260401",
                   "enabled_tools": ["Bash", "Read", "Glob", "Grep", "WebSearch", "WebFetch"]}],
        "managed_tool_config": {"enabled_tools": ["schedule"]},
        "github_repositories": {"ballast": {"url": REPO_URL, "mount_path": MOUNT}},
        "environment_variables": {"BALLAST_CONFIG": "config/active.yaml"},
        "a2a": {"enabled": True,
                "description": "Ask the Ballast paper-trading desk about positions, risk, plans and ideas. "
                               "Read-only; cannot trade.",
                "skills": A2A},
        "metadata": {"project": "ballast", "role": "analyst"},
    }
    if token:
        body["github_repositories"]["ballast"]["authorization_token"] = token
    return body


def save(st: dict, apply: bool) -> None:
    if not apply:
        return
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, indent=2))


def find_environment(name: str) -> str | None:
    """Reuse the environment a previous failed run already created instead of making a duplicate."""
    try:
        res = api("GET", "/environments", apply=True)
    except Exception:
        return None
    items = res.get("data") or res.get("environments") or (res if isinstance(res, list) else [])
    for e in items:
        if isinstance(e, dict) and e.get("name") == name:
            return e.get("id")
    return None


def ask(session_id: str, question: str, apply: bool) -> None:
    api("POST", f"/sessions/{session_id}/events",
        {"events": [{"type": "user.message", "content": [{"type": "text", "text": question}]}]}, apply=apply)
    if not apply:
        return
    for _ in range(60):
        time.sleep(2)
        events = api("GET", f"/sessions/{session_id}/events", apply=True)
        msgs = [e for e in (events.get("events") or events.get("data") or []) if e.get("type") == "agent.message"]
        if msgs:
            for part in msgs[-1].get("content") or []:
                if part.get("type") == "text":
                    print(part["text"])
            return
    print("no agent.message yet; open the session in the Qoder console")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="call the API (default: dry run)")
    ap.add_argument("--force", action="store_true", help="create new objects even if qoder/analyst.json exists")
    ap.add_argument("--test", action="store_true", help="run one 5-credit session after creating")
    ap.add_argument("--question", default="What is open right now and what is at risk? Cite the files you used.")
    args = ap.parse_args()

    desk = yaml.safe_load((ROOT / "qoder" / "desk.yaml").read_text())
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    if st and not args.force:
        print(f"{STATE} already has ids; nothing to create (use --force to rebuild)")
        if args.apply and args.test and st.get("template_id"):
            ask(api("POST", "/sessions", {"identity_id": st["identity_id"], "template_id": st["template_id"],
                                          "budget": {"type": "limit", "max_credit_cost": "5"}}, apply=True)["id"],
                args.question, True)
        return 0

    if args.apply and not st.get("environment_id"):
        st["environment_id"] = find_environment("ballast-analyst")
    if not st.get("environment_id"):
        st["environment_id"] = api("POST", "/environments", environment_body(), apply=args.apply)["id"]
        save(st, args.apply)
    if not st.get("template_id"):
        st["template_id"] = api("POST", "/templates", template_body(desk, st["environment_id"]),
                                apply=args.apply)["id"]
        save(st, args.apply)
    if not st.get("identity_id"):
        st["identity_id"] = api("POST", "/identities",
                                {"external_id": "ballast-owner", "name": "Ballast owner"}, apply=args.apply)["id"]
        save(st, args.apply)
    if args.apply:
        print(f"saved {STATE}")
        print(f"agent card: {BASE}/templates/{st['template_id']}/a2a/agent-card.json"
              f"?identity_id={st['identity_id']}")

    if args.test:
        session = api("POST", "/sessions", {"identity_id": st["identity_id"], "template_id": st["template_id"],
                                            "budget": {"type": "limit", "max_credit_cost": "5"}}, apply=args.apply)
        ask(session["id"], args.question, args.apply)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
