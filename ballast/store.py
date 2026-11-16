"""File-based state shared by the agents: JSON snapshots plus append-only JSONL journals.

Files (under `state/` by default; override with BALLAST_STATE):
  state.json        risk state machine (peak, today's mode, cool-off, dip-buy positions)
  account.json      latest account snapshot written by the Executor from the moomoo MCP
  snapshot.json     latest quotes {symbol: {last, open, high, low, volume}} written by the Researcher
  events.json       {YYYY-MM-DD: "description"} scheduled risk confirmed by the Researcher
  plan.json, tickets.json, approved.json, rejected.json, fills.json
  journal/*.jsonl   decisions, orders, fills, equity, risk  (the decision log the contest asks for)
  STOP              if present, everything goes to SGOV and no risk is added (manual kill switch)
"""
from __future__ import annotations

import re

import datetime as dt
import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(os.environ.get("BALLAST_STATE", Path(__file__).resolve().parent.parent / "state"))


def path(name: str) -> Path:
    return ROOT / name


def read(name: str, default: Any = None) -> Any:
    p = path(name)
    return json.loads(p.read_text()) if p.exists() else default


def write(name: str, obj: Any) -> Path:
    p = path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=str))
    tmp.replace(p)
    return p


def log(journal: str, record: dict) -> None:
    p = path(f"journal/{journal}.jsonl")
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **record}
    with p.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def read_log(journal: str) -> list[dict]:
    p = path(f"journal/{journal}.jsonl")
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def stop_requested() -> bool:
    return path("STOP").exists()


def clean_symbol(code: str) -> str:
    code = str(code).upper()
    return code.split(".", 1)[1] if code.startswith(("US.", "HK.", "SG.")) else code


OPTION_RE = re.compile(r"^[A-Z]{1,6}\d{6}[CP]\d{3,}$")


def is_option(symbol: str) -> bool:
    """moomoo-style option code, e.g. NVDA261120C190000 (underlying, yymmdd, C/P, strike x1000)."""
    return bool(OPTION_RE.match(str(symbol)))


def account() -> dict:
    """Normalize the Executor's account snapshot: {cash, positions{sym: qty}, prices{sym: last}}."""
    raw = read("account.json")
    if raw is None:
        raise FileNotFoundError("state/account.json missing: the Executor must write the account snapshot first")
    pos_raw = raw.get("positions", {})
    positions, prices = {}, dict(raw.get("prices", {}))
    if isinstance(pos_raw, dict):
        positions = {clean_symbol(k): float(v) for k, v in pos_raw.items()}
    else:
        for p in pos_raw:
            sym = clean_symbol(p.get("symbol") or p.get("code") or p.get("ticker"))
            qty = float(p.get("qty") or p.get("quantity") or p.get("position") or 0)
            if qty:
                positions[sym] = positions.get(sym, 0) + qty
            for k in ("last", "price", "nominal_price", "market_price"):
                if p.get(k):
                    prices[sym] = float(p[k])
                    break
    positions = {s: int(q) for s, q in positions.items() if q}
    return {"as_of": raw.get("as_of"), "cash": float(raw["cash"]), "positions": positions,
            "prices": {clean_symbol(k): float(v) for k, v in prices.items()},
            "equity": float(raw["equity"]) if raw.get("equity") else None}
