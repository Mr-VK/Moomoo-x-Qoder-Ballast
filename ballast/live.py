"""Live session steps. Each one is a CLI command owned by one agent; they talk only through `state/` files.

  Researcher  -> data/bars/*.json|csv, state/snapshot.json, state/events.json
  Strategist  -> `plan`        : state/plan.json + state/tickets.json
  Risk Officer-> `risk-check`  : state/approved.json + state/rejected.json   (can only shrink or block)
  Executor    -> places approved orders via the moomoo MCP, writes state/fills.json + state/account.json,
                 then `record-fills`
  Guardian    -> `guard` 3x a day + start of the closing chain: may write state/kill_tickets.json (flatten risk to SGOV)
  Reporter    -> `eod`         : equity journal, metrics, reports/daily/<day>.md, reports/dashboard.html
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from . import catalyst, data, risk, store
from .config import Cfg, symbols
from .orders import make_tickets
from .strategy import build_plan

ET = ZoneInfo("America/New_York")


def today_et() -> pd.Timestamp:
    return pd.Timestamp(dt.datetime.now(ET).date())


def prices_now(cfg: Cfg, bars: dict[str, pd.DataFrame], acct: dict) -> dict[str, float]:
    px = {s: float(df["close"].iloc[-1]) for s, df in bars.items()}
    snap = store.read("snapshot.json", {}) or {}
    for s, q in snap.items():
        s = store.clean_symbol(s)
        v = (q.get("last") or q.get("price") or q.get("close")) if isinstance(q, dict) else q
        if v:
            px[s] = float(v)
    px.update({s: v for s, v in acct.get("prices", {}).items() if s not in snap})
    return px


def equity_of(acct: dict, px: dict[str, float]) -> float:
    return acct["cash"] + sum(q * px.get(s, 0) * (100 if store.is_option(s) else 1)
                              for s, q in acct["positions"].items())


def book() -> dict:
    return store.read("catalyst_book.json", {}) or {}


def core_positions(cfg: Cfg, acct: dict) -> dict[str, float]:
    """Account positions that belong to the rule-based sleeves: catalyst trades and anything outside the core
    universe (options, shorts, other tickers) are left alone by plan/risk-check/kill tickets of the core."""
    uni = set(symbols(cfg))
    b = book()
    out = {}
    for s, q in acct["positions"].items():
        q = q - max(0, (b.get(s) or {}).get("qty", 0))
        if s in uni and q > 0:
            out[s] = q
    return out


def now_et_hhmm() -> str:
    return dt.datetime.now(ET).strftime("%H:%M")


def prev_close_equity(cfg: Cfg, day: pd.Timestamp) -> float:
    rows = [r for r in store.read_log("equity") if r.get("day") < str(day.date())]
    return float(rows[-1]["equity"]) if rows else float(cfg.account.start_equity)


def current_mode(cfg: Cfg, day: pd.Timestamp, equity: float) -> tuple[str, dict, list[str]]:
    state = store.read("state.json") or risk.new_state(cfg)
    mode, state, notes = risk.update_mode(cfg, state, equity, day, prev_close_equity(cfg, day))
    if store.stop_requested():
        mode = "kill_day"
        state["mode_today"] = "kill_day"
        notes.append("manual STOP file present: kill switch")
    store.write("state.json", state)
    if notes:
        store.log("risk", {"day": str(day.date()), "mode": mode, "notes": notes, **state.get("last_check", {})})
    return mode, state, notes


def load_bars(cfg: Cfg, folder: str | Path, day: pd.Timestamp) -> dict[str, pd.DataFrame]:
    bars = data.load_all(folder, symbols(cfg))
    snap = {store.clean_symbol(k): v for k, v in (store.read("snapshot.json", {}) or {}).items()}
    return data.apply_snapshot(bars, snap, day) if snap else bars


def plan(cfg: Cfg, bars_dir: str | Path, day: pd.Timestamp | None = None) -> dict:
    day = (day or today_et()).normalize()
    bars = load_bars(cfg, bars_dir, day)
    missing = [s for s in symbols(cfg) if s not in bars]
    acct = store.account()
    px = prices_now(cfg, bars, acct)
    eq = equity_of(acct, px)
    mode, state, notes = current_mode(cfg, day, eq)
    events = store.read("events.json", {}) or {}
    p = build_plan(cfg, bars, day, mode=mode, mr_state=state.get("mr", {}), events=events)
    tickets = make_tickets(cfg, str(day.date()), p.weights, core_positions(cfg, acct), acct["cash"], px, p.reasons,
                           equity=eq)
    out = {"day": str(day.date()), "equity": round(eq, 2), "mode": mode, "risk_notes": notes,
           "weights": p.weights, "reasons": p.reasons, "diagnostics": p.diagnostics,
           "missing_data": missing, "pending_mr_state": p.mr_state}
    store.write("plan.json", out)
    store.write("tickets.json", tickets)
    store.log("decisions", {k: out[k] for k in ("day", "equity", "mode", "weights", "reasons", "risk_notes")}
              | {"regime": p.diagnostics.get("regime_notes"), "tickets": len(tickets)})
    return out | {"tickets": tickets}


def risk_check(cfg: Cfg, bars_dir: str | Path, day: pd.Timestamp | None = None) -> dict:
    day = (day or today_et()).normalize()
    bars = load_bars(cfg, bars_dir, day)
    acct = store.account()
    px = prices_now(cfg, bars, acct)
    eq = equity_of(acct, px)
    mode, state, _ = current_mode(cfg, day, eq)
    tickets = [t for t in (store.read("tickets.json", []) or []) if t.get("day") == str(day.date())]
    placed_today = len([r for r in store.read_log("orders") if r.get("day") == str(day.date())
                        and r.get("status") == "approved"])
    ok, bad = risk.check_orders(cfg, tickets, core_positions(cfg, acct), acct["cash"], px, mode, placed_today,
                                equity=eq)
    if (cfg.get("catalyst") or {}).get("enabled"):
        ctk = [t for t in (store.read("catalyst_tickets.json", []) or []) if t.get("day") == str(day.date())]
        cash_left = acct["cash"] + sum(t["qty"] * t["limit"] * (1 if t["side"] == "SELL" else -1) for t in ok)
        opened = len([r for r in store.read_log("orders") if r.get("day") == str(day.date())
                      and r.get("status") == "approved" and r.get("sleeve") == "catalyst" and r.get("action") == "open"])
        cok, cbad = catalyst.check(cfg, ctk, book(), eq, cash_left, px, mode, opened)
        ok, bad = ok + cok, bad + cbad
        store.write("catalyst_tickets.json", [])
    store.write("approved.json", ok)
    store.write("rejected.json", bad)
    store.write("tickets.json", [])                          # a ticket is reviewed once
    plan_doc = store.read("plan.json", {}) or {}
    if plan_doc.get("day") == str(day.date()) and "pending_mr_state" in plan_doc:
        state["mr"] = plan_doc["pending_mr_state"]          # dip-buy book moves only once the plan is approved
        store.write("state.json", state)
    for t in ok:
        store.log("orders", {"day": t["day"], "status": "approved", **t})
    for t in bad:
        store.log("orders", {"day": t["day"], "status": "rejected", **t})
    return {"mode": mode, "approved": ok, "rejected": bad}


def guard(cfg: Cfg, bars_dir: str | Path, day: pd.Timestamp | None = None) -> dict:
    """Intraday check. On a kill, write tickets that sell every risk asset and park the cash in SGOV."""
    day = (day or today_et()).normalize()
    bars = load_bars(cfg, bars_dir, day)
    acct = store.account()
    px = prices_now(cfg, bars, acct)
    eq = equity_of(acct, px)
    mode, state, notes = current_mode(cfg, day, eq)
    kill = []
    core = core_positions(cfg, acct)
    if mode in ("kill_day", "kill_dd"):
        w = {cfg.universe.ballast: 0.995} if cfg.portfolio.get("use_ballast", True) else {}
        kill = make_tickets(cfg, str(day.date()), w, core, acct["cash"], px,
                            {s: f"kill switch ({mode})" for s in set(core) | {cfg.universe.ballast}}, equity=eq)
        kill = [t for t in kill if t["side"] == "SELL" or t["symbol"] == cfg.universe.ballast]
        ok, _ = risk.check_orders(cfg, kill, core, acct["cash"], px, mode, equity=eq)
        kill = ok
    store.write("kill_tickets.json", kill)
    ex = []
    b = book()
    for sym in list(b):                                       # take-profit filled or closed by hand
        have = acct["positions"].get(sym, 0)
        if (b[sym]["qty"] > 0 and have <= 0) or (b[sym]["qty"] < 0 and have >= 0):
            store.log("fills", {"day": str(day.date()), "symbol": sym, "side": "CLOSE", "qty": abs(b[sym]["qty"]),
                                "price": px.get(sym), "note": "position gone from account: take-profit or manual close"})
            b.pop(sym)
    store.write("catalyst_book.json", b)
    if (cfg.get("catalyst") or {}).get("enabled") and book():
        half = str(day.date()) in set(cfg.execution.get("half_days") or [])
        flat = cfg.catalyst.get("flat_by_half_day_et" if half else "flat_by_et", "15:45")
        held = {s: int(np.busday_count(b["opened"], str(day.date()))) for s, b in book().items()}
        ex = catalyst.exits(cfg, str(day.date()), book(), px, now_et_hhmm(), mode, flat, held)
        for t in ex:
            store.log("orders", {"day": t["day"], "status": "approved", **t})
    store.write("exit_tickets.json", ex)
    out = {"day": str(day.date()), "equity": round(eq, 2), "mode": mode, "notes": notes,
           "check": state.get("last_check"), "kill_tickets": kill, "exit_tickets": ex,
           "catalyst_open": book()}
    return out


def ideas(cfg: Cfg, bars_dir: str | Path, day: pd.Timestamp | None = None) -> dict:
    """Score and size the Strategist's catalyst ideas (state/ideas.json) -> state/catalyst_tickets.json."""
    day = (day or today_et()).normalize()
    raw = store.read("ideas.json", []) or []
    syms = sorted({i["symbol"].upper().removeprefix("US.") for i in raw})
    bars = data.load_all(bars_dir, syms) if syms else {}
    acct = store.account()
    px = prices_now(cfg, load_bars(cfg, bars_dir, day), acct)
    eq = equity_of(acct, px)
    taken, scored = catalyst.tickets_from_ideas(cfg, str(day.date()), raw, bars, eq)
    store.write("catalyst_tickets.json", taken)
    for r in scored:
        store.log("ideas", r)
    store.write("ideas.json", [])
    return {"day": str(day.date()), "equity": round(eq, 2), "min_score": cfg.catalyst.min_score,
            "scored": scored, "tickets": taken}


