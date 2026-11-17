"""Owner-guided positions: a small discretionary book the owner asked the desk to hold.

They are not dip or catalyst tickets, so `plan` and `risk-check` leave them alone. Their stop, target and
time limit live in `state/guided.json` and `guard` turns them into exit tickets each hour.
"""
from __future__ import annotations

import uuid

from . import store
from .config import Cfg


def book() -> dict:
    return store.read("guided.json", {}) or {}


def open_symbols() -> set[str]:
    return {s for s, g in book().items() if g.get("status", "open") != "pending" and int(g.get("qty") or 0)}


def exits(cfg: Cfg, day: str, prices: dict[str, float], held: dict[str, float],
          sessions_held: dict[str, int], mode: str = "normal") -> list[dict]:
    """Exit tickets for the guided book: stop, target, time limit, kill switch."""
    out = []
    for sym, g in book().items():
        if g.get("status", "open") == "pending":
            continue
        q = min(int(g.get("qty") or 0), int(held.get(sym, 0)))
        px = prices.get(sym)
        if q <= 0 or px is None:
            continue
        why = None
        if mode in ("kill_day", "kill_dd"):
            why = f"kill switch ({mode})"
        elif px <= float(g["stop"]):
            why = f"stop {g['stop']} hit (last {px})"
        elif px >= float(g["target"]):
            why = f"target {g['target']} reached (last {px})"
        elif sessions_held.get(sym, 0) >= 1 and px < float(g["entry"]):
            why = f"loser at the next session (last {px} below entry {g['entry']})"
        elif sessions_held.get(sym, 0) >= int(g.get("winner_max_sessions", 5)) and px > float(g["entry"]):
            why = f"winner held {sessions_held.get(sym, 0)} sessions (hard cap)"
        elif sessions_held.get(sym, 0) >= int(g.get("max_sessions", 2)) and px <= float(g["entry"]):
            why = f"held {g.get('max_sessions', 2)} sessions without a gain"
        if not why:
            continue
        off = cfg.execution.limit_offset_bps / 1e4 * (4 if "stop" in why or "kill" in why else 1)
        limit = round(px * (1 - off), 2)
        out.append({"id": f"{day}-GX-{sym}-{uuid.uuid4().hex[:6]}", "day": day, "sleeve": "guided",
                    "action": "close", "symbol": sym, "side": "SELL", "qty": q, "limit": limit,
                    "order_type": "LIMIT", "tif": "DAY", "reason": why,
                    "est_value": round(q * px, 2)})
    return out


def apply_fill(b: dict, f: dict) -> dict:
    """A guided buy filled: the entry becomes live at the real fill price and quantity."""
    sym = f.get("symbol")
    if sym in b and str(f.get("side") or "").upper().startswith("B") and int(f.get("qty") or 0) > 0:
        b[sym].update({"status": "open", "qty": int(f["qty"]), "entry": float(f["price"])})
    return b


def reconcile(day: str, held: dict[str, float]) -> dict:
    """Drop entries whose position is gone (exit filled outside the desk) and log the close once."""
    b = book()
    for sym in list(b):
        g = b[sym]
        if g.get("status", "open") == "pending" or held.get(sym, 0) > 0:
            continue
        store.log("fills", {"day": day, "symbol": sym, "side": "CLOSE", "qty": abs(int(g.get("qty") or 0)),
                            "price": g.get("exit"), "sleeve": "guided",
                            "reason": "guided exit filled outside the desk",
                            "note": "position gone from account: stop, target or manual close"})
        b.pop(sym)
    store.write("guided.json", b)
    return b
