#!/usr/bin/env python3
"""Deploy Ballast to Qoder Cloud Agents (Managed mode) from qoder/desk.yaml.

Dry run by default: prints every request and spends nothing. --apply calls the API.
Creating skills, agents, environments and deployments uses no credits; only sessions (runs) do.
Note: a new deployment with a schedule is active at once, but the contest crons name explicit dates
(17-27 Nov), so nothing fires before 17 Nov.

  export QODER_PAT=...                  # console -> Settings -> Personal access tokens
  export QODER_VAULT_IDS=vault_...      # vault holding the moomoo MCP OAuth credential (comma-separated)
  export QODER_GITHUB_TOKEN=github_pat_...   # fine-grained, Mr-VK/Ballast only: Contents RW, Metadata R
  python scripts/qoder_deploy.py                    # dry run
  python scripts/qoder_deploy.py --apply            # environment, skills, agents, deployments
  python scripts/qoder_deploy.py --apply --update   # push new skill versions and agent configs
  python scripts/qoder_deploy.py --apply --pause    # pause every Ballast deployment (or --unpause, --archive)

Ids are saved in qoder/deployed.json (no secrets). API reference: docs/PORTING.md.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BASE = os.environ.get("QODER_API_BASE", "https://api.qoder.com/api/v1/cloud")
STATE = ROOT / "qoder" / "deployed.json"
REPO_URL = os.environ.get("BALLAST_REPO_URL", "https://github.com/Mr-VK/Ballast")
MOUNT = "/data/workspace/ballast"


SECRET_KEYS = {"authorization_token", "token", "api_key", "secret", "password"}


def redact(obj):
    if isinstance(obj, dict):
        return {k: ("***REDACTED***" if k.lower() in SECRET_KEYS else redact(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    return obj


def api(method: str, path: str, body=None, files: list | None = None, fields: dict | None = None,
        apply: bool = False):
    url = path if path.startswith("http") else f"{BASE}{path}"
    if not apply:
        shown = body if files is None else {"fields": fields, "files": [f[0] for f in files]}
        print(f"DRY {method} {url}\n{json.dumps(redact(shown), indent=2)[:4000]}\n")
        return {"id": f"dry_{uuid.uuid4().hex[:8]}", "version": 1}
    headers = {"Authorization": f"Bearer {os.environ['QODER_PAT']}"}
    if files is not None:
        boundary = uuid.uuid4().hex
        buf = io.BytesIO()
        for k, v in (fields or {}).items():
            buf.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
        for fname, data in files:
            buf.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"{fname}\"\r\n"
                      f"Content-Type: application/zip\r\n\r\n".encode())
            buf.write(data + b"\r\n")
        buf.write(f"--{boundary}--\r\n".encode())
        data, headers["Content-Type"] = buf.getvalue(), f"multipart/form-data; boundary={boundary}"
    else:
        data = json.dumps(body).encode() if body is not None else None
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        print(f"ERROR {e.code} {method} {url}: {e.read().decode()[:2000]}", file=sys.stderr)
        raise


def zip_skill(folder: Path) -> bytes:
    """Qoder wants exactly one top-level directory named like the SKILL.md `name`."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                z.write(p, Path(folder.name) / p.relative_to(folder))
    return buf.getvalue()


def tool_catalog(desk: dict) -> set[str]:
    """Every moomoo tool the server exposes. Required: a tool not listed stays unconfigured, and the docs
    give no default for that case, so an omission could silently grant access."""
    path = ROOT / "qoder" / "moomoo_tools.txt"
    if not path.exists():
        raise SystemExit(f"missing {path}: list every moomoo tool (one per line) so each one is configured")
    known = {ln.strip().removeprefix("mcp__moomoo__") for ln in path.read_text().splitlines()
             if ln.strip() and not ln.startswith("#")}
    named = {t for names in desk["moomoo_tools"].values() for t in names}
    missing = named - known
    if missing:
        raise SystemExit(f"{path.name} does not list tools named in desk.yaml: {sorted(missing)}")
    return known


def mcp_configs(desk: dict, groups: list[str]) -> list[dict]:
    """Per-tool policies: allowed groups always_allow; every other known moomoo tool disabled."""
    tools = desk["moomoo_tools"]
    allowed = {t for g in groups for t in tools[g]}
    known = tool_catalog(desk)
    out = [{"name": t, "enabled": True, "permission_policy": {"type": "always_allow"}} for t in sorted(allowed)]
    out += [{"name": t, "enabled": False, "permission_policy": {"type": "always_deny"}}
            for t in sorted(known - allowed)]
    return out


def model_of(desk: dict, tier: str):
    m = desk["models"][tier]
    if m.get("effort") and m["id"] != "auto":     # the API rejects effort on the auto router
        return {"id": m["id"], "effort": m["effort"]}
    return m["id"]


def agent_body(name: str, a: dict, desk: dict, skill_ids: dict, agent_ids: dict) -> dict:
    tools: list[dict] = [{"type": "agent_toolset_20260401", "enabled_tools": a["tools"]}]
    servers = []
    if a.get("moomoo"):
        servers = [desk["mcp_server"]]
        tools.append({"type": "mcp_toolset", "mcp_server_name": desk["mcp_server"]["name"],
                      "configs": mcp_configs(desk, a["moomoo"])})
    body = {"name": name, "description": a["description"], "model": model_of(desk, a["model"]),
            "system": a["system"], "tools": tools, "mcp_servers": servers,
            "skills": [{"type": "custom", "skill_id": skill_ids[s]} for s in a["skills"]],
            "metadata": {"project": "ballast", "role": name.removeprefix("ballast-")}}
    if a.get("multiagent"):
        body["multiagent"] = {"type": "coordinator",
                              "agents": [{"type": "agent", "id": agent_ids[c], "version": "latest"}
                                         for c in a["multiagent"]]}
    return body


