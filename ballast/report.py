"""Reports: daily markdown, a self-contained HTML dashboard, and JSON summaries (for the deck and the judges)."""
from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

from . import metrics, store, trades as tradebook
from .config import Cfg

OUT = Path(__file__).resolve().parent.parent / "reports"


def _pct(x, d=2):
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def _svg_lines(series: dict[str, pd.Series], w=720, h=220) -> str:
    series = {k: v.dropna() for k, v in series.items() if v is not None and len(v.dropna()) > 1}
    if not series:
        return "<p>Not enough data yet.</p>"
    lo = min(v.min() for v in series.values())
    hi = max(v.max() for v in series.values())
    hi = hi if hi > lo else lo + 1
    colors = ["#2a6fdb", "#9aa4b2", "#d9822b"]
    out = [f'<svg viewBox="0 0 {w} {h + 24}" width="100%" role="img">']
    for i, (name, s) in enumerate(series.items()):
        n = len(s)
        pts = " ".join(f"{j / (n - 1) * (w - 10) + 5:.1f},{h - (v - lo) / (hi - lo) * (h - 10) - 5:.1f}"
                       for j, v in enumerate(s.values))
        out.append(f'<polyline fill="none" stroke="{colors[i % 3]}" stroke-width="2" points="{pts}"/>')
        out.append(f'<text x="{10 + i * 170}" y="{h + 18}" font-size="12" fill="{colors[i % 3]}">&#9632; '
                   f'{html.escape(name)}</text>')
    out.append(f'<text x="{w - 5}" y="12" font-size="11" text-anchor="end" fill="#667">{hi:,.0f}</text>')
    out.append(f'<text x="{w - 5}" y="{h - 2}" font-size="11" text-anchor="end" fill="#667">{lo:,.0f}</text>')
    return "".join(out) + "</svg>"


def _page(title: str, tiles: list[tuple[str, str]], chart: str, sections: list[tuple[str, str]]) -> str:
    t = "".join(f'<div class="tile"><div class="k">{html.escape(k)}</div><div class="v">{html.escape(v)}</div></div>'
                for k, v in tiles)
    s = "".join(f"<h2>{html.escape(h)}</h2>{body}" for h, body in sections)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>
