"""Live session steps. Each one is a CLI command owned by one agent; they talk only through `state/` files.

  Strategist  -> data/bars/*.json|csv, state/snapshot.json, state/events.json
                 `plan` : state/plan.json + state/tickets.json
  Risk Officer-> `risk-check`  : state/approved.json + state/rejected.json   (can only shrink or block)
  Executor    -> places approved orders via the moomoo MCP, writes state/fills.json + state/account.json,
                 then `record-fills`
  Risk Officer-> `guard` hourly at :15 + start of the closing chain: may write state/kill_tickets.json
                 (sell every risk position, hold cash)
  Orchestrator-> `eod`         : equity journal, metrics, reports/daily/<day>.md, reports/dashboard.html
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from . import catalyst, data, guided, risk, store
from .config import Cfg, symbols
from .orders import make_tickets
from .strategy import build_plan, correlation_cap

ET = ZoneInfo("America/New_York")


def today_et() -> pd.Timestamp:
    return pd.Timestamp(dt.datetime.now(ET).date())


def flat_by(cfg: Cfg, day: pd.Timestamp | None = None) -> str:
    day = (day or today_et()).normalize()
    half = str(day.date()) in set(cfg.execution.get("half_days") or [])
    return cfg.catalyst.get("flat_by_half_day_et" if half else "flat_by_et", "15:10")


def prices_now(cfg: Cfg, bars: dict[str, pd.DataFrame], acct: dict, day: pd.Timestamp | None = None) -> dict[str, float]:
    px = {s: float(df["close"].iloc[-1]) for s, df in bars.items()}
    px.update(acct.get("prices", {}))
    # A snapshot print only replaces the account's mark when it is newer: an 14:45 snapshot must not overwrite
    # a 15:11 broker read, and an 11:00 account read must not mask a 15:00 snapshot.
    try:
        acct_ts = dt.datetime.fromisoformat(str(acct.get("as_of"))).timestamp()
    except (TypeError, ValueError):
        acct_ts = 0.0
    for s, q in snapshot_for(day or today_et()).items():
        v = q.get("last") or q.get("price") or q.get("close")
        ts = data.epoch_ms(q.get("update_time")) / 1000.0
        if v and (s not in acct.get("prices", {}) or ts >= acct_ts):
            px[s] = float(v)
    return px


def equity_of(acct: dict, px: dict[str, float]) -> float:
    """Available cash + cash frozen against working orders + marked positions. The broker counts frozen cash
    as an asset, so leaving it out would read as a large fake loss whenever a limit order is still working."""
    return (acct["cash"] + float(acct.get("frozen_cash") or 0)
            + sum(q * px.get(s, 0) * (100 if store.is_option(s) else 1) for s, q in acct["positions"].items()))


def book() -> dict:
    return store.read("catalyst_book.json", {}) or {}


def core_positions(cfg: Cfg, acct: dict) -> dict[str, float]:
    """Account positions that belong to the rule-based sleeves: catalyst, guided and owner hand trades, and
    anything outside the core universe (options, shorts, other tickers) are left alone by
    plan/risk-check/kill tickets of the core."""
    uni = set(symbols(cfg))
    b, g, o = book(), guided.book(), (store.read("owner_book.json", {}) or {})
    out = {}
    for s, q in acct["positions"].items():
        q = (q - max(0, (b.get(s) or {}).get("qty", 0)) - max(0, int((g.get(s) or {}).get("qty") or 0))
             - max(0, int((o.get(s) or {}).get("qty") or 0)))
        if s in uni and q > 0:
            out[s] = q
    return out


def now_et_hhmm() -> str:
    return dt.datetime.now(ET).strftime("%H:%M")


def prev_close_equity(cfg: Cfg, day: pd.Timestamp) -> float:
    rows = [r for r in store.read_log("equity") if r.get("day") < str(day.date())]
    return float(rows[-1]["equity"]) if rows else store.start_equity(cfg)


def current_mode(cfg: Cfg, day: pd.Timestamp, equity: float) -> tuple[str, dict, list[str]]:
    if not store.contest_snapshot().get("start_equity"):
        store.ensure_contest_start(cfg, equity)
    start = store.start_equity(cfg) or equity
    state = store.read("state.json") or risk.new_state(cfg, start_equity=start)
    mode, state, notes = risk.update_mode(cfg, state, equity, day, prev_close_equity(cfg, day))
    if store.stop_requested():
        mode = "kill_day"
        state["mode_today"] = "kill_day"
        notes.append("manual STOP file present: kill switch")
    store.write("state.json", state)
    if notes:
        store.log("risk", {"day": str(day.date()), "mode": mode, "notes": notes, **state.get("last_check", {})})
    return mode, state, notes


def snapshot_for(day: pd.Timestamp) -> dict[str, dict]:
    """Today's partial bars, or nothing. The 17 Nov snapshot sat in the file overnight and every plan on
    the 18th read those late ticks as an 18 Nov bar - NKE showed 39.21 when it closed at 35.85."""
    doc = store.read("snapshot.json", {}) or {}
    if str(doc.get("_day") or "") != str(pd.Timestamp(day).normalize().date()):
        return {}
    return {store.clean_symbol(k): v for k, v in doc.items() if isinstance(v, dict) and not k.startswith("_")}


def load_bars(cfg: Cfg, folder: str | Path, day: pd.Timestamp) -> dict[str, pd.DataFrame]:
    """Universe bars plus any other symbol the Strategist has fetched into the folder: a scored catalyst
    outside the troughs (an IPO day one, a name that is not in the dip list) must be scoreable."""
    extra = [p.stem.removeprefix("US.") for p in Path(folder).glob("*.csv")]
    bars = data.load_all(folder, list(dict.fromkeys(symbols(cfg) + sorted(extra))))
    snap = snapshot_for(day)
    return data.apply_snapshot(bars, snap, day) if snap else bars


def _prune_book(mr: dict, positions: dict, day: pd.Timestamp, notes: list[str]) -> dict:
    """An entry planned on a previous session but never filled is not a position: drop it from the book so
    the plan neither holds it nor re-emits its price as an exit level."""
    held = {store.clean_symbol(s) for s, q in positions.items() if int(q or 0)}
    stale = sorted(s for s, v in mr.items()
                   if s not in held and str(v.get("entry_date", "")) < str(day.date()))
    for s in stale:
        mr.pop(s, None)
    if stale:
        notes.append("planned on an earlier session but never filled, so dropped from the book: "
                     + ", ".join(stale))
    return mr


def plan(cfg: Cfg, bars_dir: str | Path, day: pd.Timestamp | None = None) -> dict:
    day = (day or today_et()).normalize()
    bars = load_bars(cfg, bars_dir, day)
    bench = cfg.universe.benchmark
    if bench not in bars or bars[bench].index[-1].normalize() != day:
        last = str(bars[bench].index[-1].date()) if bench in bars and len(bars[bench]) else "missing"
        raise RuntimeError(f"stale data: {bench} last bar {last}, need a current-session snapshot for {day.date()}")
    missing = [s for s in symbols(cfg) if s not in bars]
    acct = store.account()
    px = prices_now(cfg, bars, acct, day)
    eq = equity_of(acct, px)
    mode, state, notes = current_mode(cfg, day, eq)
    events = store.read("events.json", {}) or {}
    mr = _prune_book(dict(state.get("mr") or {}), acct.get("positions") or {}, day, notes)
    p = build_plan(cfg, bars, day, mode=mode, mr_state=mr, events=events)
    gt = guided.book()
    weights = {s: w for s, w in p.weights.items() if s not in gt}   # the guided book owns these symbols
    others = {s: int(g.get("qty") or 0) * px[s] / eq for s, g in gt.items() if px.get(s)}
    for s, b in book().items():
        if b.get("instrument") != "option" and px.get(s):
            others[s] = others.get(s, 0.0) + abs(int(b["qty"])) * px[s] / eq
    cap_notes: list[str] = []
    weights = correlation_cap(cfg, weights, others, cap_notes)     # overlapping names share one ceiling
    tickets = make_tickets(cfg, str(day.date()), weights, core_positions(cfg, acct), acct["cash"], px, p.reasons,
                           equity=eq, playbooks=p.playbooks)
    out = {"day": str(day.date()), "equity": round(eq, 2), "mode": mode, "risk_notes": notes + cap_notes,
           "weights": weights, "reasons": p.reasons, "diagnostics": p.diagnostics,
           "playbooks": p.playbooks,
           "missing_data": missing, "pending_mr_state": p.mr_state,
           "thesis": "Liquid large/mid caps in a 200-day uptrend that just had a sharp RSI(2) pullback tend to "
                     "bounce; up to 6 positions (stocks and ETFs), 25% ceiling each, idle money in cash. "
                     "No new entries while SPY is below its 200-day average.",
           "invalidation": ("Per trade: stop just under the 200-day (or 3 ATR below entry), half banked at "
                            "+1.5 ATR, the runner trailed 1 ATR behind the high, the next-session loser cut, "
                            "2 sessions if flat, a 5-session winner cap. Sleeve: SPY below its 200-day average.")}
    store.write("plan.json", out)
    store.write("tickets.json", tickets)
    store.log("decisions", {k: out[k] for k in ("day", "equity", "mode", "weights", "reasons", "risk_notes")}
              | {"regime": p.diagnostics.get("regime_notes"), "tickets": len(tickets)})
    return out | {"tickets": tickets}


def _owner_approvals(cfg: Cfg, day: pd.Timestamp) -> set[str] | None:
    """Owner rule (19 Nov): no order at all — buy or sell — is placed unless its symbol is approved for that
    session. Entries and exits alike wait for the owner; the desk proposes. None means the gate is off."""
    ex = cfg.get("execution") or {}
    if not ex.get("require_owner_approval", False):
        return None
    doc = store.read("approvals.json", {}) or {}
    if str(doc.get("day")) != str(day.date()):
        return set()
    return {str(s).upper() for s in (doc.get("symbols") or [])}


def _split_approved(cfg: Cfg, day: pd.Timestamp, tickets: list[dict]) -> tuple[list[dict], list[dict]]:
    """(approved, held) for the owner gate. Held tickets are never handed to the Executor."""
    approvals = _owner_approvals(cfg, day)
    if approvals is None:
        return tickets, []
    ok = [t for t in tickets if str(t.get("symbol", "")).upper() in approvals]
    held = [{**t, "status": "held",
             "held": "no owner approval for today: the desk proposes, the owner approves"}
            for t in tickets if str(t.get("symbol", "")).upper() not in approvals]
    return ok, held


def risk_check(cfg: Cfg, bars_dir: str | Path, day: pd.Timestamp | None = None) -> dict:
    day = (day or today_et()).normalize()
    bars = load_bars(cfg, bars_dir, day)
    acct = store.account()
    px = prices_now(cfg, bars, acct, day)
    eq = equity_of(acct, px)
    mode, state, _ = current_mode(cfg, day, eq)
    tickets = [t for t in (store.read("tickets.json", []) or []) if t.get("day") == str(day.date())]
    placed_today = len([r for r in store.read_log("orders") if r.get("day") == str(day.date())
                        and r.get("status") == "approved"])
    core = core_positions(cfg, acct)
    ok, bad = risk.check_orders(cfg, tickets, core, acct["cash"], px, mode, placed_today, equity=eq,
                                occupied=acct["positions"])
    core_after = dict(core)
    for t in ok:
        sign = 1 if t["side"] == "BUY" else -1
        core_after[t["symbol"]] = core_after.get(t["symbol"], 0) + sign * t["qty"]
        if core_after[t["symbol"]] == 0:
            core_after.pop(t["symbol"])
    core_gross = risk.gross_of(cfg, core_after, px, eq)
    if (cfg.get("catalyst") or {}).get("enabled"):
        ctk = [t for t in (store.read("catalyst_tickets.json", []) or []) if t.get("day") == str(day.date())]
        cash_left = acct["cash"] + sum(t["qty"] * t["limit"] * (1 if t["side"] == "SELL" else -1) for t in ok)
        opened = len([r for r in store.read_log("orders") if r.get("day") == str(day.date())
                      and r.get("status") == "approved" and r.get("sleeve") == "catalyst" and r.get("action") == "open"])
        cok, cbad = catalyst.check(cfg, ctk, book(), eq, cash_left, px, mode, opened,
                                   core_gross=core_gross,
                                   max_total_gross=cfg.portfolio.get("max_total_gross", 0.98),
                                   min_cash_reserve=cfg.portfolio.get("min_cash_reserve", 0.0),
                                   now_hhmm=now_et_hhmm(), flat_by=flat_by(cfg, day),
                                   core_count=len(core_after) + sum(1 for s, q in acct["positions"].items()
                                                                    if q and s not in core))
        ok, bad = ok + cok, bad + cbad
        store.write("catalyst_tickets.json", [])
    ok, held = _split_approved(cfg, day, ok)                 # owner, 19 Nov: buys and sells both wait
    bad = bad + [{**t, "rejected": t["held"]} for t in held]
    store.write("held_orders.json", held)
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


def attention(cfg: Cfg, day: pd.Timestamp, mode: str) -> dict | None:
    """Owner ping (owner rule, 17 Nov): no 70+ setup and no catalyst trade in the first 30 minutes."""
    now = now_et_hhmm()
    if mode != "normal" or now < "10:00" or now > "14:00":
        return None
    ds = str(day.date())
    taken = [r for r in store.read_log("orders") if r.get("day") == ds and r.get("status") == "approved"
             and r.get("sleeve") == "catalyst"]
    filled = [r for r in store.read_log("fills") if r.get("day") == ds]
    if book() or taken or filled:                       # any fill counts as a trade, not just catalyst
        return None
    scores = [int(r.get("score") or 0) for r in store.read_log("ideas") if r.get("day") == ds]
    best = max(scores) if scores else 0
    if best >= int(cfg.catalyst.min_score):
        return None
    return {"day": ds, "as_of": now, "kind": "manual_override", "best_score": best,
            "detail": f"No {cfg.catalyst.min_score}+ setup by {now} ET (best {best}). To approve a "
                      f"{cfg.catalyst.get('override_min_score', 55)}+ idea: python -m ballast override "
                      f"--idea-id <id> --note '<why>'."}


def set_override(day: pd.Timestamp | None, idea_id: str = "", note: str = "", clear: bool = False) -> dict:
    """Owner manual override for one sub-70 idea (state/override.json, consumed by the next `ideas` run)."""
    day = (day or today_et()).normalize()
    if clear:
        store.write("override.json", {})
        store.log("notes", {"day": str(day.date()), "kind": "override", "detail": "cleared"})
        return {"day": str(day.date()), "cleared": True}
    if not idea_id:
        raise ValueError("--idea-id is required unless --clear is used")
    doc = {"day": str(day.date()), "idea_id": idea_id, "note": note or "owner manual override",
           "at": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds")}
    store.write("override.json", doc)
    store.log("notes", {"day": str(day.date()), "kind": "override", **doc})
    return doc


def guard(cfg: Cfg, bars_dir: str | Path, day: pd.Timestamp | None = None) -> dict:
    """Intraday check. On a kill, write tickets that sell every risk asset and hold cash."""
    day = (day or today_et()).normalize()
    bars = load_bars(cfg, bars_dir, day)
    acct = store.account()
    px = prices_now(cfg, bars, acct, day)
    eq = equity_of(acct, px)
    mode, state, notes = current_mode(cfg, day, eq)
    kill = []
    core = core_positions(cfg, acct)
    if mode in ("kill_day", "kill_dd"):
        w = {cfg.universe.ballast: 0.995} if cfg.portfolio.get("use_ballast", False) else {}
        kill = make_tickets(cfg, str(day.date()), w, core, acct["cash"], px,
                            {s: f"kill switch ({mode})" for s in core}, equity=eq)
        kill = [t for t in kill if t["side"] == "SELL"]
        ok, _ = risk.check_orders(cfg, kill, core, acct["cash"], px, mode, equity=eq)
        kill = ok
    kill, kill_held = _split_approved(cfg, day, kill)         # owner, 19 Nov: a sell needs his approval too
    for t in kill:
        store.log("orders", {"day": t["day"], "status": "approved", **t})
    for t in kill_held:
        store.log("orders", {"day": t["day"], "status": "held", **t})
    store.write("kill_tickets.json", kill)
    store.write("held_kills.json", kill_held)
    ex = []
    b = book()
    for sym in list(b):                                       # take-profit filled or closed by hand
        have = acct["positions"].get(sym, 0)
        if (b[sym]["qty"] > 0 and have <= 0) or (b[sym]["qty"] < 0 and have >= 0):
            store.log("fills", {"day": str(day.date()), "symbol": sym, "side": "CLOSE", "qty": abs(b[sym]["qty"]),
                                "price": px.get(sym), "sleeve": "catalyst",
                                "reason": "catalyst exit filled outside the desk (take-profit or manual close)",
                                "note": "position gone from account: take-profit or manual close"})
            b.pop(sym)
    store.write("catalyst_book.json", b)
    trail = []
    if (cfg.get("catalyst") or {}).get("enabled") and book():
        trail = catalyst.trail_stops(b, px)                   # breakeven at +1R, then a per-playbook ATR trail
        for m in trail:
            store.log("notes", {"day": str(day.date()), "kind": "trail", **m})
        store.write("catalyst_book.json", b)
        half = str(day.date()) in set(cfg.execution.get("half_days") or [])
        flat = cfg.catalyst.get("flat_by_half_day_et" if half else "flat_by_et", "15:45")
        held = {s: int(np.busday_count(b["opened"], str(day.date()))) for s, b in book().items()}
        ex = catalyst.exits(cfg, str(day.date()), book(), px, now_et_hhmm(), mode, flat, held)
    gb = guided.reconcile(str(day.date()), acct["positions"])
    gex = []
    if gb:
        gheld = {s: int(np.busday_count(g["opened"], str(day.date()))) for s, g in gb.items() if g.get("opened")}
        gex = guided.exits(cfg, str(day.date()), px, acct["positions"], gheld, mode, bars)
        ex += gex
    ex, ex_held = _split_approved(cfg, day, ex)               # owner, 19 Nov: stop exits wait for his yes
    for t in ex:
        store.log("orders", {"day": t["day"], "status": "approved", **t})
    for t in ex_held:
        store.log("orders", {"day": t["day"], "status": "held", **t})
    store.write("exit_tickets.json", ex)
    store.write("held_exits.json", ex_held)
    att = attention(cfg, day, mode)
    store.write("attention.json", att or {})
    out = {"day": str(day.date()), "equity": round(eq, 2), "mode": mode, "notes": notes,
           "check": state.get("last_check"), "kill_tickets": kill, "exit_tickets": ex,
           "held_kills": kill_held, "held_exits": ex_held,
           "trail_moves": trail, "catalyst_open": book(), "guided_open": gb, "attention": att}
    return out


def ideas(cfg: Cfg, bars_dir: str | Path, day: pd.Timestamp | None = None) -> dict:
    """Score and size the Strategist's catalyst ideas (state/ideas.json) -> state/catalyst_tickets.json."""
    day = (day or today_et()).normalize()
    raw = store.read("ideas.json", []) or []
    syms = sorted({i["symbol"].upper().removeprefix("US.") for i in raw})
    bars = data.load_all(bars_dir, syms) if syms else {}
    snap = snapshot_for(day)
    if snap:
        bars = data.apply_snapshot(bars, snap, day)
    acct = store.account()
    px = prices_now(cfg, load_bars(cfg, bars_dir, day), acct, day)
    eq = equity_of(acct, px)
    ov = store.read("override.json", {}) or {}
    if ov.get("day") != str(day.date()):
        ov = None
    taken, scored = catalyst.tickets_from_ideas(cfg, str(day.date()), raw, bars, eq,
                                                now_hhmm=now_et_hhmm(), flat_by=flat_by(cfg, day),
                                                override=ov)
    store.write("catalyst_tickets.json", taken)
    for r in scored:
        store.log("ideas", r)
    store.write("ideas.json", [])
    if ov:
        store.write("override.json", {})                    # one override, one scoring run
        store.log("notes", {"day": str(day.date()), "kind": "override_used", "idea_id": ov["idea_id"],
                            "taken": any(t.get("idea_id") == ov["idea_id"] for t in taken)})
    return {"day": str(day.date()), "equity": round(eq, 2), "min_score": cfg.catalyst.min_score,
            "override": bool(ov), "scored": scored, "tickets": taken, "flat_by_et": flat_by(cfg, day)}


