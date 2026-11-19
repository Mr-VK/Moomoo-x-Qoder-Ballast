"""Owner-guided positions: a small discretionary book the owner asked the desk to hold.

They are not dip or catalyst tickets, so `plan` and `risk-check` leave them alone. Their stop, target and
time limit live in `state/guided.json` and `guard` turns them into exit tickets each hour.

Owner rules (18 Nov): the stop sits 1 ATR below the entry, the target is 1.5 ATR away (a 2R target cannot
land inside a two-session hold), half is banked at that target, the stop goes to breakeven at +0.5 ATR and
the runner trails 1 ATR behind the high. A loser is cut at the next session only if it is also below the
5-day average, the same test the rule-based dips use.
"""
from __future__ import annotations

import uuid

from . import store
from .config import Cfg


def book() -> dict:
    return store.read("guided.json", {}) or {}


def open_symbols() -> set[str]:
    return {s for s, g in book().items() if g.get("status", "open") != "pending" and int(g.get("qty") or 0)}


def levels(cfg: Cfg, entry: float, atr: float) -> dict:
    """Stop and the price where half is banked for a new guided position (owner's 18 Nov mechanics)."""
    g = cfg.get("guided") or {}
    return {"stop": round(entry - float(g.get("stop_atr", 1.0)) * atr, 2),
            "target": round(entry + float(g.get("target_atr", 1.5)) * atr, 2)}


def exits(cfg: Cfg, day: str, prices: dict[str, float], held: dict[str, float],
          sessions_held: dict[str, int], mode: str = "normal", bars: dict | None = None) -> list[dict]:
    """Exit tickets for the guided book: stop, target (half), time limit, loser cut, kill switch.

    Mutates `state/guided.json` for the stop the trade has earned (breakeven at +0.5 ATR, then a 1 ATR trail),
    the high-water mark and the one-time scale-out flag, so the moves survive to the next hour."""
    g_cfg = cfg.get("guided") or {}
    g = book()
    out, changed = [], False
    for sym, pos in g.items():
        if pos.get("status", "open") == "pending":
            continue
        q = min(int(pos.get("qty") or 0), int(held.get(sym, 0)))
        px = prices.get(sym)
        if q <= 0 or px is None:
            continue
        entry = float(pos["entry"])
        atr = float(pos.get("atr10") or 0)
        stop = float(pos.get("stop") or 0)
        hw = max(float(pos.get("high_water") or entry), float(px))
        if hw != pos.get("high_water"):
            pos["high_water"] = round(hw, 4)
            changed = True
        lw = min(float(pos.get("low_water") or entry), float(px))
        if lw != pos.get("low_water"):
            pos["low_water"] = round(lw, 4)
            changed = True
        if atr > 0:
            new = stop
            if hw >= entry + float(g_cfg.get("breakeven_at_atr", 0.5)) * atr:
                new = max(new, entry)
            if hw >= entry + float(g_cfg.get("trail_from_atr", 1.0)) * atr:
                new = max(new, hw - float(g_cfg.get("trail_atr", 1.0)) * atr)
            if new > stop + 1e-9:
                old = stop
                pos["stop"] = round(new, 2)
                stop = pos["stop"]
                changed = True
                store.log("notes", {"day": day, "kind": "trail", "sleeve": "guided", "symbol": sym,
                                    "old_stop": old, "new_stop": stop, "last": px})
        bank_at = entry + float(g_cfg.get("target_atr", 1.5)) * atr if atr > 0 else 0.0
        final = float(pos.get("target") or 0)
        below_sma = True
        s5 = _sma(bars, sym, int(g_cfg.get("exit_sma", 5)))
        if s5 is not None:
            below_sma = float(px) < s5
        why, qty = None, q
        hold_through = str(pos.get("hold_through") or "")          # owner: let this one ride a dated event
        band_open = not hold_through or day > hold_through
        if mode in ("kill_day", "kill_dd"):
            why = f"kill switch ({mode})"
        elif stop and px <= stop:
            why = f"stop {stop} hit (last {px})"
        elif final > bank_at + 1e-9 and not pos.get("scaled") and px >= final:
            why = f"target {final} reached (last {px})"
        elif bank_at and not pos.get("scaled") and px >= bank_at:
            qty = max(q // 2, 1)
            pos["scaled"] = True
            changed = True
            why = f"bank half at +{float(g_cfg.get('target_atr', 1.5)):.1f} ATR (last {px})"
        elif (band_open and atr > 0 and pos["low_water"] <= entry - 0.1 * atr
              and entry <= px < entry + float(g_cfg.get("breakeven_at_atr", 0.5)) * atr):
            why = (f"back to breakeven ({px} vs entry {entry}) after trading under it: bank the small gain "
                   f"instead of waiting for the target")
        elif band_open and sessions_held.get(sym, 0) >= 1 and px < entry and below_sma:
            why = f"loser at the next session (last {px} below entry {entry} and the {g_cfg.get('exit_sma', 5)}-day)"
        elif band_open and sessions_held.get(sym, 0) >= int(pos.get("winner_max_sessions", 5)) and px > entry:
            why = f"winner held {sessions_held.get(sym, 0)} sessions (hard cap)"
        elif band_open and sessions_held.get(sym, 0) >= int(pos.get("max_sessions", 2)) and px <= entry:
            why = f"held {pos.get('max_sessions', 2)} sessions without a gain"
        if not why:
            continue
        off = cfg.execution.limit_offset_bps / 1e4 * (4 if "stop" in why or "kill" in why else 1)
        limit = round(px * (1 - off), 2)
        out.append({"id": f"{day}-GX-{sym}-{uuid.uuid4().hex[:6]}", "day": day, "sleeve": "guided",
                    "action": "close", "symbol": sym, "side": "SELL", "qty": qty, "limit": limit,
                    "order_type": "LIMIT", "tif": "DAY", "reason": why,
                    "est_value": round(qty * px, 2)})
    if changed:
        store.write("guided.json", g)
    return out


def _sma(bars: dict | None, sym: str, n: int) -> float | None:
    df = (bars or {}).get(sym)
    if df is None or len(df) < n:
        return None
    return float(df["close"].rolling(n).mean().iloc[-1])


def apply_fill(b: dict, f: dict) -> dict:
    """A guided buy filled: the entry becomes live at the real fill price and quantity."""
    sym = f.get("symbol")
    if sym in b and str(f.get("side") or "").upper().startswith("B") and int(f.get("qty") or 0) > 0:
        b[sym].update({"status": "open", "qty": int(f["qty"]), "entry": float(f["price"])})
    return b


def reconcile(day: str, held: dict[str, float]) -> dict:
    """Drop entries whose position is gone (exit filled outside the desk). A close is journaled only when its
    fill price is known; otherwise it is noted, so no fake price lands in the track record."""
    b = book()
    for sym in list(b):
        g = b[sym]
        if g.get("status", "open") == "pending" or held.get(sym, 0) > 0:
            continue
        rec = {"day": day, "symbol": sym, "side": "CLOSE", "qty": abs(int(g.get("qty") or 0)),
               "price": g.get("exit"), "sleeve": "guided",
               "reason": "guided exit filled outside the desk",
               "note": "position gone from account: stop, target or manual close"}
        if rec["price"] is not None:
            store.log("fills", rec)
        else:
            store.log("notes", {"role": "executor", "note": f"{sym}: position gone from the account on {day}, "
                                                            "exit price not known yet; journal the broker fill, "
                                                            "do not invent one"})
        b.pop(sym)
    store.write("guided.json", b)
    return b