body{{font-family:-apple-system,Segoe UI,Roboto,sans-serif;margin:24px auto;max-width:960px;padding:0 16px;color:#1d2433}}
h1{{font-size:22px}} h2{{font-size:16px;margin-top:28px}} .tiles{{display:flex;flex-wrap:wrap;gap:10px}}
.tile{{border:1px solid #e3e7ee;border-radius:8px;padding:10px 14px;min-width:120px}} .k{{font-size:12px;color:#667}}
.v{{font-size:20px;font-weight:600}} table{{border-collapse:collapse;width:100%;font-size:13px}}
td,th{{border-bottom:1px solid #eef1f5;padding:6px;text-align:left}} code{{font-size:12px}}
</style></head><body><h1>{html.escape(title)}</h1><div class="tiles">{t}</div>{chart}{s}</body></html>"""


def _table(rows: list[dict], cols: list[str]) -> str:
    if not rows:
        return "<p>None.</p>"
    head = "".join(f"<th>{html.escape(c)}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(r.get(c, '')))}</td>" for c in cols) + "</tr>"
                   for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def write_live(cfg: Cfg, equity_rows: list[dict]) -> list[Path]:
    OUT.mkdir(exist_ok=True)
    (OUT / "daily").mkdir(exist_ok=True)
    start = store.start_equity(cfg)
    eq = pd.Series({pd.Timestamp(r["day"]): r["equity"] for r in equity_rows}).sort_index()
    eq = pd.concat([pd.Series({eq.index[0] - pd.Timedelta(days=1): start}), eq]) if len(eq) else eq
    m = metrics.summary(eq) if len(eq) > 2 else {}
    b0 = next((r["benchmark_close"] for r in equity_rows if r.get("benchmark_close")), None)
    bench = pd.Series({pd.Timestamp(r["day"]): start * r["benchmark_close"] / b0
                       for r in equity_rows if r.get("benchmark_close") and b0})
    last = equity_rows[-1]
    decisions = store.read_log("decisions")[-10:]
    fills = store.read_log("fills")[-20:]
    risk_events = store.read_log("risk")[-20:]
    summary = {"as_of": last["day"], "equity": last["equity"], "return": last["equity"] / start - 1,
               "metrics": m, "mode": last["mode"], "gross_risk": last["gross_risk"],
               "positions": last["positions"], "days": len(equity_rows)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=str))

    md = [f"# Ballast daily report: {last['day']}", "",
          f"- Equity: ${last['equity']:,.2f} ({_pct(last['equity'] / start - 1)} since start)",
          f"- Risk mode at close: {last['mode']}; money at risk: {_pct(last['gross_risk'], 1)}",
          f"- Max drawdown so far: {_pct(m.get('max_drawdown'))}; Sharpe (annualised, small sample): {m.get('sharpe')}",
          f"- Positions: {last['positions']}", ""]
    if decisions:
        d = decisions[-1]
        md += ["## Today's decision", "", *[f"- {s}: {w:.1%}: {d['reasons'].get(s, '')}" for s, w in d["weights"].items()],
               "", f"Regime notes: {d.get('regime') or 'none'}", ""]
    todays = [f for f in fills if str(f.get("day", "")) == last["day"]]
    fill_lines = [f"- {f['side']} {f['qty']} {f['symbol']} @ {f['price']}" for f in todays] or ["- none"]
    risk_lines = [f"- {r['day']}: {r['mode']}: {'; '.join(r['notes'])}" for r in risk_events
                  if r.get("day") == last["day"]] or ["- none"]
    md += ["## Fills today", "", *fill_lines, "", "## Risk events", "", *risk_lines, ""]
    p_md = OUT / "daily" / f"{last['day']}.md"
    p_md.write_text("\n".join(md))

    tiles = [("Equity", f"${last['equity']:,.0f}"), ("Return", _pct(last["equity"] / start - 1)),
             ("Max drawdown", _pct(m.get("max_drawdown"))), ("Sharpe", str(m.get("sharpe", "n/a"))),
             ("At risk", _pct(last["gross_risk"], 1)), ("Mode", last["mode"])]
    chart = _svg_lines({"Ballast": eq, "SPY (same start)": bench})
    pos_rows = [{"symbol": s, "qty": q} for s, q in last["positions"].items()]
    dec_rows = [{"day": d["day"], "mode": d["mode"], "weights": ", ".join(f"{s} {w:.0%}" for s, w in d["weights"].items())}
                for d in decisions]
    page = _page("Ballast: live contest dashboard", tiles, chart, [
        ("Positions", _table(pos_rows, ["symbol", "qty"])),
        ("Recent decisions", _table(dec_rows, ["day", "mode", "weights"])),
        ("Recent fills", _table(fills, ["day", "side", "qty", "symbol", "price"])),
        ("Risk events", _table([{**r, "notes": "; ".join(r["notes"])} for r in risk_events], ["day", "mode", "notes"])),
    ])
    p_html = OUT / "dashboard.html"
    p_html.write_text(page)
    return [p_md, p_html, OUT / "summary.json"]


def write_backtest(res: dict, folder: Path | None = None) -> list[Path]:
    folder = folder or OUT / "backtest"
    folder.mkdir(parents=True, exist_ok=True)
    res["curve"].to_csv(folder / "curve.csv")
    keys = ["summary", "first_half", "second_half", "benchmark_summary", "contest_windows", "benchmark_windows",
            "avg_gross_risk", "orders"]
    (folder / "summary.json").write_text(json.dumps({k: res[k] for k in keys}, indent=2, default=str))
    s, b, w, bw = res["summary"], res["benchmark_summary"], res["contest_windows"], res["benchmark_windows"]
    tiles = [("Total return", _pct(s.get("total_return"))), ("Annual vol", _pct(s.get("ann_vol"))),
             ("Sharpe", str(s.get("sharpe"))), ("Max drawdown", _pct(s.get("max_drawdown"))),
             ("8-session windows up", _pct(w.get("pct_positive"), 0)), ("Avg at risk", _pct(res["avg_gross_risk"], 0))]
    rows = [{"metric": k, "Ballast": s.get(k), "SPY": b.get(k)} for k in
            ["total_return", "cagr", "ann_vol", "sharpe", "sortino", "max_drawdown", "calmar", "worst_day"]]
    wrows = [{"metric": k, "Ballast": w.get(k), "SPY": bw.get(k)} for k in
             ["pct_positive", "median_return", "p05_return", "median_max_dd", "p05_max_dd", "pct_hit_drawdown_kill"]]
    halves = [{"half": "first", **res["first_half"]}, {"half": "second", **res["second_half"]}]
    page = _page("Ballast: backtest", tiles, _svg_lines({"Ballast": res["curve"]["equity"], "SPY": res["benchmark"]}), [
        ("Ballast vs SPY", _table(rows, ["metric", "Ballast", "SPY"])),
        ("Every 8-session window (contest length)", _table(wrows, ["metric", "Ballast", "SPY"])),
        ("Halves (stability check)", _table(halves, ["half", "total_return", "sharpe", "max_drawdown", "ann_vol"])),
        ("Risk events", _table(res["risk_events"][-30:], ["day", "mode", "notes"])),
    ])
    (folder / "backtest.html").write_text(page)
    return [folder / "summary.json", folder / "backtest.html", folder / "curve.csv"]


def _watchlist(cfg: Cfg, today: str, held: set[str]) -> dict:
    """The dashboard's watchlist; a missing bars folder must never take the status file down.

    Failed rallies from `ballast put-scan` join the same table under the `failed_rally_put` playbook, so
    the owner sees the downside watch in the same place as the dip watch."""
    try:
        from . import watchlist
        doc = watchlist.build(cfg, pd.Timestamp(today), positions=held)
    except Exception as e:
        return {"day": today, "rows": [], "error": f"{type(e).__name__}: {e}"}
    puts = (store.read("put_candidates.json", {}) or {}).get("rows") or []
    have = {r.get("symbol") for r in doc.get("rows", [])}
    added = 0
    for p in puts:
        if p.get("symbol") in have or len(doc.get("rows", [])) >= 32:
            continue
        doc.setdefault("rows", []).append({
            "symbol": p["symbol"], "theme": "", "theme_watch": "",
            "sleeve": "put watch", "setup": f"put · failed_rally_put · {p['setup']}",
            "playbook": "failed_rally_put", "price": p.get("close"), "day_pct": None,
            "rsi2": p.get("rsi2"), "vs200": p.get("sma200_gap_pct"), "atr_pct": None,
            "last": p.get("as_of"), "held": p.get("symbol") in held,
            "status": "armed",
            "trigger": (f"buy a 5-9 DTE put, strike within 2% of spot; underlying stop "
                        f"{p['underlying_stop']}, target {p['underlying_target']}"),
        })
        added += 1
    if added:
        doc["shown"] = int(doc.get("shown") or 0) + added
        doc["total"] = int(doc.get("total") or 0) + added
    return doc


def write_status(cfg: Cfg, live_mod=None) -> Path | None:
    """reports/status.json: one file the monitoring dashboard reads (refreshed after every agent step)."""
    import datetime as dt
    from zoneinfo import ZoneInfo
    from . import live as L
    try:
        acct = store.account()
    except FileNotFoundError:
        return None
    now = dt.datetime.now(ZoneInfo("America/New_York"))
    today = now.date().isoformat()
    px = dict(acct.get("prices", {}))
    try:
        acct_ts = dt.datetime.fromisoformat(str(acct.get("as_of"))).timestamp()
    except (TypeError, ValueError):
        acct_ts = 0.0
    for s, q in L.snapshot_for(pd.Timestamp(today)).items():
        v = q.get("last")
        ts = L.data.epoch_ms(q.get("update_time")) / 1000.0
        if v and (s not in px or ts >= acct_ts):
            px[s] = float(v)
    eq = L.equity_of(acct, px)
    start = store.start_equity(cfg)
    eq_rows = store.read_log("equity")
    prev = [r for r in eq_rows if r.get("day") < today]
    day_start = float(prev[-1]["equity"]) if prev else start
    state = store.read("state.json", {}) or {}
    # state.json is written by the steps that run in the cloud, so the local peak can lag a broker read.
    peak = max([float(state.get("peak_equity") or 0), float(eq)] + [float(r["equity"]) for r in eq_rows
                                                                    if r.get("equity")])
    book = store.read("catalyst_book.json", {}) or {}
    gbook = store.read("guided.json", {}) or {}
    obook = store.read("owner_book.json", {}) or {}
    acct_day = (acct.get("as_of") or "")[:10]
    closed_owner = {}
    for c in obook.get("_closed", []):
        cd = (c.get("closed") or "")[:10]
        if cd and acct_day and cd >= acct_day and c.get("symbol") in acct["positions"]:
            closed_owner[c["symbol"]] = c
    if closed_owner:
        open_acct = dict(acct, positions={s: q for s, q in acct["positions"].items() if s not in closed_owner})
        eq = L.equity_of(open_acct, px)
        for s, c in closed_owner.items():
            exit_px = float(c["exit"]) if c.get("exit") else px.get(s, 0.0)
            eq += abs(float(c["qty"])) * exit_px
    desk_marks = round(eq, 2)
    if acct.get("equity"):
        eq = float(acct["equity"])
    mr = (state.get("mr") or {})
    positions = []
    for s, q in sorted(acct["positions"].items()):
        if s in closed_owner:
            continue
        p = px.get(s, 0.0)
        mult = 100 if store.is_option(s) else 1
        g, b, o = gbook.get(s), book.get(s), obook.get(s)
        row = {"symbol": s, "qty": q, "price": round(p, 4), "value": round(q * p * mult, 2),
               "weight": round(q * p * mult / eq, 4) if eq else None,
               "sleeve": "guided" if g else "catalyst" if b else "owner" if o else
                         (mr.get(s, {}).get("sleeve") or ("ballast" if s == cfg.universe.ballast else "core"))}
        side = -1 if q < 0 else 1
        if g:
            ep = float(g["entry"]) if g.get("entry") else None
            row.update({"entry": round(ep, 4) if ep else None, "stop": g.get("stop"), "target": g.get("target"),
                        "entry_date": g.get("opened"),
                        "horizon": f"max {g.get('max_sessions', 2)} sessions", "reason": g.get("note"),
                        "unrealized": round((p - ep) * q * mult, 2) if ep else None})
            if ep:
                row["unrealized_pct"] = round((p / ep - 1) * 100 * side, 2)
        elif b:
            row.update({"entry": round(b["entry"], 4), "stop": b["stop"], "target": b["target"],
                        "horizon": b.get("horizon"), "unrealized": round((p - b["entry"]) * b["qty"] * mult, 2),
                        "reason": b.get("reason"),
                        "at_risk": round(abs(float(b["qty"])) * abs(float(b["entry"]) - float(b["stop"])) * mult, 2)})
        elif o:
            ep = float(o["entry"]) if o.get("entry") else None
            row.update({"entry": round(ep, 4) if ep else None, "stop": o.get("stop"), "target": o.get("target"),
                        "entry_date": o.get("opened"), "reason": o.get("note"),
                        "horizon": "owner's own trade: the desk records and marks it, never exits it",
                        "unrealized": round((p - ep) * q * mult, 2) if ep else None,
                        "at_risk": round(abs(float(o["entry"]) - float(o["stop"])) * abs(q) * mult, 2)
                        if ep and o.get("stop") else 0.0})
            if ep:
                row["unrealized_pct"] = round((p / ep - 1) * 100 * side, 2)
        elif s in mr:
            ep = mr[s].get("entry_price")
            st = mr[s].get("stop_price")
            row.update({"entry": ep, "entry_date": mr[s].get("entry_date"), "stop": st,
                        "at_risk": round(abs(q * (ep - st)), 2) if ep and st else 0.0,
                        "unrealized": round((p - ep) * q, 2) if ep else None})
        row.setdefault("at_risk", 0.0)
        positions.append(row)
    rt = tradebook.round_trips(store.read_log("fills"), px)
    # The fills journal reconstructs owner hand trades imperfectly (wrong exits/qty, missing closes).
    # owner_book._closed is broker-confirmed, so it wins for any owner trade it covers.
    owner_keys = set()
    owner_trades = []
    for c in obook.get("_closed", []):
        sym = c.get("symbol"); qty = float(c.get("qty") or 0)
        if not sym or not qty:
            continue
        sign = 1 if qty > 0 else -1
        entry = float(c["entry"]) if c.get("entry") else None
        exit_px = float(c["exit"]) if c.get("exit") else px.get(sym)
        realized = c.get("realized")
        if realized is None and entry is not None and exit_px is not None:
            realized = (exit_px - entry) * abs(qty) * sign
        pnl = float(realized) if realized is not None else 0.0
        ret = (exit_px / entry - 1) * sign * 100 if entry and exit_px else None
        owner_keys.add((sym, c.get("opened")))
        owner_trades.append({
            "symbol": sym, "side": "long" if sign > 0 else "short", "sleeve": "owner",
            "qty": int(abs(qty)), "entry": round(entry, 4) if entry else None,
            "entry_day": c.get("opened"), "entry_at": "",
            "exit": round(exit_px, 4) if exit_px else None,
            "exit_day": (c.get("closed") or "")[:10], "exit_at": "", "hold": "",
            "pnl": round(pnl, 2), "ret_pct": round(ret, 2) if ret is not None else None,
            "outcome": "win" if pnl > 0 else "loss" if pnl < 0 else "flat",
            "entry_reason": c.get("note") or "owner hand trade (broker-confirmed)",
            "exit_reason": "owner manual close" + ("" if c.get("exit") else " — exit fill pending; pnl is a live-mark estimate"),
            "score": None, "playbook": None, "entry_ticket": None, "exit_ticket": None, "entry_id": None,
        })
    if owner_trades:
        rt["closed"] = [t for t in rt["closed"]
                        if not (t.get("sleeve") in ("owner", "owner-manual")
                                and (t["symbol"], t.get("entry_day")) in owner_keys)]
        rt["closed"] = sorted(rt["closed"] + owner_trades,
                              key=lambda r: (r.get("exit_day") or "", r.get("exit_at") or ""), reverse=True)
    open_reason = {o["symbol"]: o for o in rt["open"]}
    for row in positions:                              # the fill that opened a core position carries its reason
        o = open_reason.get(row["symbol"])
        if o:
            row.setdefault("entry_reason", o.get("entry_reason"))
            row.setdefault("playbook", o.get("playbook"))
            row.setdefault("entry_at", o.get("entry_at"))
        if o and o.get("entry") and row["sleeve"] not in ("guided", "catalyst", "owner"):
            row["entry"], row["entry_date"] = o["entry"], o.get("entry_day")
            row["unrealized"] = round((row["price"] - o["entry"]) * row["qty"], 2)
            row["unrealized_pct"] = round((row["price"] / o["entry"] - 1) * 100, 2)
        row.setdefault("entry_reason", row.get("reason"))
    todays = lambda j: [r for r in store.read_log(j) if r.get("day") == today]
    notes = store.read_log("notes")
    agents = {}
    for j in ("notes", "decisions", "orders", "fills", "risk", "ideas", "equity"):
        for r in store.read_log(j):
            role = r.get("role") or {"decisions": "strategist", "orders": "executor", "fills": "executor",
                                     "risk": "risk-officer", "ideas": "strategist",
                                     "equity": "orchestrator"}.get(j)
            if role and r.get("ts") and r["ts"] > agents.get(role, {}).get("ts", ""):
                agents[role] = {"ts": r["ts"], "what": (r.get("thesis") or r.get("verdict") or r.get("decision")
                                                        or r.get("status") or r.get("note") or j)}
    pv = sum(float(r.get("value") or 0) for r in positions)
    pcost = sum(float(r["entry"]) * float(r["qty"]) * (100 if store.is_option(r["symbol"]) else 1)
                for r in positions if r.get("entry"))
    pun = sum(float(r["unrealized"]) for r in positions if r.get("unrealized") is not None)
    status = {
        "as_of": now.isoformat(timespec="seconds"), "profile": cfg.get("profile_name", "active"),
        "equity": round(eq, 2), "cash": round(acct["cash"], 2),
        "frozen_cash": round(float(acct.get("frozen_cash") or 0), 2) or None, "start_equity": start,
        "contest_return": round(eq / start - 1, 5), "day_pnl": round(eq / day_start - 1, 5),
        "day_pnl_usd": round(eq - day_start, 2), "day_base": round(day_start, 2),
        "desk_marks_equity": desk_marks,
        "mode": state.get("mode_today", "normal"), "peak_equity": round(peak, 2),
        "drawdown": round(eq / peak - 1, 5),
        "stop_file": store.stop_requested(), "positions": positions,
        "link": store.read("link.json", {}) or None,
        "positions_summary": {"count": len(positions), "value": round(pv, 2),
                              "cost": round(pcost, 2) if pcost else None, "unrealized": round(pun, 2),
                              "unrealized_pct": round(pun / pcost * 100, 2) if pcost else None,
                              "day_pnl": None, "weight": round(pv / eq, 5) if eq else None},
        "owner_override": store.read("override.json", {}) or None,
        "owner_closed_since_broker": [
            {"symbol": s, "qty": c["qty"], "exit": c.get("exit"), "realized": c.get("realized"),
             "exit_confirmed": c.get("exit") is not None,
             "note": "closed by owner after the last broker read; equity uses the exit fill" if c.get("exit")
                     else "closed by owner; exit fill pending broker reconnect — equity marks it at the live price (estimate)"}
            for s, c in closed_owner.items()],
        "broker": {"equity": acct.get("equity"), "cash": acct.get("cash_available", acct.get("cash")),
                   "long_mv": acct.get("long_mv"), "short_mv": acct.get("short_mv"),
                   "as_of": acct.get("as_of"), "source": acct.get("source")},
        "approvals": {"day": today, "symbols": sorted((store.read("approvals.json", {}) or {}).get("symbols") or [])
                      if str((store.read("approvals.json", {}) or {}).get("day")) == today else []},
        "held": {"orders": store.read("held_orders.json", []) or [],
                 "exits": store.read("held_exits.json", []) or [],
                 "kills": store.read("held_kills.json", []) or []},
        "watchlist": _watchlist(cfg, today, {p["symbol"] for p in positions}),
        "trades": rt["closed"][:60], "open_trades": rt["open"], "trade_stats": tradebook.stats(rt["closed"]),
        "playbook_stats": tradebook.playbook_stats(rt["closed"]),
        "attention": store.read("attention.json", {}) or None,
        "orders_today": todays("orders")[-60:], "fills_today": todays("fills")[-60:],
        "ideas_today": todays("ideas")[-40:], "notes_today": [n for n in notes if n.get("day") == today][-20:],
        "agents": agents,
        "equity_curve": [{"day": r["day"], "equity": r["equity"], "benchmark": r.get("benchmark_close")}
                         for r in eq_rows],
        "limits": {"daily_soft_stop": cfg.risk.daily_soft_stop, "daily_kill": cfg.risk.daily_kill,
                   "drawdown_kill": cfg.risk.drawdown_kill,
                   "catalyst_min_score": (cfg.get("catalyst") or {}).get("min_score")},
    }
    p = OUT / "status.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(status, indent=1, default=str))
    write_dashboard()
    return p


_DASHBOARD = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Ballast desk</title><style>
:root{--bg:#f7f8fa;--card:#fff;--fg:#1d2433;--muted:#667085;--line:#e3e7ee;--ok:#1a7f4b;--warn:#b26a00;
--bad:#b42318;--accent:#2a6fdb;--chip:#eef2f8}
@media (prefers-color-scheme:dark){html:not([data-theme="light"]){--bg:#0f1319;--card:#171d26;--fg:#e6eaf0;
--muted:#9aa4b2;--line:#273040;--ok:#4ade80;--warn:#fbbf24;--bad:#f87171;--accent:#7aa7f0;--chip:#1e2633}}
html[data-theme="dark"]{--bg:#0f1319;--card:#171d26;--fg:#e6eaf0;--muted:#9aa4b2;--line:#273040;
--ok:#4ade80;--warn:#fbbf24;--bad:#f87171;--accent:#7aa7f0;--chip:#1e2633}
html[data-theme="light"]{--bg:#f7f8fa;--card:#fff;--fg:#1d2433;--muted:#667085;--line:#e3e7ee;
--ok:#1a7f4b;--warn:#b26a00;--bad:#b42318;--accent:#2a6fdb;--chip:#eef2f8}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:14px/1.45 -apple-system,Segoe UI,Roboto,sans-serif}
header{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;
padding:14px 18px;background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:2}
.brand{font-size:18px}.sub{color:var(--muted);font-size:12px;margin-left:8px}
.hdr-right{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
button{border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:6px;
padding:6px 10px;font:inherit;cursor:pointer}button:hover{border-color:var(--accent)}
.pill{border-radius:999px;padding:3px 10px;font-size:12px;font-weight:600;background:var(--chip);white-space:nowrap}
.pill.ok{color:var(--ok)}.pill.warn{color:var(--warn)}.pill.bad{color:var(--bad)}
.muted{color:var(--muted)}.time{font-size:12px;color:var(--muted)}
.banner{margin:14px 18px 0;padding:8px 12px;border-radius:8px;font-size:13px;border:1px solid var(--line)}
.banner.ok{background:color-mix(in srgb,var(--ok) 10%,var(--card));color:var(--ok)}
.banner.warn{background:color-mix(in srgb,var(--warn) 12%,var(--card));color:var(--warn)}
.banner.bad{background:color-mix(in srgb,var(--bad) 12%,var(--card));color:var(--bad)}
main{padding:14px 18px 28px;max-width:1100px;margin:0 auto}
h2{font-size:15px;margin:22px 0 8px;scroll-margin-top:70px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.tile .k{font-size:12px;color:var(--muted)}.tile .v{font-size:20px;font-weight:650;margin-top:2px}
.tile .s{font-size:11px;color:var(--muted);margin-top:2px}
.v.ok{color:var(--ok)}.v.warn{color:var(--warn)}.v.bad{color:var(--bad)}
.panel{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px;overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
th{color:var(--muted);font-weight:600}tr:last-child td{border-bottom:0}
.chip{display:inline-block;border-radius:999px;padding:1px 8px;font-size:11px;background:var(--chip)}
.agents{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px}
.agent{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 10px}
.agent .row{display:flex;gap:7px;align-items:center;font-weight:600}
.dot{width:9px;height:9px;border-radius:50%;background:var(--bad)}
.dot.ok{background:var(--ok)}.dot.warn{background:var(--warn)}
.agent .what{font-size:12px;color:var(--muted);margin-top:4px;overflow-wrap:anywhere}
.score{position:relative;height:14px;background:var(--chip);border-radius:4px;min-width:130px}
.score i{position:absolute;inset:0 auto 0 0;background:var(--accent);border-radius:4px}
.score b{position:absolute;top:-2px;bottom:-2px;left:70%;width:2px;background:var(--warn)}
.note{padding:6px 0;border-bottom:1px solid var(--line)}.note:last-child{border-bottom:0}
.num.ok{color:var(--ok)}.num.bad{color:var(--bad)}.num{white-space:nowrap}
button.info{border:0;background:var(--chip);color:var(--muted);border-radius:50%;width:20px;height:20px;
padding:0;font:600 11px/20px -apple-system,Segoe UI,Roboto,sans-serif;text-align:center;cursor:pointer}
button.info:hover{color:var(--accent)}
tr.detail td{background:color-mix(in srgb,var(--accent) 7%,var(--card));white-space:normal;overflow-wrap:anywhere}
table.trades th,table.trades td{white-space:normal;overflow-wrap:anywhere}
#pbstats table{font-size:12px}#pbstats .pb{overflow-wrap:anywhere}
.why{display:grid;grid-template-columns:118px 1fr;gap:4px 12px;font-size:12.5px;padding:2px 0}
.why div{overflow-wrap:anywhere}
.why b{color:var(--muted);font-weight:600}
footer{color:var(--muted);font-size:12px;text-align:center;padding:0 18px 24px}
@media(max-width:520px){.tile .v{font-size:17px}th,td{padding:5px}}
</style></head><body>
<header><div><span class="brand"><strong>Ballast</strong></span><span class="sub" id="profile"></span></div>
<div class="hdr-right"><span class="pill" id="fresh"></span><span class="pill" id="link"></span><span class="pill" id="mode"></span>
<span class="time" id="asof"></span><button id="refresh">Refresh now</button>
<button id="theme" title="Light / dark">&#9681;</button><span class="time" id="countdown"></span></div></header>
<div class="banner ok" id="banner"></div><main>
<section><h2>At a glance</h2><div class="tiles" id="tiles"></div></section>
<section><h2>Waiting on you <span class="muted">(the desk proposes, you approve: add the symbol to state/approvals.json for today)</span></h2>
<div class="panel" id="approvals"></div></section>
<section><h2>Positions <span class="muted">(open positions marked live; i = why entered and the plan)</span></h2>
<div class="muted" id="psum" style="margin-bottom:6px"></div><div class="panel" id="positions"></div></section>
<section><h2>Equity</h2><div class="panel" id="curve"></div></section>
<section><h2>Watchlist <span class="muted">(what the desk is watching; i = the trigger for each name)</span></h2>
<div class="muted" id="wsub" style="margin-bottom:6px"></div><div class="panel" id="watch"></div></section>
<section><h2>Agents</h2><div class="agents" id="agents"></div></section>
<section><h2>Trade history <span class="muted">(closed trades; the i shows why it was opened and why it closed)</span></h2>
<div class="muted" id="tstats" style="margin-bottom:6px"></div><div class="panel" id="trades"></div>
<div class="panel" id="pbstats" style="margin-top:8px"></div></section>
<section><h2>Ideas scored today <span class="muted">(bar marks the entry threshold)</span></h2>
<div class="panel" id="ideas"></div></section>
<section><h2>Desk notes</h2><div class="panel" id="notes"></div></section>
<section><h2>Orders today</h2><div class="panel" id="orders"></div></section>
<section><h2>Fills today</h2><div class="panel" id="fills"></div></section>
</main><footer>Paper trading only. Not investment advice. Source: reports/status.json.</footer>
<script>
let S = /*DATA*/;
const MIN = 60000, REFRESH_MIN = 1;
const $ = id => document.getElementById(id);
const money = v => Number(v).toLocaleString(undefined, {style:"currency", currency:"USD", maximumFractionDigits:0});
const money2 = v => Number(v).toLocaleString(undefined, {style:"currency", currency:"USD", minimumFractionDigits:2});
const pct = (v, d=2) => (Number(v)*100).toFixed(d) + "%";
const signed = v => (Number(v) >= 0 ? "+" : "") + pct(v);
const sgn = v => (Number(v) >= 0 ? "+" : "\u2212") + money2(Math.abs(Number(v)));
const pair = (a, b) => a == null && b == null ? "" : twoLines(a, b);
const cls = v => Number(v) > 0 ? "ok" : Number(v) < 0 ? "bad" : "";
const esc = t => String(t == null ? "" : t);
function el(tag, c, text) { const e = document.createElement(tag); if (c) e.className = c;
  if (text != null) e.textContent = esc(text); return e; }
function grid(box, cols, rows, detail, cls) {
  box.innerHTML = ""; if (!rows || !rows.length) { box.appendChild(el("p", "muted", "None.")); return; }
  const t = el("table"), hr = el("tr"); if (cls) t.className = cls;
  cols.forEach(c => hr.appendChild(el("th", null, c[0])));
  t.appendChild(hr);
  rows.forEach(r => {
    const tr = el("tr"); let btn = null;
    cols.forEach((c, i) => {
      const v = typeof c[1] === "function" ? c[1](r) : r[c[1]], td = el("td");
      if (v && v.nodeType) td.appendChild(v); else td.textContent = v == null ? "" : esc(v);
      if (detail && i === 0) {
        btn = el("button", "info", "i"); btn.title = "Why this trade";
        td.appendChild(document.createTextNode(" ")); td.appendChild(btn);
      }
      tr.appendChild(td);
    });
    t.appendChild(tr);
    if (!detail) return;
    const dr = el("tr", "detail"); dr.style.display = "none";
    const dd = el("td"); dd.colSpan = cols.length;
    const w = el("div", "why");
    detail(r).forEach(([k, v]) => { w.appendChild(el("b", null, k)); w.appendChild(el("div", null, v)); });
    dd.appendChild(w); dr.appendChild(dd); t.appendChild(dr);
    btn.onclick = () => { dr.style.display = dr.style.display === "none" ? "" : "none"; };
  });
  box.appendChild(t);
}
function num(v, d) { return (Number(v) >= 0 ? "+" : "") + Number(v).toFixed(d); }
function table(box, cols, rows) {
  box.innerHTML = ""; if (!rows || !rows.length) { box.appendChild(el("p", "muted", "None.")); return; }
  const t = el("table"), hr = el("tr");
  cols.forEach(c => hr.appendChild(el("th", null, c[0])));
  t.appendChild(hr);
  rows.forEach(r => { const tr = el("tr");
    cols.forEach(c => tr.appendChild(el("td", null, typeof c[1] === "function" ? c[1](r) : r[c[1]])));
    t.appendChild(tr); });
  box.appendChild(t);
}
function etParts(d) {
  const p = new Intl.DateTimeFormat("en-US", {timeZone:"America/New_York", weekday:"short",
    hour:"2-digit", minute:"2-digit", hour12:false}).formatToParts(d);
  const g = t => p.find(x => x.type === t).value;
  return {wd:g("weekday"), mins:(Number(g("hour")) % 24) * 60 + Number(g("minute"))};
}
const marketOpen = d => { const p = etParts(d);
  return ["Mon","Tue","Wed","Thu","Fri"].includes(p.wd) && p.mins >= 570 && p.mins < 960; };
const ageMin = () => Math.max(0, (Date.now() - new Date((S.broker && S.broker.as_of) || S.as_of)) / MIN);
const ago = m => m < 1 ? "just now" : m < 90 ? Math.round(m) + " min ago"
  : (m / 60).toFixed(1) + " h ago";
const etTime = ts => !ts ? "" : new Date(ts).toLocaleTimeString("en-US", {timeZone:"America/New_York",
  hour:"2-digit", minute:"2-digit", second:"2-digit"});
function freshness() {
  const m = ageMin(), open = marketOpen(new Date()), b = $("banner"), f = $("fresh");
  const L = S.link || {}, lm = L.ts ? (Date.now() - new Date(L.ts)) / MIN : null;
  let kind = "ok", text;
  if (S.stop_file) { kind = "bad"; text = "MANUAL STOP is set. The next guard run flattens risk and blocks new entries."; }
  else if (S.attention && S.attention.detail) { kind = "warn"; text = "ACTION REQUIRED: " + S.attention.detail; }
  else if (!open) { kind = "warn"; text = "Market is closed (ET). The account was last read " + ago(m) + "."; }
  else if (L.ok === false) { kind = "bad"; text = "moomoo link DOWN" +
    (L.last_ok ? " since " + ago((Date.now() - new Date(L.last_ok)) / MIN) : "") +
    (L.error ? " (" + L.error + ")" : "") + ": the agents cannot read the account. Re-authorize the moomoo connector."; }
  else if (m > 30) { kind = "bad"; text = "ACCOUNT READ IS " + Math.round(m) + " MIN OLD" +
    ": cash and positions are the broker's last read, trades made since are not in it. Refresh after the next agent run."; }
  else if (m > 15) { kind = "warn"; text = "Account read " + ago(m) + ". Marks are live; the broker line is not."; }
  else { text = "Live: account read " + ago(m) + ", marks from Finnhub."; }
  b.className = "banner " + kind; b.textContent = text;
  f.className = "pill " + kind; f.textContent = S.stop_file ? "STOP" : !open ? "closed" : m > 30 ? "stale" : "fresh";
  const lp = $("link");
  if (!lm) { lp.className = "pill warn"; lp.textContent = "moomoo: unknown"; }
  else if (L.ok === false) { lp.className = "pill bad"; lp.textContent = "moomoo DOWN"; }
  else { lp.className = "pill " + (lm <= 75 ? "ok" : "warn"); lp.textContent = "moomoo ok " + ago(lm); }
}
function header() {
  const mode = S.mode || "normal";
  $("profile").textContent = (S.profile || "active") + " profile | start " + money(S.start_equity);
  const m = $("mode"); m.textContent = mode; m.className = "pill " + (mode === "normal" ? "ok" : mode === "soft" ? "warn" : "bad");
  $("asof").textContent = new Date(S.as_of).toLocaleString("en-US", {timeZone:"America/New_York",
    month:"short", day:"numeric", hour:"numeric", minute:"2-digit"}) + " ET";
}
function approvals() {
  const box = $("approvals"), h = S.held || {}, ap = (S.approvals || {}).symbols || [], rows = [];
  const add = (kind, t) => rows.push({kind, ...t});
  (h.orders || []).forEach(t => add("entry", t));
  (h.exits || []).forEach(t => add("exit", t));
  (h.kills || []).forEach(t => add("kill", t));
  box.innerHTML = "";
  if (!rows.length) {
    box.appendChild(el("p", "muted", (ap.length ? "Nothing waiting. Approved for today: " + ap.join(", ") + "."
      : "Nothing waiting, and no symbol is approved for today.")));
    return;
  }
  table(box, [["What", "kind"], ["Symbol", "symbol"],
    ["Side", r => r.kind === "kill" ? "flatten" : (r.side || "")],
    ["Qty", "qty"], ["Price", r => r.limit || r.limit_price || r.price || r.ref || ""],
    ["Why", r => r.reason || r.held || ""], ["Ticket", "ticket_id"]], rows);
  const p = el("p", "muted", "Approve by putting these symbols in state/approvals.json for " +
    ((S.approvals || {}).day || "today") + "; nothing is placed until then.");
  p.style.margin = "8px 0 0"; box.appendChild(p);
}
function tiles() {
  const box = $("tiles"); box.innerHTML = "";
  const catRisk = (S.positions || []).filter(p => p.sleeve === "catalyst")
    .reduce((a, p) => a + (Number(p.at_risk) || 0), 0);
  const lim = S.limits || {};
  const add = (k, v, sub, c) => { const t = el("div", "tile"); t.appendChild(el("div", "k", k));
    t.appendChild(el("div", "v " + (c || ""), v)); if (sub) t.appendChild(el("div", "s", sub)); box.appendChild(t); };
  const br = S.broker || {};
  add("Equity", money2(S.equity), br.equity && Math.abs(br.equity - S.equity) > 25
      ? "desk " + money(S.equity) + " vs broker " + money(br.equity) : "broker total assets",
      br.equity && Math.abs(br.equity - S.equity) > 25 ? "warn" : "");
  add("Cash", money(S.cash), (br.short_mv ? "short " + money(-br.short_mv) + " | " : "") +
      "broker cash " + money(br.cash == null ? S.cash : br.cash));
  add("Account read", ago(ageMin()),
      (S.broker && S.broker.source ? S.broker.source + " · " : "") + "cash, positions and orders come from here");
  add("Contest return", signed(S.contest_return), "since start", cls(S.contest_return));
  add("Today P&L", signed(S.day_pnl), (S.day_pnl_usd == null ? "" : sgn(S.day_pnl_usd) + " vs " +
      money(S.day_base) + " · ") + "soft " + pct(lim.daily_soft_stop ?? -0.02, 1) +
      " | kill " + pct(lim.daily_kill ?? -0.03, 1), cls(S.day_pnl));
  add("Drawdown", pct(S.drawdown || 0), "kill at " + pct(lim.drawdown_kill ?? -0.06, 1), cls(S.drawdown));
  add("Peak equity", money(S.peak_equity), "manual stop: " + (S.stop_file ? "SET" : "no"));
  add("Catalyst at risk", money(catRisk), "to stops, open trades",
      catRisk > 200 ? "warn" : "");
  const ts = S.trade_stats || {};
  add("Trades", (ts.closed || 0) + " closed",
      ts.closed ? "win " + Math.round((ts.win_rate || 0) * 100) + "% | PF " +
        (ts.profit_factor == null ? "n/a" : ts.profit_factor) : "none yet",
      ts.realized > 0 ? "ok" : ts.realized < 0 ? "bad" : "");
}
function curve() {
  const box = $("curve"), rows = S.equity_curve || [];
  box.innerHTML = "";
  if (rows.length < 2) { box.appendChild(el("p", "muted", "Not enough data yet.")); return; }
  const W = 720, H = 220, P = 10;
  const vals = rows.map(r => Number(r.equity)).concat([Number(S.start_equity)]);
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (hi <= lo) hi = lo + 1;
  const x = i => P + i * (W - 2*P) / (rows.length - 1);
  const y = v => H - P - (v - lo) / (hi - lo) * (H - 2*P);
  const pts = rows.map((r, i) => x(i).toFixed(1) + "," + y(Number(r.equity)).toFixed(1)).join(" ");
  const sy = y(Number(S.start_equity)).toFixed(1);
  box.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" role="img" aria-label="Equity curve">' +
    '<line x1="' + P + '" x2="' + (W-P) + '" y1="' + sy + '" y2="' + sy + '" stroke="var(--muted)" stroke-dasharray="4 4"/>' +
    '<polyline fill="none" stroke="var(--accent)" stroke-width="2" points="' + pts + '"/>' +
    '<text x="' + P + '" y="' + (H-1) + '" font-size="11" fill="var(--muted)">' + esc(rows[0].day) + '</text>' +
    '<text x="' + (W-P) + '" y="' + (H-1) + '" font-size="11" text-anchor="end" fill="var(--muted)">' +
    esc(rows[rows.length-1].day) + '</text></svg>';
}
function watchView() {
  const w = S.watchlist || {}, rows = w.rows || [], b = w.benchmark || {}, sub = $("wsub");
  sub.textContent = w.error ? "watchlist unavailable: " + w.error :
    (w.shown || 0) + " of " + (w.total || 0) + " names · levels from the " + (w.basis || "last") + " close · " +
    (b.symbol || "SPY") + " " + (b.vs200 == null ? "n/a" : num(b.vs200, 1) + "%") + " vs its 200-day" +
    (b.above200 ? " (dip entries allowed)" : b.above200 === false ? " (dip entries paused)" : "") +
    ((w.events || []).length ? " · ahead: " + w.events.map(e => e.date.slice(5) + " " + e.event).join(" | ") : "") +
    (S.owner_override ? " · owner override staged for " + S.owner_override.idea_id + " (one scoring run)" : "");
  const tone = {armed: "ok", near: "warn", held: "ok", event: "warn", blocked: "", news: "", watch: ""};
  const px = v => Number(v).toFixed(2);
  grid($("watch"), [["Symbol", "symbol"],
    ["Theme / sleeve", r => twoLines(r.theme || r.sleeve || "",
                                     [r.theme ? r.sleeve : "", r.playbook].filter(Boolean).join(" · "))],
    ["Day / last", r => pair(r.day_pct == null ? null : el("span", "num " + cls(r.day_pct), num(r.day_pct, 2) + "%"),
                             r.price == null ? null : px(r.price))],
    ["RSI2 / 200d", r => pair(r.rsi2 == null ? null : String(r.rsi2),
                              r.vs200 == null ? null : el("span", "num " + cls(r.vs200), num(r.vs200, 1) + "%"))],
    ["Status", r => el("span", "pill " + (tone[r.status] || ""), r.status)]], rows,
    r => [["Setup", r.setup || "—"], ["Trigger", r.trigger || "—"], ["Theme", r.theme_watch || "—"],
          ["Data", (r.last ? "last bar " + r.last : "no bars") +
           (r.atr_pct == null ? "" : " · ATR " + r.atr_pct + "% of price") + (r.held ? " · in the book" : "")]],
    "trades");
}
function agents() {
  const box = $("agents"); box.innerHTML = "";
  const roles = [["orchestrator", "Orchestrator"], ["strategist", "Strategist"],
    ["risk-officer", "Risk officer"], ["executor", "Executor"]];
  roles.forEach(([key, label]) => {
    const a = (S.agents || {})[key], card = el("div", "agent");
    const row = el("div", "row"), dot = el("span", "dot warn");
    if (a) { const mins = (Date.now() - new Date(a.ts)) / MIN;
      dot.className = "dot " + (mins <= 45 ? "ok" : "warn"); }
    row.appendChild(dot); row.appendChild(el("span", null, label)); card.appendChild(row);
    card.appendChild(el("div", "what", a ? (a.what || "ran") + " | " + ago((Date.now() - new Date(a.ts)) / MIN)
      : "no run yet"));
    box.appendChild(card);
  });
}
function positions() {
  const rows = S.positions || [], sm = S.positions_summary || {};
  const work = (S.orders_today || []).filter(o => ["submitted", "working", "queued", "partial_filled"]
    .includes(String(o.status || "").toLowerCase()));
  const working = work.length ? " · working: " + work.map(o => o.symbol + " " + o.qty + " @ " + money2(o.limit)).join(", ") : "";
  const base = !rows.length ? (work.length ? "No open positions yet" : "Flat: all cash, nothing open.")
    : rows.length + " open · value " + money2(sm.value || 0) + " (" + pct(sm.weight || 0, 1) + " of equity)" +
      " · today " + sgn(sm.day_pnl || 0) + " · open P&L " + sgn(sm.unrealized || 0) +
      (sm.unrealized_pct == null ? "" : " (" + num(sm.unrealized_pct, 2) + "%)") +
      " · cash " + money2(S.cash);
  $("psum").textContent = base + working;
  grid($("positions"), [["Symbol", r => twoLines(r.symbol, r.sleeve || "")], ["Qty", "qty"],
    ["Avg cost", r => r.entry == null ? "\u2014" : money2(r.entry)],
    ["Last", r => r.price == null ? "" : money2(r.price)],
    ["Day", r => pair(r.day_pct == null ? null : el("span", "num " + cls(r.day_pct), num(r.day_pct, 2) + "%"),
                      r.day_pnl == null ? null : el("span", "num " + cls(r.day_pnl), sgn(r.day_pnl)))],
    ["Value", r => money2(r.value)],
    ["Weight", r => r.weight == null ? "" : pct(r.weight, 1)],
    ["Open P&L", r => pair(r.unrealized == null ? null : el("span", "num " + cls(r.unrealized), sgn(r.unrealized)),
                           r.unrealized_pct == null ? null : el("span", "num " + cls(r.unrealized_pct),
                                                                  num(r.unrealized_pct, 2) + "%"))],
    ["Stop / target", r => [r.stop != null ? money2(r.stop) : "", r.target != null ? money2(r.target) : ""]
      .filter(Boolean).join(" / ") || "\u2014"]], rows,
    r => [["Why entered", r.entry_reason || r.reason || "not recorded"],
          ["Opened", ((r.entry_date || "") + " " + (r.entry_at || "")).trim() + " ET"],
          ["Playbook / score", [r.playbook, r.score != null ? "score " + r.score : ""].filter(Boolean).join(" · ") || "\u2014"],
          ["Plan", [r.stop != null ? "stop " + money2(r.stop) : "", r.target != null ? "target " + money2(r.target) : "",
                    r.horizon ? r.horizon : ""].filter(Boolean).join(" · ") || "\u2014"]]);
}
function twoLines(a, b, cls2) {
  const d = el("div"), l1 = el("div"), l2 = el("div", cls2 || "muted");
  if (a && a.nodeType) l1.appendChild(a); else l1.textContent = a == null ? "" : a;
  if (b && b.nodeType) l2.appendChild(b); else l2.textContent = b == null ? "" : b;
  d.appendChild(l1); if (b != null && b !== "") d.appendChild(l2);
  return d;
}
function tradeHistory() {
  const st = S.trade_stats || {}, rows = S.trades || [];
  $("tstats").textContent = !rows.length ? "" :
    rows.length + " closed · win " + Math.round((st.win_rate || 0) * 100) + "% · avg win " +
    (st.avg_win == null ? "n/a" : money2(st.avg_win)) + " · avg loss " +
    (st.avg_loss == null ? "n/a" : money2(st.avg_loss)) + " · profit factor " +
    (st.profit_factor == null ? "n/a" : st.profit_factor) + " · realized " + money2(st.realized || 0);
  grid($("trades"), [["Symbol", "symbol"], ["Side", r => twoLines(r.side, r.sleeve || "")], ["Qty", "qty"],
    ["Entry", r => twoLines((r.entry_day || "").slice(5) + " " + (r.entry_at || ""), money2(r.entry))],
    ["Exit", r => twoLines((r.exit_day || "").slice(5) + " " + (r.exit_at || ""), money2(r.exit))],
    ["P&L", r => twoLines(el("span", "num " + cls(r.pnl), num(r.pnl, 2)), num(r.ret_pct, 2) + "%",
                        "num " + cls(r.pnl))]],
    rows, r => [["Entered", (r.entry_day || "") + " " + (r.entry_at || "") + " ET · " + r.side + " " + r.qty +
                 " @ " + money2(r.entry) + " (" + (r.sleeve || "core") + ")"],
                ["Why entered", r.entry_reason || "not recorded"],
                ["Playbook / score", [r.playbook, r.score != null ? "score " + r.score : ""].filter(Boolean).join(" · ") || "—"],
                ["Exited", (r.exit_day || "") + " " + (r.exit_at || "") + " ET @ " + money2(r.exit)],
                ["Held", r.hold || "n/a"],
                ["Why exited", r.exit_reason || "not recorded"],
                ["Result", r.outcome + " · " + num(r.pnl, 2) + " (" + num(r.ret_pct, 2) + "%) in " + (r.hold || "n/a")],
                ["Tickets", [r.entry_ticket, r.exit_ticket].filter(Boolean).join(" -> ") || "—"],
                ["Idea", r.entry_id || "—"]], "trades");
  const pb = S.playbook_stats || [];
  if (!pb.length) { $("pbstats").style.display = "none"; } else {
    $("pbstats").style.display = "";
    grid($("pbstats"), [["Playbook", r => el("span", "pb", r.playbook)], ["Trades", "closed"],
      ["Win %", r => Math.round((r.win_rate || 0) * 100) + "%"],
      ["Avg win / loss", r => twoLines(r.avg_win == null ? "n/a" : money2(r.avg_win),
                                      r.avg_loss == null ? "n/a" : money2(r.avg_loss))],
      ["PF", r => r.profit_factor == null ? "n/a" : r.profit_factor],
      ["Realized", r => el("span", "num " + cls(r.realized), money2(r.realized || 0))]], pb, null, "trades");
  }
}
function ideas() {
  const box = $("ideas"); box.innerHTML = "";
  const rows = S.ideas_today || [];
  if (!rows.length) { box.appendChild(el("p", "muted", "No ideas scored today.")); return; }
  rows.forEach(r => {
    const wrap = el("div", "note");
    const head = el("div", "row");
    head.appendChild(el("strong", null, (r.symbol || "?") + " " + (r.side || "")));
    head.appendChild(el("span", "muted", " score " + (r.score ?? "?")));
    const bar = el("div", "score"); const fill = el("i");
    fill.style.width = Math.max(0, Math.min(100, Number(r.score) || 0)) + "%";
    bar.appendChild(fill); bar.appendChild(el("b"));
    head.appendChild(bar);
    wrap.appendChild(head);
    wrap.appendChild(el("div", "what", r.decision || ""));
    box.appendChild(wrap);
  });
}
function notes() {
  const box = $("notes"); box.innerHTML = "";
  const rows = S.notes_today || [];
  if (!rows.length) { box.appendChild(el("p", "muted", "No notes today.")); return; }
  rows.slice().reverse().forEach(r => {
    const wrap = el("div", "note");
    wrap.appendChild(el("strong", null, r.role || "desk"));
    const text = [r.thesis, r.invalidation, r.verdict, r.why].filter(Boolean).join(" | ");
    wrap.appendChild(el("div", "what", text || r.note || ""));
    box.appendChild(wrap);
  });
}
function tape() {
  const status = r => {
    const st = r.status || r.decision || r.reason || "";
    // A refused ticket is the one that needs the why; approval and fills speak for themselves.
    return r.note && ["blocked", "replaced", "skipped", "rejected"].includes(String(r.status || "").toLowerCase())
      ? st + " \u2014 " + r.note : st;
  };
  table($("orders"), [["Time (ET)", r => etTime(r.ts)],
    ["Side", "side"], ["Symbol", "symbol"], ["Qty", "qty"],
    ["Price", r => r.limit == null ? "" : money2(r.limit)], ["Status / note", status]],
    S.orders_today);
  table($("fills"), [["Time (ET)", r => etTime(r.ts)],
    ["Side", "side"], ["Symbol", "symbol"], ["Qty", "qty"],
    ["Price", r => r.price == null ? "" : money2(r.price)], ["Ticket", r => r.ticket_id || r.order_id || ""]],
    S.fills_today);
}
function render() { header(); freshness(); approvals(); tiles(); curve(); watchView(); agents(); positions(); tradeHistory(); ideas(); notes(); tape(); }
let next = Date.now() + REFRESH_MIN * MIN;
function tick() { const left = Math.max(0, next - Date.now());
  $("countdown").textContent = "auto refresh in " + Math.ceil(left / MIN) + " min";
  if (left <= 0) { next = Date.now() + REFRESH_MIN * MIN; if (location.protocol.startsWith("http")) location.reload(); } }
$("refresh").onclick = async () => {
  if (location.protocol.startsWith("http")) {
    try { const r = await fetch("status.json?ts=" + Date.now(), {cache:"no-store"});
      if (r.ok) { S = await r.json(); next = Date.now() + REFRESH_MIN * MIN; render(); return; } } catch (e) {}
  }
  location.reload();
};
const saved = localStorage.getItem("ballast-theme") || "auto";
if (saved !== "auto") document.documentElement.dataset.theme = saved;
$("theme").onclick = () => {
  const cur = document.documentElement.dataset.theme || "auto";
  const nxt = cur === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = nxt; localStorage.setItem("ballast-theme", nxt);
};
render(); setInterval(tick, 1000); tick();
setTimeout(() => { if (location.protocol.startsWith("http")) location.reload(); }, REFRESH_MIN * MIN);
</script></body></html>
"""


def write_dashboard(status: dict | None = None) -> Path | None:
    """Self-contained reports/dashboard.html with the data inlined (works from a file, a Qoder artifact or
    GitHub Pages). When served over HTTP, Refresh now and the 15-minute timer fetch a newer status.json.
    Pass `status` to inline a payload built elsewhere (scripts/dash_server.py with live quotes)."""
    if status is None:
        p = OUT / "status.json"
        if not p.exists():
            return None
        status = json.loads(p.read_text())
    data = json.dumps(status, default=str).replace("<", "\\u003c")
    out = OUT / "dashboard.html"
    out.write_text(_DASHBOARD.replace("/*DATA*/", data))
    return out