def _book_entry_from_fill(mr: dict, f: dict) -> bool:
    """The plan books the price it saw, but the broker fills at the limit or better, and breakeven, the
    recovery band and the dashboard P&L all key off the entry. CRM filled 2.04 under the plan price on
    17 Nov, so the desk kept calling a winning position a loser."""
    sym, px = f.get("symbol"), float(f.get("price") or 0)
    v = mr.get(sym)
    if not v or px <= 0 or not str(f.get("side") or "").upper().startswith("B"):
        return False
    old = float(v.get("entry_price") or 0)
    if abs(old - px) < 0.005:
        return False
    v["entry_price"] = px
    store.log("notes", {"day": str(f.get("day") or ""), "kind": "entry_price_corrected", "symbol": sym,
                        "plan_price": old, "fill_price": px,
                        "note": "the book takes the traded price; breakeven and the recovery band key off it"})
    return True


def record_fills(cfg: Cfg) -> dict:
    """Journal the Executor's fills with the reason that caused each one, so the dashboard and the trade
    history can explain every entry and exit without re-reading the plan."""
    fills = store.read("fills.json", []) or []
    by_id = {r["id"]: r for r in store.read_log("orders") if r.get("id")}
    st = store.read("state.json", {}) or {}
    b, gb = book(), guided.book()
    priced = False
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for f in fills:
        f["symbol"] = store.clean_symbol(f["symbol"])
        t = by_id.get(f.get("ticket_id"))
        if not f.get("ts"):                                  # the Executor writes the day; time it now
            f["ts"] = now
        if t:
            for k in ("sleeve", "action", "reason", "score", "idea_id", "playbook", "horizon",
                      "position_side", "underlying", "stop", "target"):
                if t.get(k) is not None:
                    f.setdefault(k, t[k])
        f.setdefault("sleeve", "core")
        store.log("fills", f)
        priced |= _book_entry_from_fill(st.setdefault("mr", {}), f)
        if t and t.get("sleeve") == "catalyst" and int(f.get("qty") or 0) > 0:
            b = catalyst.apply_fill(b, t, f)
        if t and t.get("sleeve") == "guided":
            gb = guided.apply_fill(gb, f)
    if priced:
        store.write("state.json", st)
    store.write("catalyst_book.json", b)
    store.write("guided.json", gb)
    store.write("fills.json", [])
    return {"recorded": len(fills), "catalyst_open": b, "guided_open": gb}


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
    px = prices_now(cfg, bars, acct, day)
    eq = equity_of(acct, px)
    mode, state, _ = current_mode(cfg, day, eq)
    store.ensure_contest_start(cfg, store.start_equity(cfg) or eq)
    rows = [r for r in store.read_log("equity") if r.get("day") != str(day.date())]
    gross = sum(q * px.get(s, 0) for s, q in acct["positions"].items() if s != cfg.universe.ballast) / eq
    rec = {"day": str(day.date()), "equity": round(eq, 2), "cash": round(acct["cash"], 2),
           "positions": acct["positions"], "gross_risk": round(gross, 4), "mode": mode,
           "benchmark_close": px.get(cfg.universe.benchmark)}
    store.log("equity", rec)
    paths = report.write_live(cfg, rows + [rec])
    return {"equity": rec, "reports": [str(p) for p in paths]}


