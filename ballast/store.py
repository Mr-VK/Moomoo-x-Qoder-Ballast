"""File-based state shared by the agents: JSON snapshots plus append-only JSONL journals.

Files (under `state/` by default; override with BALLAST_STATE):
  moomoo.json       bound paper account: id, market, account_type, title, contest flag
  contest.json      contest start snapshot (start_equity, start_at, account metadata)
  state.json        risk state machine (peak, today's mode, cool-off, dip-buy positions)
  account.json      latest account snapshot written by the Executor/Strategist from the moomoo MCP
  snapshot.json     latest quotes {symbol: {last, open, high, low, volume}} written by the Strategist
  calendar.json     US sessions from the moomoo calendar (YYYY-MM-DD -> trade type/seconds)
  events.json       {YYYY-MM-DD: "description"} scheduled risk confirmed by the Strategist
  plan.json, tickets.json, approved.json, rejected.json, fills.json
  journal/*.jsonl   decisions, orders, fills, equity, risk  (the decision log the contest asks for)
  STOP              if present, sell every risk position, hold cash and add no risk (manual kill switch)

The account is a *binding*, not a config value: switching from the practice account to the contest account is
`python -m ballast bind-account ...` plus fresh MCP account/quote ingests. No agent prompt or strategy changes.
"""
from __future__ import annotations

import datetime as dt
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


def upsert_log(journal: str, record: dict, key: str = "day") -> None:
    """Log a row that must appear once per `key` (an intraday re-ingest replaces the day's row, it does not
    stack another equity point)."""
    p = path(f"journal/{journal}.jsonl")
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **record}
    rows = [r for r in read_log(journal) if r.get(key) != rec.get(key)] + [rec]
    p.write_text("\n".join(json.dumps(r, default=str) for r in rows) + "\n")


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


def option_expiry(symbol: str) -> dt.date | None:
    """Expiry date encoded in a moomoo option code, or None for anything that is not one."""
    m = re.match(r"^[A-Z]{1,6}(\d{6})[CP]\d{3,}$", str(symbol).upper())
    if not m:
        return None
    try:
        return dt.datetime.strptime(m.group(1), "%y%m%d").date()
    except ValueError:
        return None


def binding() -> dict:
    """The bound paper account. Written by `bind-account`; read by every order-placing path."""
    return read("moomoo.json", {}) or {}


def blocked_accounts() -> dict:
    """Paper accounts Ballast must never bind or trade (e.g. the practice account Project Alpha uses).
    `state/blocked_accounts.json`: {"accounts": {"<id>": "<why>"}}."""
    return {str(k): v for k, v in (read("blocked_accounts.json", {}) or {}).get("accounts", {}).items()}


def contest_snapshot() -> dict:
    return read("contest.json", {}) or {}


def account_meta() -> dict:
    """Account identity from the binding, enriched by the latest MCP account snapshot."""
    a = read("account.json", {}) or {}
    b = binding()
    keys = ("account_id", "market", "account_type", "title", "currency", "contest", "source")
    return {k: a[k] for k in keys if a.get(k) is not None} | {k: b[k] for k in keys if b.get(k) is not None}


def start_equity(cfg=None) -> float:
    """Contest start equity: contest.json, then the account snapshot, then the config fallback."""
    c = contest_snapshot()
    if c.get("start_equity"):
        return float(c["start_equity"])
    a = read("account.json", {}) or {}
    for key in ("start_equity", "equity"):
        if a.get(key):
            return float(a[key])
    b = binding()
    if b.get("start_equity"):
        return float(b["start_equity"])
    return float(((cfg or {}).get("account") or {}).get("start_equity", 0.0))


def ensure_contest_start(cfg, equity: float, meta: dict | None = None) -> dict:
    """Freeze the starting equity on the first account-aware step. Never overwrites an existing start."""
    c = contest_snapshot()
    if c.get("start_equity"):
        return c
    m = {**(meta or account_meta())}
    c = {"start_equity": round(float(equity), 2),
         "start_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
         "account_id": m.get("account_id"), "market": m.get("market"),
         "account_type": m.get("account_type"), "title": m.get("title"),
         "contest": bool(m.get("contest")), "source": m.get("source") or "first account snapshot"}
    write("contest.json", c)
    return c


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
    meta = {k: raw[k] for k in ("account_id", "market", "account_type", "title", "currency", "contest", "source")
            if raw.get(k) is not None}
    return {"as_of": raw.get("as_of"), "cash": float(raw["cash"]), "positions": positions,
            "frozen_cash": float(raw.get("frozen_cash") or 0),
            "prices": {clean_symbol(k): float(v) for k, v in prices.items()},
            "equity": float(raw["equity"]) if raw.get("equity") else None,
            "start_equity": float(raw["start_equity"]) if raw.get("start_equity") else None,
            "long_mv": raw.get("long_mv"), "short_mv": raw.get("short_mv"),
            "cash_available": raw.get("cash_available"),
            **meta}

