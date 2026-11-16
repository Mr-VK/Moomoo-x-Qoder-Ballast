"""Reports: daily markdown, a self-contained HTML dashboard, and JSON summaries (for the deck and the judges)."""
from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

from . import metrics, store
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
    start = float(cfg.account.start_equity)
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
          f"- Risk mode at close: {last['mode']}; money at risk (outside SGOV): {_pct(last['gross_risk'], 1)}",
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
    for s, q in (store.read("snapshot.json", {}) or {}).items():
        v = q.get("last") if isinstance(q, dict) else q
        if v:
            px[store.clean_symbol(s)] = float(v)
    eq = L.equity_of(acct, px)
    start = float(cfg.account.start_equity)
    eq_rows = store.read_log("equity")
    prev = [r for r in eq_rows if r.get("day") < today]
    day_start = float(prev[-1]["equity"]) if prev else start
    state = store.read("state.json", {}) or {}
    book = store.read("catalyst_book.json", {}) or {}
    mr = (state.get("mr") or {})
    positions = []
    for s, q in sorted(acct["positions"].items()):
        p = px.get(s, 0.0)
        mult = 100 if store.is_option(s) else 1
        b = book.get(s)
        row = {"symbol": s, "qty": q, "price": round(p, 4), "value": round(q * p * mult, 2),
               "weight": round(q * p * mult / eq, 4) if eq else None,
               "sleeve": "catalyst" if b else (mr.get(s, {}).get("sleeve") or ("ballast" if s == cfg.universe.ballast else "core"))}
        if b:
            row.update({"entry": round(b["entry"], 4), "stop": b["stop"], "target": b["target"],
                        "horizon": b.get("horizon"), "unrealized": round((p - b["entry"]) * b["qty"] * mult, 2),
                        "reason": b.get("reason")})
        elif s in mr:
            ep = mr[s].get("entry_price")
            row.update({"entry": ep, "entry_date": mr[s].get("entry_date"),
                        "unrealized": round((p - ep) * q, 2) if ep else None})
        positions.append(row)
    todays = lambda j: [r for r in store.read_log(j) if r.get("day") == today]
    notes = store.read_log("notes")
    agents = {}
    for j in ("notes", "decisions", "orders", "fills", "risk", "ideas", "equity"):
        for r in store.read_log(j):
            role = r.get("role") or {"decisions": "strategist", "orders": "risk-officer", "fills": "executor",
                                     "risk": "guardian", "ideas": "strategist", "equity": "reporter"}.get(j)
            if role and r.get("ts") and r["ts"] > agents.get(role, {}).get("ts", ""):
                agents[role] = {"ts": r["ts"], "what": (r.get("thesis") or r.get("verdict") or r.get("decision")
                                                        or r.get("status") or r.get("note") or j)}
    status = {
        "as_of": now.isoformat(timespec="seconds"), "profile": cfg.get("profile_name", "active"),
        "equity": round(eq, 2), "cash": round(acct["cash"], 2), "start_equity": start,
        "contest_return": round(eq / start - 1, 5), "day_pnl": round(eq / day_start - 1, 5),
        "mode": state.get("mode_today", "normal"), "peak_equity": state.get("peak_equity"),
        "drawdown": round(eq / float(state.get("peak_equity") or eq) - 1, 5),
        "stop_file": store.stop_requested(), "positions": positions,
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
    return p