def environment_body() -> dict:
    req = [ln.split("#")[0].strip() for ln in (ROOT / "requirements.txt").read_text().splitlines()]
    pip = [r for r in req if r] + ["yfinance>=0.2"]
    setup = ("set -euo pipefail\n"
             "git config --global user.name 'Ballast desk'\n"
             "git config --global user.email 'ballast-desk@users.noreply.github.com'\n")
    return {"name": "ballast", "description": "Ballast contest desk (Python 3.12, pandas, yfinance)",
            "metadata": {"project": "ballast"},
            # networking defaults to "limited" (no git clone, no pip), so it must be explicit. The type alone
            # was not enough: the 17 Nov environment came back with allow_package_managers and
            # allow_mcp_servers false, so pip never installed and every moomoo call had nowhere to go.
            "config": {"type": "cloud",
                       "networking": {"type": "unrestricted", "allow_package_managers": True,
                                      "allow_mcp_servers": True},
                       "packages": {"pip": pip}, "setup_script": setup}}


def resources() -> list[dict]:
    r = {"type": "github_repository", "url": REPO_URL, "mount_path": MOUNT}
    tok = os.environ.get("QODER_GITHUB_TOKEN")
    if tok:
        r["authorization_token"] = tok
    return [r]


def ordered_agents(agents: dict) -> list[str]:
    """Children before coordinators (a roster must reference existing agent ids)."""
    plain = [n for n, a in agents.items() if not a.get("multiagent")]
    return plain + [n for n, a in agents.items() if a.get("multiagent")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--update", action="store_true", help="new skill versions + agent configs")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--pause", action="store_true")
    g.add_argument("--unpause", action="store_true")
    g.add_argument("--archive", action="store_true")
    ap.add_argument("--rebuild-env", action="store_true",
                    help="new environment and re-post the deployments on it (needed after a networking or "
                         "package policy change: environment_id is otherwise reused as-is)")
    args = ap.parse_args()
    desk = yaml.safe_load((ROOT / "qoder" / "desk.yaml").read_text())
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    for k in ("skills", "agents", "deployments"):
        st.setdefault(k, {})

    def save() -> None:
        if args.apply:
            STATE.write_text(json.dumps(st, indent=2))

    if args.pause or args.unpause or args.archive:
        verb = "pause" if args.pause else "unpause" if args.unpause else "archive"
        for name, did in st["deployments"].items():
            try:
                api("POST", f"/deployments/{did}/{verb}", {}, apply=args.apply)
            except urllib.error.HTTPError as e:
                if e.code != 409:          # 409 = already in that state; keep going
                    raise
                print(f"{verb}: {name} (unchanged)")
                continue
            print(f"{verb}: {name}")
        return 0

    if args.rebuild_env:
        st["environment_id"] = api("POST", "/environments", environment_body(), apply=args.apply)["id"]
        save()
    elif not st.get("environment_id"):
        st["environment_id"] = api("POST", "/environments", environment_body(), apply=args.apply)["id"]
        save()

    for folder in sorted((ROOT / "qoder" / "skills").iterdir()):
        if not (folder / "SKILL.md").exists():
            continue
        z = [(f"{folder.name}.zip", zip_skill(folder))]
        if folder.name not in st["skills"]:
            res = api("POST", "/skills", files=z, apply=args.apply,
                      fields={"display_title": folder.name, "metadata": json.dumps({"project": "ballast"})})
            st["skills"][folder.name] = res["id"]
            save()
        elif args.update:
            api("POST", f"/skills/{st['skills'][folder.name]}/versions", files=z, fields={}, apply=args.apply)

    for name in ordered_agents(desk["agents"]):
        body = agent_body(name, desk["agents"][name], desk, st["skills"], st["agents"])
        if name not in st["agents"]:
            st["agents"][name] = api("POST", "/agents", body, apply=args.apply)["id"]
            save()
        elif args.update:
            cur = api("GET", f"/agents/{st['agents'][name]}", apply=args.apply)
            api("POST", f"/agents/{st['agents'][name]}", {**body, "version": cur.get("version", 1)},
                apply=args.apply)

    vaults = [v for v in os.environ.get("QODER_VAULT_IDS", "").split(",") if v]
    for row in desk["deployments"]:
        dname, agent, cron, msg = row[:4]
        env = ";".join(x for x in (desk.get("env", ""), row[4] if len(row) > 4 else "") if x)
        body = {"name": dname, "agent": st["agents"][agent], "environment_id": st["environment_id"],
                "initial_events": [{"type": "user.message", "content": [{"type": "text", "text": msg}]}],
                "resources": resources(), "vault_ids": vaults, "metadata": {"project": "ballast"}}
        if env:
            body["environment_variables"] = env
        if cron:
            body["schedule"] = {"type": "cron", "expression": cron, "timezone": desk["timezone"]}
        if dname not in st["deployments"]:
            st["deployments"][dname] = api("POST", "/deployments", body, apply=args.apply)["id"]
            save()
        elif args.update:
            api("POST", f"/deployments/{st['deployments'][dname]}", body, apply=args.apply)

    if args.apply:
        save()
        print(f"saved {STATE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