# ---------------------------------------------------------------------------------------------------------------------
# Account binding, MCP payload ingest, and the contest account switch
# ---------------------------------------------------------------------------------------------------------------------

def bind_account(cfg: Cfg, account_id: str, market: int = 100, account_type: int = 1,
                 title: str = "", equity: float | None = None, cash: float | None = None,
                 start_equity: float | None = None, contest: bool = False, reset: bool = False,
                 source: str = "owner") -> dict:
    """Bind the paper account used by every order path. Switching to a different account archives the old state
    and starts a clean contest journal, so the practice experiments never leak into the contest report."""
    blocked = store.blocked_accounts()
    if str(account_id) in blocked:
        raise ValueError(f"account {account_id} is blocked for Ballast: {blocked[str(account_id)]}")
    old = store.binding()
    switched = bool(old.get("account_id")) and str(old["account_id"]) != str(account_id)
    do_reset = reset or switched
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if do_reset:
        arch = store.ROOT / "archive" / f"bind_{old.get('account_id') or 'unbound'}_{ts}"
        arch.mkdir(parents=True, exist_ok=True)
        for name in ("moomoo.json", "contest.json", "state.json", "account.json"):
            p = store.path(name)
            if p.exists():
                shutil.copy2(p, arch / name)
        j = store.ROOT / "journal"
        if j.exists():
            shutil.move(str(j), arch / "journal")
        for name in ("state.json", "contest.json", "account.json", "catalyst_book.json", "tickets.json",
                     "approved.json", "rejected.json", "fills.json", "plan.json", "exit_tickets.json",
                     "ideas.json", "kill_tickets.json", "catalyst_tickets.json", "STOP",
                     "held_orders.json", "held_exits.json", "held_kills.json"):
            store.path(name).unlink(missing_ok=True)
        store.log("notes", {"role": "owner", "note": f"account bind reset: {old.get('account_id')} -> {account_id}",
                            "archive": str(arch)})
    start = float(start_equity if start_equity is not None else (equity if equity is not None
                                                                 else cfg.account.start_equity))
    binding = {"account_id": str(account_id), "market": int(market), "account_type": int(account_type),
               "title": title, "contest": bool(contest), "start_equity": round(start, 2),
               "equity": round(float(equity), 2) if equity is not None else None,
               "cash": round(float(cash), 2) if cash is not None else None,
               "bound_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "source": source}
    store.write("moomoo.json", binding)
    store.write("contest.json", {"start_equity": round(start, 2),
                                 "start_at": binding["bound_at"],
                                 "account_id": str(account_id), "market": int(market),
                                 "account_type": int(account_type), "title": title,
                                 "contest": bool(contest), "source": source})
    store.write("state.json", risk.new_state(cfg, start_equity=start))
    store.log("notes", {"role": "owner", "note": f"account bound: {account_id} ({title or 'no title'}), "
                                                 f"contest={contest}, start=${start:,.2f}"})
    return {"binding": binding, "reset": do_reset, "switched": switched}


def _load_json(path: str | Path):
    return json.loads(Path(path).read_text())


def link_check(ok: bool, tool: str = "", error: str = "", note: str = "") -> dict:
    """Record the health of the moomoo MCP link. In the desktop app one rejected trading call takes the whole
    connector down, so every agent that touches moomoo writes the result here and the dashboard shows it."""
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    prev = store.read("link.json", {}) or {}
    rec = {"ts": now, "ok": bool(ok), "tool": tool, "error": error, "note": note,
           "since": prev.get("since") if prev.get("ok") == ok else now,
           "last_ok": now if ok else prev.get("last_ok")}
    if ok:
        rec["account_as_of"] = (store.read("account.json", {}) or {}).get("as_of")
    store.write("link.json", rec)
    if not ok:
        store.log("notes", {"role": "risk-officer",
                            "note": f"moomoo link down: {tool or 'call'} {error}".strip()})
    return rec


def ingest_account(cfg: Cfg, cash_file: str | Path, positions_file: str | Path | None = None,
                   snapshot_file: str | Path | None = None) -> dict:
    """Turn raw MCP cash/positions payloads into state/account.json. This is the only account snapshot the engine
    trusts; the agents never hand-write cash or positions."""
    cinfo = data.normalize_cash(_load_json(cash_file))
    positions, prices, rows = {}, {}, []
    if positions_file:
        positions, prices, rows = data.normalize_positions(_load_json(positions_file))
    if snapshot_file and Path(snapshot_file).exists():
        snap = data.normalize_snapshot(_load_json(snapshot_file))
        for s, q in snap.items():
            prices.setdefault(s, q["last"])
    cash = float(cinfo["cash"])
    mult = lambda s: 100 if store.is_option(s) else 1
    long_mv = sum(q * prices.get(s, 0) * mult(s) for s, q in positions.items() if q > 0)
    short_mv = sum(q * prices.get(s, 0) * mult(s) for s, q in positions.items() if q < 0)
    total = cinfo.get("equity")
    # moomoo's `balance` is available cash and `hold` only covers working orders: 160% of a short's market
    # value is frozen out of `balance` and appears in neither field. Reconcile the frozen bucket against the
    # broker's total_asset so the same cash is never counted twice (20 Nov: NVDA long + TSLA short with four
    # working orders read as a fake +$43k gain when `hold` was added on top of an all-in cash figure).
    frozen = float(cinfo.get("frozen_cash") or 0)
    if total:
        frozen = max(frozen, float(total) - cash - long_mv - short_mv)
    computed = cash + frozen + long_mv + short_mv
    equity = float(total) if total else computed
    meta = store.account_meta()
    b = store.binding()
    meta = {**{k: b.get(k) for k in ("account_id", "market", "account_type", "title", "contest") if b.get(k) is not None},
            **meta}
    start = store.start_equity(cfg) or equity
    acct = {**meta,
            "as_of": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "cash": round(cash, 2), "frozen_cash": round(frozen, 2),
            "positions": positions, "prices": prices,
            "long_mv": round(long_mv, 2), "short_mv": round(short_mv, 2),
            "cash_available": round(float(cinfo["cash"]), 2),
            "equity": round(float(equity), 2), "start_equity": round(float(start), 2),
            "source": "moomoo MCP"}
    store.write("account.json", acct)
    if not store.contest_snapshot().get("start_equity"):
        store.ensure_contest_start(cfg, equity, meta)
    # A broker read is the day's authoritative equity point, so the curve moves even when the owner trades by
    # hand between cloud runs. One row per day: a second ingest replaces it rather than stacking a fake step.
    day = today_et()
    store.upsert_log("equity", {"day": str(day.date()), "equity": round(float(equity), 2),
                                "cash": round(cash, 2), "positions": positions,
                                "gross_risk": round((long_mv - short_mv) / float(equity), 4) if equity else 0,
                                "mode": (store.read("state.json", {}) or {}).get("mode_today", "normal"),
                                "benchmark_close": prices.get(cfg.universe.benchmark)})
    store.log("notes", {"role": "strategist", "note": f"account ingested: cash ${cash:,.2f}, equity ${equity:,.2f}, "
                                                    f"{len(positions)} positions"
                                                    + (f", short MV ${short_mv:,.2f}" if short_mv else "")})
    # An ingestion is the first place we learn a guided position is gone. The 18 Nov AMZN sale happened by
    # hand, and only the guard reconciled it, so a guard run would have sold shares the account no longer held.
    guided.reconcile(str(today_et().date()), positions)
    return acct


def ingest_snapshot(raw_file: str | Path) -> dict:
    snap = data.normalize_snapshot(_load_json(raw_file))
    store.write("snapshot.json", {"_day": str(today_et().date()), **snap})
    store.log("notes", {"role": "strategist", "note": f"snapshot ingested: {len(snap)} symbols"})
    return {"symbols": len(snap), "names": sorted(snap)[:20], "as_of": dt.datetime.now(dt.timezone.utc).isoformat()}


def ingest_bars(folder: str | Path, symbol: str, raw_file: str | Path) -> dict:
    df, path = data.ingest_bars(folder, symbol.upper().removeprefix("US."), _load_json(raw_file))
    last = str(df.index[-1].date())
    store.log("notes", {"role": "strategist", "note": f"bars ingested: {symbol} {len(df)} rows, last {last}"})
    return {"symbol": symbol, "rows": len(df), "last": last, "path": str(path)}


def ingest_calendar(raw_file: str | Path) -> dict:
    cal = data.normalize_calendar(_load_json(raw_file))
    store.write("calendar.json", cal)
    return {"days": len(cal), "first": min(cal) if cal else None, "last": max(cal) if cal else None}


def account_check(cfg: Cfg, require_contest: bool = False) -> dict:
    b = store.binding()
    a = store.read("account.json", {}) or {}
    problems = []
    if not b:
        problems.append("no state/moomoo.json binding: run bind-account")
    blocked = store.blocked_accounts()
    if b and str(b.get("account_id")) in blocked:
        problems.append(f"bound account {b['account_id']} is blocked for Ballast: {blocked[str(b['account_id'])]}")
    if a and str(a.get("account_id")) in blocked:
        problems.append(f"account snapshot is from blocked account {a['account_id']}")
    if require_contest and not b.get("contest"):
        problems.append("the bound account is not marked contest=true")
    if b and int(b.get("market") or 0) != 100:
        problems.append(f"market must be 100 (US), got {b.get('market')}")
    if b and int(b.get("account_type") or 0) not in (1, 2):
        problems.append(f"account_type must be 1 or 2, got {b.get('account_type')}")
    title = str(b.get("title") or a.get("title") or "")
    if title and "paper" not in title.lower() and not b.get("contest"):
        problems.append(f"account title does not look like a paper account: {title!r}")
    if not a:
        problems.append("no state/account.json: run ingest-account")
    elif b and a.get("account_id") and str(a["account_id"]) != str(b["account_id"]):
        problems.append(f"account snapshot is for {a['account_id']}, binding is {b['account_id']}")
    if a and float(a.get("equity") or 0) <= 0:
        problems.append("account equity is missing or zero")
    return {"ok": not problems, "problems": problems, "binding": b,
            "account": {k: a.get(k) for k in ("as_of", "cash", "equity", "account_id", "market", "title")}}


def seed_bars(target: str | Path = "data/bars", force: bool = False) -> dict:
    """Extract the compact recent-bar seed shipped with the repo. The live desk refreshes from MCP after this."""
    import tarfile
    src = Path(__file__).resolve().parent.parent / "seed" / "bars.tar.gz"
    if not src.exists():
        raise FileNotFoundError(f"seed archive missing: {src}")
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    with tarfile.open(src, "r:gz") as tf:
        members = [m for m in tf.getmembers() if m.isfile() and m.name.endswith(".csv")]
        for m in members:
            dest = target / Path(m.name).name
            if dest.exists() and not force:
                continue
            with tf.extractfile(m) as f, open(dest, "wb") as out:
                shutil.copyfileobj(f, out)
    return {"target": str(target), "files": len(list(target.glob("*.csv"))), "source": str(src)}

