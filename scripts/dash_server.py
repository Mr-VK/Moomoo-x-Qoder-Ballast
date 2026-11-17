#!/usr/bin/env python3
"""Serve reports/dashboard.html on localhost with a Refresh now button that really refreshes.

Every request rebuilds reports/status.json from state/ (the desk's own writer), overlays live Finnhub
quotes for the held symbols, and recomputes equity and P&L. Nothing is written back with live prices, so
the desk's state stays MCP-authoritative.

  .venv/bin/python scripts/dash_server.py            # http://127.0.0.1:8765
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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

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
    marked = 0
    for row in st["positions"]:
        mult = 100 if store.is_option(row["symbol"]) else 1
        q = quote(row["symbol"], key)
        if not q:
            equity += float(row.get("value") or 0)
            continue
        price, prev = float(q["c"]), float(q.get("pc") or 0)
        row["price"] = round(price, 4)
        row["value"] = round(row["qty"] * price * mult, 2)
        fresh = row["symbol"] in universe and (q.get("t") or 0) and time.time() - float(q["t"]) < 6 * 3600
        row["day_pct"] = round((price / prev - 1) * 100, 2) if prev and fresh else None
        row["day_pnl"] = round((price - prev) * row["qty"] * mult, 2) if prev and fresh else None
        if row.get("entry") is None and row["symbol"] in entries:
            row["entry"], row["entry_date"] = entries[row["symbol"]]
        if row.get("entry"):
            row["unrealized"] = round((price - row["entry"]) * row["qty"] * mult, 2)
            row["unrealized_pct"] = round((price / row["entry"] - 1) * 100, 2)
        equity += row["value"]
        marked += 1
    st["equity"] = round(equity, 2)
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
    for row in (st.get("watchlist") or {}).get("rows", []):
        q = quote(row["symbol"], key)
        if not q:
            continue
        price, prev = float(q["c"]), float(q.get("pc") or 0)
        row["price"] = round(price, 4)
        if prev:
            row["day_pct"] = round((price / prev - 1) * 100, 2)
    st["live_quotes"] = {"source": "finnhub", "as_of": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                         "marked": marked}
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
    ap.add_argument("--port", type=int, default=8765)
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
