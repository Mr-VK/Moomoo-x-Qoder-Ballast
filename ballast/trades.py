"""Round trips reconstructed from the fills journal, so every closed trade keeps the reason it was opened and
the reason it was closed. The journal is the only source: `record_fills` copies the ticket's reason, sleeve,
score and playbook onto each fill row; this module pairs the opening and closing fills of a symbol.

Long lots and short lots are tracked separately by sign. A closing fill consumes open lots first-in first-out,
which matches how the Executor exits whole positions; a fill that is larger than the open lots can flip the
position, and the remainder opens a new lot on the other side.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict, deque
from zoneinfo import ZoneInfo

from . import store

ET = ZoneInfo("America/New_York")


def _dt(row: dict) -> dt.datetime | None:
    raw = row.get("ts") or ""
    try:
        d = dt.datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def _when(row: dict) -> dt.datetime | None:
    """Fill timestamp, else the day at its close, so a day-only row still sorts after that day's fills."""
    got = _dt(row)
    if got:
        return got
    try:
        return dt.datetime.fromisoformat(str(row.get("day"))).replace(
            hour=23, minute=59, second=59, tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def _hhmm(d: dt.datetime | None) -> str:    return d.astimezone(ET).strftime("%H:%M") if d else ""


def _hold(entry: dt.datetime | None, exit_: dt.datetime | None) -> str:
    if not entry or not exit_:
        return ""
    mins = max(0, int((exit_ - entry).total_seconds() // 60))
    return f"{mins // 60}h {mins % 60:02d}m" if mins >= 60 else f"{mins}m"


def _signed(f: dict) -> float:
    side = str(f.get("side") or "").upper()
    qty = float(f.get("qty") or 0)
    return qty if side.startswith("B") else -qty if side.startswith("S") else 0.0


def round_trips(fills: list[dict], marks: dict[str, float] | None = None) -> dict:
    """{"closed": [...], "open": [...]} from the fills journal. Closed trades are newest first."""
    marks = marks or {}
    lots: dict[str, deque] = defaultdict(deque)
    closed: list[dict] = []

    def close(sym: str, lot: dict, qty: float, px: float, when: dt.datetime | None, why: str,
              ticket: str | None = None) -> None:
        mult = 100 if store.is_option(sym) else 1
        sign = 1 if lot["qty"] > 0 else -1
        pnl = (px - lot["price"]) * qty * mult * sign
        ret = (px / lot["price"] - 1) * sign if lot["price"] else 0.0
        closed.append({
            "symbol": sym, "side": "long" if sign > 0 else "short", "sleeve": lot.get("sleeve") or "core",
            "qty": int(qty), "entry": round(lot["price"], 4), "entry_day": lot.get("day"),
            "entry_at": _hhmm(lot.get("at")), "exit": round(px, 4),
            "exit_day": when.astimezone(ET).date().isoformat() if when else "",
            "exit_at": _hhmm(when), "hold": _hold(lot.get("at"), when),
            "pnl": round(pnl, 2), "ret_pct": round(ret * 100, 2),
            "outcome": "win" if pnl > 0 else "loss" if pnl < 0 else "flat",
            "entry_reason": lot.get("reason") or "", "exit_reason": why or "",
            "score": lot.get("score"), "playbook": lot.get("playbook"),
            "entry_ticket": lot.get("ticket"), "exit_ticket": ticket,
            "entry_id": lot.get("idea_id"),
        })

    for f in sorted(fills, key=lambda r: _when(r) or dt.datetime.max.replace(tzinfo=dt.timezone.utc)):
        sym = store.clean_symbol(f.get("symbol"))
        qty = abs(float(f.get("qty") or 0))
        px = f.get("price")
        if not sym or qty <= 0 or px is None or float(px) <= 0:
            continue
        px, when = float(px), _when(f)
        side = str(f.get("side") or "").upper()
        if side == "CLOSE":                       # position gone from the account (take-profit or manual)
            for lot in list(lots[sym]):
                close(sym, lot, abs(lot["qty"]), px, when,
                      f.get("reason") or f.get("note") or "closed outside the desk", f.get("ticket_id"))
            lots.pop(sym, None)
            continue
        dq = _signed(f)
        if dq == 0:
            continue
        while dq and lots[sym] and (lots[sym][0]["qty"] > 0) != (dq > 0):
            lot, take = lots[sym][0], min(abs(dq), abs(lots[sym][0]["qty"]))
            close(sym, lot, take, px, when, f.get("reason") or "", f.get("ticket_id"))
            lot["qty"] -= take if lot["qty"] > 0 else -take
            dq -= take if dq > 0 else -take
            if abs(lot["qty"]) < 1e-9:
                lots[sym].popleft()
        if dq:
            opening = f.get("position_side") == "short" or (dq < 0 and not lots[sym]
                                                            and f.get("sleeve") == "catalyst")
            if dq < 0 and not opening:
                continue                           # a sell with nothing open: not a desk round trip
            lots[sym].append({"qty": dq, "price": px, "at": when, "day": f.get("day"),
                              "reason": f.get("reason") or "", "sleeve": f.get("sleeve") or "core",
                              "score": f.get("score"), "playbook": f.get("playbook"),
                              "ticket": f.get("ticket_id"), "idea_id": f.get("idea_id")})

    open_lots = []
    for sym, q in lots.items():
        for lot in q:
            mark = marks.get(sym)
            mult = 100 if store.is_option(sym) else 1
            sign = 1 if lot["qty"] > 0 else -1
            open_lots.append({
                "symbol": sym, "side": "long" if sign > 0 else "short", "qty": int(lot["qty"]),
                "sleeve": lot["sleeve"], "entry": round(lot["price"], 4), "entry_day": lot.get("day"),
                "entry_at": _hhmm(lot.get("at")), "entry_reason": lot.get("reason") or "",
                "score": lot.get("score"), "playbook": lot.get("playbook"),
                "mark": round(float(mark), 4) if mark else None,
                "unrealized": round((float(mark) - lot["price"]) * abs(lot["qty"]) * mult * sign, 2)
                if mark else None,
            })
    closed.sort(key=lambda r: (r["exit_day"], r["exit_at"]), reverse=True)
    return {"closed": closed, "open": open_lots}


def stats(closed: list[dict]) -> dict:
    wins = [t for t in closed if t["pnl"] > 0]
    losses = [t for t in closed if t["pnl"] < 0]
    gw = sum(t["pnl"] for t in wins)
    gl = -sum(t["pnl"] for t in losses)
    return {"closed": len(closed), "wins": len(wins), "losses": len(losses),
            "win_rate": round(len(wins) / len(closed), 3) if closed else None,
            "avg_win": round(gw / len(wins), 2) if wins else None,
            "avg_loss": round(-gl / len(losses), 2) if losses else None,
            "profit_factor": round(gw / gl, 2) if gl > 0 else None,
            "expectancy": round((gw - gl) / len(closed), 2) if closed else None,
            "realized": round(gw - gl, 2)}


def playbook_stats(closed: list[dict]) -> list[dict]:
    """One row per setup, so a plan that keeps losing is visible and can be changed or dropped."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for t in closed:
        groups[t.get("playbook") or "unlabeled"].append(t)
    return [{"playbook": name, **stats(rows)} for name, rows in sorted(groups.items())]