def record_fills(cfg: Cfg) -> dict:
    fills = store.read("fills.json", []) or []
    by_id = {r["id"]: r for r in store.read_log("orders") if r.get("id")}
    b = book()
    for f in fills:
        f["symbol"] = store.clean_symbol(f["symbol"])
        store.log("fills", f)
        t = by_id.get(f.get("ticket_id"))
        if t and t.get("sleeve") == "catalyst" and int(f.get("qty") or 0) > 0:
            b = catalyst.apply_fill(b, t, f)
    store.write("catalyst_book.json", b)
    store.write("fills.json", [])
    return {"recorded": len(fills), "catalyst_open": b}


def set_tp(symbol: str, order_id: str) -> dict:
    b = book()
    if symbol in b:
        b[symbol]["tp_order_id"] = order_id
        store.write("catalyst_book.json", b)
    return {"symbol": symbol, "tp_order_id": order_id, "found": symbol in b}


def eod(cfg: Cfg, bars_dir: str | Path, day: pd.Timestamp | None = None) -> dict:
    from . import report
    day = (day or today_et()).normalize()
    bars = load_bars(cfg, bars_dir, day)
    acct = store.account()
    px = prices_now(cfg, bars, acct)
    eq = equity_of(acct, px)
    mode, state, _ = current_mode(cfg, day, eq)
    rows = [r for r in store.read_log("equity") if r.get("day") != str(day.date())]
    gross = sum(q * px.get(s, 0) for s, q in acct["positions"].items() if s != cfg.universe.ballast) / eq
    rec = {"day": str(day.date()), "equity": round(eq, 2), "cash": round(acct["cash"], 2),
           "positions": acct["positions"], "gross_risk": round(gross, 4), "mode": mode,
           "benchmark_close": px.get(cfg.universe.benchmark)}
    store.log("equity", rec)
    paths = report.write_live(cfg, rows + [rec])
    return {"equity": rec, "reports": [str(p) for p in paths]}
