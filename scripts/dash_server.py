#!/usr/bin/env python3
"""Serve reports/dashboard.html on localhost with a Refresh now button that really refreshes.

Every request rebuilds reports/status.json from state/ (the desk's own writer), overlays live Finnhub
quotes for the held symbols, and recomputes equity and P&L. Nothing is written back with live prices, so
the desk's state stays MCP-authoritative.

  .venv/bin/python scripts/dash_server.py            # http://127.0.0.1:8766
  .venv/bin/python scripts/dash_server.py --port 9000 --no-live
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))          # run from anywhere: the package sits next to scripts/
ENV_FILE = Path.home() / "AlphaTrading" / ".env"
OUT = ROOT / "reports"
LIVE = OUT / "live"            # served copy; keeps the tracked reports/status.json untouched so pulls stay clean
_cache: dict[str, tuple[float, dict]] = {}


def finnhub_key() -> str | None:
    if os.environ.get("FINNHUB_API_KEY"):
        return os.environ["FINNHUB_API_KEY"]
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            key, _, val = line.partition("=")
            if key.strip() == "FINNHUB_API_KEY" and val.strip():
                return val.strip().strip("'\"")
    return None


def quote(sym: str, key: str) -> dict | None:
    hit = _cache.get(sym)
    if hit and time.time() - hit[0] < 10:
        return hit[1]
    url = "https://finnhub.io/api/v1/quote?" + urllib.parse.urlencode({"symbol": sym, "token": key})
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            q = json.loads(r.read() or b"{}")
    except Exception:
        return hit[1] if hit else None
    if not q.get("c"):
        return hit[1] if hit else None
    _cache[sym] = (time.time(), q)
    return q


def broker_marks(max_age_min: float = 0.0) -> tuple[float, dict[str, float]]:
    """The broker's own last price per symbol from the most recent account ingestion, with its timestamp.

    Finnhub used to be delayed on the free tier, so a delayed quote must never replace a fresher broker mark:
    on 17 Nov it showed CRM at the prior close and a $780 equity the account did not have. The reverse is
    just as wrong — an account read from three minutes ago is staler than a 24-second-old print, and holding
    the older number is what makes the page look frozen. Each symbol takes whichever print is newer.

    No hard expiry: the per-symbol newness test below already hands the page to a live print the moment one
    is genuinely newer, and an age cutoff threw the broker's marks away anyway. Twice on 25 Nov the page
    reverted to yesterday's closes an hour after the read and hid a -$2.3k day, because after-hours there is
    no fresher print to find. Pass max_age_min only to force the old behaviour for testing."""
    p = ROOT / "state" / "account.json"
    if not p.exists():
        return 0.0, {}
    a = json.loads(p.read_text())
    try:
        as_of = dt.datetime.fromisoformat(a["as_of"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return 0.0, {}
    if max_age_min and dt.datetime.now(dt.timezone.utc).timestamp() - as_of > max_age_min * 60:
        return 0.0, {}
    return as_of, {s: float(v) for s, v in (a.get("prices") or {}).items() if v}


def entry_prices() -> dict[str, tuple[float, str]]:
    """Average fill price per symbol from the journal, so progress is measured from the real entry."""
    out: dict[str, tuple[float, str]] = {}
    path = ROOT / "state" / "journal" / "fills.jsonl"
    if not path.exists():
        return out
    rows: dict[str, list[tuple[float, float, str]]] = {}
    for line in path.read_text().splitlines():
        try:
            f = json.loads(line)
        except ValueError:
            continue
        if str(f.get("side", "")).upper().startswith("B"):
            rows.setdefault(f["symbol"], []).append((float(f["qty"]), float(f["price"]), f.get("day", "")))
    for sym, lots in rows.items():
        q = sum(x[0] for x in lots)
        if q:
            out[sym] = (sum(x[0] * x[1] for x in lots) / q, min(x[2] for x in lots))
    return out


def build(live: bool) -> dict:
    from ballast import config, report, store
    from ballast.config import symbols
    cfg = config.load(str(ROOT / "config" / "active.yaml"))
    universe = set(symbols(cfg))
    report.OUT = LIVE
    p = report.write_status(cfg)
    st = json.loads(Path(p).read_text())
    if not live:
        return st
    key = finnhub_key()
    if not key:
        return st
    entries = entry_prices()
    equity = float(st["cash"]) + float(st.get("frozen_cash") or 0)
    # Today's baseline is the same cash marked at the same source: the logged equity came from broker
    # marks, so a flat book read as -0.60% against Finnhub's closes.
    day_base = equity
    midnight = dt.datetime.now(ZoneInfo("America/New_York")).replace(hour=0, minute=0, second=0, microsecond=0)
    marked = 0
    broker_as_of, marks = broker_marks()
    broker_marked = 0
    rows = st["positions"] + (st.get("watchlist") or {}).get("rows", [])[:12]
    closed_owner = st.get("owner_closed_since_broker", [])
    # One quote per symbol, fetched side by side: serially this took 10s a page load.
    wanted = list(dict.fromkeys([r["symbol"] for r in rows] + [c["symbol"] for c in closed_owner]))
    with ThreadPoolExecutor(max_workers=8) as pool:
        qs = dict(zip(wanted, pool.map(lambda s: quote(s, key), wanted)))
    for row in st["positions"]:
        mult = 100 if store.is_option(row["symbol"]) else 1
        q = qs.get(row["symbol"])
        broker = marks.get(row["symbol"])
        print_at = float((q or {}).get("t") or 0)             # when the quote's print actually happened
        if broker is not None and broker_as_of >= print_at:
            price, row["mark_source"] = broker, "broker"
            broker_marked += 1
        elif q:
            price, row["mark_source"] = float(q["c"]), "finnhub"
        else:
            equity += float(row.get("value") or 0)
            day_base += float(row.get("value") or 0)
            continue
        prev = float(q["pc"]) if q and q.get("pc") else 0.0
        row["price"] = round(price, 4)
        row["value"] = round(row["qty"] * price * mult, 2)
        if row.get("entry") is None and row["symbol"] in entries:
            row["entry"], row["entry_date"] = entries[row["symbol"]]
        # A position opened today has no overnight P&L: its day base is the fill, not yesterday's close.
        opened_today = row.get("entry_date") and str(row["entry_date"]) == dt.date.today().isoformat()
        # Before the session's first print the quote is yesterday's close: its move belongs to that
        # session, so the day column stays empty rather than repeating it under today's date.
        today_print = bool(q) and float(q.get("t") or 0) >= midnight.timestamp()
        base = float(row["entry"]) if opened_today and row.get("entry") else (prev or None)
        row["day_basis"] = "entry" if opened_today and row.get("entry") else "prev close"
        row["day_pct"] = round((price / base - 1) * 100, 2) if base and (today_print or opened_today) else None
        row["day_pnl"] = round((price - base) * row["qty"] * mult, 2) if base and (today_print or opened_today) else None
        if row["day_pct"] is None:
            row["day_basis"] = "no session yet"
        # The day baseline has to come from the same source as the mark, or a flat book reads as a loss.
        day_base += row["qty"] * (base if (base and (today_print or opened_today)) else price) * mult
        if row.get("entry"):
            row["unrealized"] = round((price - row["entry"]) * row["qty"] * mult, 2)
            row["unrealized_pct"] = round((price / row["entry"] - 1) * 100, 2)
        equity += row["value"]
        marked += 1
    # Owner hand-closes after the last broker read: the stale cash doesn't include the sale proceeds,
    # so add them back (confirmed exit fill, else a live-mark estimate flagged as pending).
    for c in closed_owner:
        qty = abs(float(c["qty"]))
        if c.get("exit") is not None:
            exit_px = float(c["exit"])
        else:
            q = qs.get(c["symbol"])
            exit_px = float(q["c"]) if q else 0.0
        equity += qty * exit_px
        # Keep the pending owner trade's P&L on the same live mark as equity (report.py used a stale snapshot).
        if c.get("exit") is None and exit_px:
            for t in st.get("trades", []):
                if t.get("sleeve") == "owner" and t["symbol"] == c["symbol"] and "pending" in (t.get("exit_reason") or ""):
                    sign = 1 if float(c["qty"]) > 0 else -1
                    entry = t.get("entry")
                    t["exit"] = round(exit_px, 4)
                    if entry:
                        t["pnl"] = round((exit_px - entry) * qty * sign, 2)
                        t["ret_pct"] = round((exit_px / entry - 1) * sign * 100, 2)
                        t["outcome"] = "win" if t["pnl"] > 0 else "loss" if t["pnl"] < 0 else "flat"
    # The sim engine's cash columns do not reconcile once a short is open, and the marked sum above has no
    # short leg in it at all, so the app's own total assets is the only figure the cap and the judges read.
    st["desk_marks_equity"] = round(equity, 2)
    if (st.get("broker") or {}).get("equity"):
        equity = float(st["broker"]["equity"])
    st["equity"] = round(equity, 2)
    st["trade_stats"] = report.tradebook.stats(st.get("trades", []))
    st["playbook_stats"] = report.tradebook.playbook_stats(st.get("trades", []))
    # Day P&L is the account's, not the open book's: yesterday's close equity to now, so realized gains the
    # owner banked by hand between agent runs still show (marking only open positions read -0.25% on a +8.4% day).
    today_iso = dt.datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    prev = [r for r in (st.get("equity_curve") or []) if str(r.get("day")) < today_iso]
    day_base = float(prev[-1]["equity"]) if prev else float(st["start_equity"])
    st["day_base"] = round(day_base, 2)
    st["day_pnl_usd"] = round(equity - day_base, 2)
    st["day_pnl"] = round(equity / day_base - 1, 6) if day_base else 0
    st["contest_return"] = round(equity / float(st["start_equity"]) - 1, 6)
    st["peak_equity"] = round(max(float(st.get("peak_equity") or 0), equity), 2)
    st["drawdown"] = round(equity / st["peak_equity"] - 1, 6) if st["peak_equity"] else 0
    for row in st["positions"]:
        row["weight"] = round(row["value"] / equity, 4) if equity else None
    held = st["positions"]
    value = sum(float(r.get("value") or 0) for r in held)
    cost = sum(float(r["entry"]) * float(r["qty"]) * (100 if store.is_option(r["symbol"]) else 1)
               for r in held if r.get("entry"))
    unreal = sum(float(r["unrealized"]) for r in held if r.get("unrealized") is not None)
    day = sum(float(r["day_pnl"]) for r in held if r.get("day_pnl") is not None)
    st["positions_summary"] = {"count": len(held), "value": round(value, 2), "cost": round(cost, 2) if cost else None,
                               "unrealized": round(unreal, 2),
                               "unrealized_pct": round(unreal / cost * 100, 2) if cost else None,
                               "day_pnl": round(day, 2),
                               "weight": round(value / equity, 5) if equity else None}
    for row in (st.get("watchlist") or {}).get("rows", [])[:12]:
        q = qs.get(row["symbol"])
        if not q:
            continue
        price, prev = float(q["c"]), float(q.get("pc") or 0)
        row["price"] = round(price, 4)
        if prev:
            row["day_pct"] = round((price / prev - 1) * 100, 2)
    st["live_quotes"] = {"source": "broker+finnhub" if broker_marked else "finnhub",
                         "as_of": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                         "marked": marked, "broker_marked": broker_marked}
    return st


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):        # keep the terminal quiet
        pass

    def _send(self, body: bytes, ctype: str, code: int = 200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        try:
            if path in ("/", "/dashboard.html"):
                from ballast import report
                report.write_dashboard(build(self.server.live))
                self._send((LIVE / "dashboard.html").read_bytes(), "text/html; charset=utf-8")
            elif path == "/status.json":
                self._send(json.dumps(build(self.server.live), default=str).encode(),
                           "application/json; charset=utf-8")
            else:
                self._send(b"not found", "text/plain", 404)
        except Exception as e:                       # surface the error in the page, not the terminal
            self._send(json.dumps({"error": f"{type(e).__name__}: {e}"}).encode(),
                       "application/json", 500)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8766)   # 8765 is Project Alpha's dashboard
    ap.add_argument("--no-live", action="store_true")
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    srv.live = not a.no_live and bool(finnhub_key())
    print(f"Ballast dashboard on http://{a.host}:{a.port}  (live quotes: {'on' if srv.live else 'off'})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
