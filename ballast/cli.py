"""Command line: `python -m ballast <command>`. Every command prints JSON so agents can read the result."""
from __future__ import annotations

import argparse
import json
import sys

import pandas as pd

from . import config, data, live, report, store
from .config import symbols


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, default=str))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ballast")
    ap.add_argument("--config", default=None)
    ap.add_argument("--data", default="data/bars", help="folder of daily bars (CSV or MCP JSON per symbol)")
    ap.add_argument("--day", default=None, help="session date YYYY-MM-DD (default: today in New York)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("symbols", help="list the symbols the Strategist must fetch")
    sub.add_parser("check-data", help="report which symbols are present and how fresh")
    sub.add_parser("plan", help="Strategist: target weights + order tickets")
    sub.add_parser("risk-check", help="Risk Officer: approve or reject tickets")
    sub.add_parser("guard", help="Risk Officer: hourly loss check, kill tickets if needed")
    sub.add_parser("record-fills", help="Executor: journal state/fills.json")
    sub.add_parser("eod", help="Orchestrator: equity point, daily report, dashboard")
    sub.add_parser("dashboard", help="Orchestrator: rebuild reports/dashboard.html from reports/status.json")
    sub.add_parser("status", help="risk state and latest plan")
    sub.add_parser("session-info", help="is today a trading session, and when is the plan time (ET)")
    sub.add_parser("stop", help="manual kill switch on")
    sub.add_parser("resume", help="manual kill switch off")
    bt = sub.add_parser("backtest", help="daily backtest on the bars folder")
    bt.add_argument("--start")
    bt.add_argument("--end")
    bt.add_argument("--synthetic", action="store_true", help="plumbing test on random data (results mean nothing)")
    ga = sub.add_parser("gate", help="PLAN section 5 gate: backtest the config and check the criteria")
    ga.add_argument("--start", default=None, help="default: 10 years before the last bar")
    ga.add_argument("--end")
    ga.add_argument("--fill-lag", type=int, default=0)
    fe = sub.add_parser("fetch", help="download daily history with yfinance (needs network + yfinance)")
    fe.add_argument("--years", type=int, default=10)
    fe.add_argument("--symbols", nargs="*", help="only these (e.g. catalyst idea tickers)")
    sub.add_parser("ideas", help="Strategist/Risk: score + size state/ideas.json -> catalyst tickets")
    wl = sub.add_parser("watchlist", help="rebuild state/watchlist.json (what the desk is watching today)")
    wl.add_argument("--limit", type=int, default=24)
    ps = sub.add_parser("put-scan", help="rebuild state/put_candidates.json (failed rallies and breakdowns)")
    ps.add_argument("--limit", type=int, default=12)
    ov = sub.add_parser("override", help="Owner: approve a 55-69 idea for today, or --clear")
    ov.add_argument("--idea-id", default="", help="the idea id, or a ticker (NVDA) to cover one idea on that symbol")
    ov.add_argument("--note", default="")
    ov.add_argument("--clear", action="store_true")
    tp = sub.add_parser("book-set-tp", help="Executor: remember the resting take-profit order of a catalyst trade")
    tp.add_argument("symbol")
    tp.add_argument("order_id")
    sub.add_parser("snapshot", help="Strategist: today's partial bars via yfinance -> state/snapshot.json")
    ba = sub.add_parser("bind-account", help="Owner: bind the paper account (archives and resets on switch)")
    ba.add_argument("--account-id", required=True)
    ba.add_argument("--market", type=int, default=100)
    ba.add_argument("--account-type", type=int, default=1)
    ba.add_argument("--title", default="")
    ba.add_argument("--equity", type=float)
    ba.add_argument("--cash", type=float)
    ba.add_argument("--start-equity", type=float)
    ba.add_argument("--contest", action="store_true")
    ba.add_argument("--reset", action="store_true")
    ba.add_argument("--source", default="owner")
    ia = sub.add_parser("ingest-account", help="Executor: raw MCP cash/positions -> state/account.json")
    ia.add_argument("--cash", required=True, help="raw MCP cash payload JSON file")
    ia.add_argument("--positions", help="raw MCP position payload JSON file")
    ia.add_argument("--snapshot", help="optional raw MCP quote snapshot JSON file")
    isp = sub.add_parser("ingest-snapshot", help="Strategist: raw MCP quote snapshot -> state/snapshot.json")
    isp.add_argument("--raw", required=True)
    ib = sub.add_parser("ingest-bars", help="Strategist: raw MCP kline payload -> one symbol CSV")
    ib.add_argument("--symbol", required=True)
    ib.add_argument("--raw", required=True)
    ib.add_argument("--folder", default=None)
    ic = sub.add_parser("ingest-calendar", help="Strategist: raw MCP trading-days payload -> state/calendar.json")
    ic.add_argument("--raw", required=True)
    ac = sub.add_parser("account-check", help="verify the binding and latest account snapshot")
    ac.add_argument("--require-contest", action="store_true")
    lk = sub.add_parser("link-check", help="record whether the moomoo MCP link answered (dashboard pill)")
    lk.add_argument("--fail", action="store_true", help="the last call failed")
    lk.add_argument("--tool", default="", help="the MCP tool that was called")
    lk.add_argument("--error", default="", help="the error text")
    lk.add_argument("--note", default="", help="free-text context")
    sub.add_parser("account", help="show the binding, contest start and latest account snapshot")
    sb = sub.add_parser("seed-bars", help="install the shipped recent-bar seed into data/bars")
    sb.add_argument("--target", default=None)
    sb.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)

    cfg = config.load(a.config)
    day = pd.Timestamp(a.day) if a.day else None

    if a.cmd == "symbols":
        _print(symbols(cfg))
    elif a.cmd == "check-data":
        bars = data.load_all(a.data, symbols(cfg))
        _print({"present": {s: {"rows": len(df), "last": str(df.index[-1].date())} for s, df in bars.items()},
                "missing": [s for s in symbols(cfg) if s not in bars]})
    elif a.cmd == "plan":
        _print(live.plan(cfg, a.data, day))
    elif a.cmd == "risk-check":
        _print(live.risk_check(cfg, a.data, day))
    elif a.cmd == "guard":
        _print(live.guard(cfg, a.data, day))
    elif a.cmd == "record-fills":
        _print(live.record_fills(cfg))
    elif a.cmd == "eod":
        _print(live.eod(cfg, a.data, day))
    elif a.cmd == "dashboard":
        p = report.write_dashboard()
        _print({"dashboard": str(p) if p else None,
                "hint": None if p else "reports/status.json does not exist yet; run plan, guard or eod first"})
    elif a.cmd == "status":
        _print({"state": store.read("state.json"), "plan": store.read("plan.json"), "stop": store.stop_requested()})
    elif a.cmd == "session-info":
        d = (day or live.today_et()).normalize()
        e = cfg.execution
        ds = str(d.date())
        cal = store.read("calendar.json", {}) or {}
        info = cal.get(ds)
        if info:
            ctype = str(info.get("type") or "").upper()
            is_session = ctype not in ("", "CLOSED", "NONE", "HOLIDAY")
            half = ctype.startswith("HALF")
        else:
            is_session = d.weekday() < 5 and ds not in set(e.holidays)
            half = ds in set(e.half_days)
        import datetime as _dt
        now = _dt.datetime.now(live.ET)
        close = "13:00" if half else "16:00"
        open_now = (is_session and ds == str(now.date())
                    and "09:30" <= now.strftime("%H:%M") < close)
        _print({"day": ds, "is_session": is_session, "half_day": half, "close_et": close,
                "plan_time_et": e.half_day_plan_time_et if half else e.plan_time_et,
                "now_et": now.strftime("%Y-%m-%d %H:%M"), "market_open_now": open_now,
                "calendar": info})
    elif a.cmd == "stop":
        store.write("STOP", {"on": True})
        store.log("risk", {"day": str(live.today_et().date()), "mode": "kill_day", "notes": ["manual STOP"]})
        _print({"stop": True})
    elif a.cmd == "resume":
        store.path("STOP").unlink(missing_ok=True)
        _print({"stop": False})
    elif a.cmd == "bind-account":
        _print(live.bind_account(cfg, a.account_id, a.market, a.account_type, a.title, a.equity, a.cash,
                                 a.start_equity, a.contest, a.reset, a.source))
    elif a.cmd == "ingest-account":
        _print(live.ingest_account(cfg, a.cash, a.positions, a.snapshot))
    elif a.cmd == "ingest-snapshot":
        _print(live.ingest_snapshot(a.raw))
    elif a.cmd == "ingest-bars":
        _print(live.ingest_bars(a.folder or a.data, a.symbol, a.raw))
    elif a.cmd == "ingest-calendar":
        _print(live.ingest_calendar(a.raw))
    elif a.cmd == "account-check":
        res = live.account_check(cfg, a.require_contest)
        _print(res)
        if not res["ok"]:
            return 1
    elif a.cmd == "link-check":
        _print(live.link_check(not a.fail, a.tool, a.error, a.note))
    elif a.cmd == "account":
        try:
            acct = store.account()
        except FileNotFoundError as exc:
            _print({"ok": False, "error": str(exc), "binding": store.binding()})
            return 1
        _print({"binding": store.binding(), "contest": store.contest_snapshot(), "account": acct})
    elif a.cmd == "seed-bars":
        _print(live.seed_bars(a.target or a.data, a.force))
    elif a.cmd == "backtest":
        from . import backtest, synthetic
        prox = (cfg.get("backtest") or {}).get("proxies") or {}
        bars = synthetic.make(symbols(cfg)) if a.synthetic else data.load_all(a.data, symbols(cfg) + list(prox.values()))
        if not a.synthetic:
            for tgt, prx in prox.items():
                bars = data.splice(bars, tgt, prx)
        if cfg.universe.benchmark not in bars:
            print(f"no data for {cfg.universe.benchmark} in {a.data}", file=sys.stderr)
            return 2
        res = backtest.run(cfg, bars, a.start, a.end)
        paths = report.write_backtest(res)
        _print({k: res[k] for k in ("summary", "first_half", "second_half", "benchmark_summary",
                                    "contest_windows", "benchmark_windows", "avg_gross_risk", "orders")}
               | {"reports": [str(p) for p in paths], "synthetic": a.synthetic})
    elif a.cmd == "gate":
        from . import gate
        bars = data.load_all(a.data, symbols(cfg) + list((cfg.get("backtest") or {}).get("proxies", {}).values()))
        for tgt, prx in ((cfg.get("backtest") or {}).get("proxies") or {}).items():
            bars = data.splice(bars, tgt, prx)
        last = bars[cfg.universe.benchmark].index[-1]
        start = a.start or str((last - pd.DateOffset(years=10)).date())
        g = gate.evaluate(cfg, bars, start, a.end, a.fill_lag)
        res, rows = g.pop("_res"), g.pop("_contests")
        from pathlib import Path
        out = Path("reports/backtest"); out.mkdir(parents=True, exist_ok=True)
        tag = Path(a.config).stem if a.config else "contest"
        rows.to_csv(out / f"contests_{tag}.csv", index=False)
        res["curve"].to_csv(out / f"equity_{tag}.csv")
        (out / f"gate_{tag}.json").write_text(json.dumps(g, indent=2, default=str))
        _print(g)
    elif a.cmd == "fetch":
        prox = list(((cfg.get("backtest") or {}).get("proxies") or {}).values())
        want = [x.upper() for x in a.symbols] if a.symbols else symbols(cfg) + prox
        got = data.fetch_yfinance(want, a.data, a.years)
        _print({"fetched": len(got), "missing": [s for s in want if s not in got]})
    elif a.cmd == "ideas":
        _print(live.ideas(cfg, a.data, day))
    elif a.cmd == "watchlist":
        from . import watchlist
        doc = watchlist.build(cfg, day, a.data, limit=a.limit)
        store.write("watchlist.json", doc)
        _print({"day": doc["day"], "basis": doc.get("basis"), "benchmark": doc.get("benchmark"),
                "events": doc.get("events"), "shown": doc.get("shown"), "total": doc.get("total"),
                "statuses": {k: sum(1 for r in doc.get("rows", []) if r["status"] == k) for k in
                             ("held", "news", "event", "armed", "near", "watch", "blocked")},
                "rows": [{k: r.get(k) for k in ("symbol", "rsi2", "vs200", "day_pct", "status", "trigger")}
                         for r in doc.get("rows", [])]})
    elif a.cmd == "put-scan":
        from . import putscan
        day = day or pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
        bars = live.load_bars(cfg, a.data, day)
        doc = putscan.scan(cfg, bars, day, a.limit)
        store.write("put_candidates.json", doc)
        _print(doc)
    elif a.cmd == "override":
        _print(live.set_override(day, a.idea_id, a.note, a.clear))
    elif a.cmd == "book-set-tp":
        _print(live.set_tp(a.symbol.upper(), a.order_id))
    elif a.cmd == "snapshot":
        today = day or pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
        snap = data.snapshot_yfinance(symbols(cfg), today)
        store.write("snapshot.json", {"_day": str(today.date()), **snap})
        _print({"day": str(today.date()), "symbols": len(snap), "missing": [s for s in symbols(cfg) if s not in snap]})
    if a.cmd in ("plan", "risk-check", "guard", "record-fills", "eod", "ideas", "book-set-tp", "status", "stop",
                 "resume", "link-check", "ingest-account"):
        try:
            report.write_status(cfg)               # reports/status.json for the monitoring dashboard
        except Exception as e:                     # never let monitoring break a trading step
            print(json.dumps({"status_json_error": str(e)}), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
