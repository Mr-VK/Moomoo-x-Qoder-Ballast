"""Daily bars and MCP payload normalisation.

Everything downstream works on one DataFrame per symbol, indexed by date, columns open/high/low/close/volume.
The moomoo MCP returns daily bars with both `date` (YYYYMMDD) and `time_key` (epoch ms). `normalize` prefers
`time_key`, handles YYYYMMDD if it is the only date, drops duplicate columns, and accepts the common aliases.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

COLS = ["open", "high", "low", "close", "volume"]
ALIASES = {"time_key": "date", "time": "date", "timestamp": "date", "datetime": "date", "vol": "volume",
           "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume", "close_price": "close",
           "open_price": "open", "high_price": "high", "low_price": "low"}


def rows_of(raw, *keys) -> list[dict]:
    """Unwrap MCP wrappers: data.snapshot_list, data.kline_list, data.positions, or a bare list."""
    if isinstance(raw, list):
        return [r for r in raw if isinstance(r, dict)]
    if not isinstance(raw, dict):
        return []
    if any(k in raw for k in ("last_price", "close", "qty", "quantity")):
        return [raw]
    for k in keys:
        v = raw.get(k)
        if isinstance(v, list):
            return [r for r in v if isinstance(r, dict)]
        if isinstance(v, dict):
            found = rows_of(v, *keys)
            if found:
                return found
    for v in raw.values():
        if isinstance(v, list) and v and isinstance(v[0], dict):
            return [r for r in v if isinstance(r, dict)]
        if isinstance(v, dict):
            found = rows_of(v, *keys)
            if found:
                return found
    return []


def _first(row: dict, *keys, default=None):
    for k in keys:
        v = row.get(k)
        if v not in (None, "", "N/A"):
            return v
    return default


def normalize(rows: list[dict] | pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame(rows).copy()
    if df.empty:
        raise ValueError("no rows")
    df.columns = [str(c).strip().lower() for c in df.columns]
    if "time_key" in df.columns:                      # epoch ms wins over the YYYYMMDD label
        if "date" in df.columns:
            df = df.drop(columns=["date"])
        df = df.rename(columns={"time_key": "date"})
    elif "date" not in df.columns:
        for a in ("time", "timestamp", "datetime"):
            if a in df.columns:
                df = df.rename(columns={a: "date"})
                break
    if "date" not in df.columns:
        raise ValueError(f"no date column in {list(df.columns)}")
    for c in list(df.columns):
        target = ALIASES.get(c, c)
        if target != c and target not in df.columns:
            df = df.rename(columns={c: target})
    df = df.loc[:, ~df.columns.duplicated(keep="first")]
    d = df["date"]
    if pd.api.types.is_numeric_dtype(d):
        nums = pd.to_numeric(d, errors="coerce")
        if nums.dropna().between(19000101, 29991231).all():
            d = pd.to_datetime(nums.astype("Int64").astype(str), format="%Y%m%d", errors="coerce")
        else:
            d = pd.to_datetime(nums, unit="ms" if nums.max() > 1e11 else "s", errors="coerce")
    else:
        d = pd.to_datetime(d, errors="coerce", utc=True)
    d = pd.to_datetime(d, errors="coerce")
    if getattr(d.dt, "tz", None) is not None:
        d = d.dt.tz_localize(None)
    df["date"] = d.dt.normalize()
    for c in ("open", "high", "low"):
        if c not in df.columns:
            df[c] = df["close"]
    if "volume" not in df.columns:
        df["volume"] = 0
    df = df[["date", *COLS]].dropna(subset=["date", "close"])
    for c in COLS:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.drop_duplicates("date", keep="last").set_index("date").sort_index()


def load_symbol(folder: str | Path, symbol: str) -> pd.DataFrame | None:
    folder = Path(folder)
    for name in (f"{symbol}.csv", f"US.{symbol}.csv"):
        p = folder / name
        if p.exists():
            return normalize(pd.read_csv(p))
    for name in (f"{symbol}.json", f"US.{symbol}.json"):
        p = folder / name
        if p.exists():
            raw = json.loads(p.read_text())
            try:
                return normalize(rows_of(raw, "kline_list", "bars", "data"))
            except ValueError:
                return None
    return None


def load_all(folder: str | Path, symbols: list[str]) -> dict[str, pd.DataFrame]:
    out = {}
    for s in symbols:
        df = load_symbol(folder, s)
        if df is not None and len(df):
            out[s] = df
    return out


def merge_bars(old: pd.DataFrame | None, new: pd.DataFrame) -> pd.DataFrame:
    if old is None or old.empty:
        return new
    out = pd.concat([old, new])
    return out[~out.index.duplicated(keep="last")].sort_index()


def splice(bars: dict[str, pd.DataFrame], target: str, proxy: str) -> dict[str, pd.DataFrame]:
    """Extend `target` back in time with `proxy` returns (e.g. SGOV, launched mid-2020, with BIL before that).

    The proxy is rescaled so it joins the target's first close exactly; target data wins wherever both exist.
    Backtests only: the live desk always trades the real target.
    """
    if target not in bars or proxy not in bars:
        return bars
    t, p = bars[target], bars[proxy]
    early = p[p.index < t.index[0]]
    if early.empty or t.index[0] not in p.index:
        return bars
    k = t["close"].iloc[0] / p.at[t.index[0], "close"]
    early = early.copy()
    for c in ("open", "high", "low", "close"):
        early[c] = early[c] * k
    out = dict(bars)
    out[target] = pd.concat([early, t]).sort_index()
    return out


def ingest_bars(folder: str | Path, symbol: str, raw) -> tuple[pd.DataFrame, Path]:
    rows = rows_of(raw, "kline_list", "klines", "bars", "data")
    if not rows:
        raise ValueError(f"no kline rows for {symbol}")
    new = normalize(rows)
    old = load_symbol(folder, symbol)
    merged = merge_bars(old, new)
    return merged, save_symbol(folder, symbol, merged)


def epoch_ms(value) -> float:
    """A quote timestamp as epoch milliseconds. MCP sends ms ints; a hand-merged quote may carry an ISO
    string (25 Nov: three re-quoted names crashed prices_now with float('2026-11-25T15:32:00-05:00'))."""
    if value in (None, ""):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        pass
    try:
        ts = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=dt.timezone.utc)
    return ts.timestamp() * 1000.0


def normalize_snapshot(raw) -> dict[str, dict]:
    """quote_market_snapshot / quote_stock_quote -> {SYM: quote} for state/snapshot.json."""
    rows = rows_of(raw, "snapshot_list", "snapshots", "quotes", "data")
    out: dict[str, dict] = {}
    for r in rows:
        code = _first(r, "code", "symbol", "stock_code", "ticker")
        if not code:
            continue
        sym = str(code).upper().split(".", 1)[-1] if str(code).upper().startswith(("US.", "HK.", "SG.")) else str(code).upper()
        last = _first(r, "last_price", "last", "price", "close_price", "close")
        if last in (None, "", 0):
            continue
        pre, after = r.get("pre_market") or {}, r.get("after_market") or {}
        q = {"last": float(last),
             "open": float(_first(r, "open_price", "open", default=last)),
             "high": float(_first(r, "high_price", "high", default=last)),
             "low": float(_first(r, "low_price", "low", default=last)),
             "volume": float(_first(r, "volume", "vol", default=0) or 0),
             "prev_close": float(_first(r, "prev_close_price", "prev_close", default=last)),
             "pre": float(_first(r, "pre_price", "premarket_price", default=pre.get("price", last))),
             "after": float(_first(r, "after_price", "afterhours_price", default=after.get("price", last))),
             "overnight": float(_first(r, "overnight_price", default=(r.get("overnight") or {}).get("price", last))),
             "update_time": epoch_ms(_first(r, "update_time", "data_time", "timestamp", "time")),
             "lot_size": _first(r, "lot_size", "lot"),
             "name": _first(r, "name", "stock_name"),
             "bid": _first(r, "bid_price", "bid"),
             "ask": _first(r, "ask_price", "ask"),
             "data_date": _first(r, "data_date", "date")}
        out[sym] = q
    return out


def normalize_cash(raw) -> dict:
    d = raw.get("data", raw) if isinstance(raw, dict) else {}
    if isinstance(d, list):
        d = d[0] if d and isinstance(d[0], dict) else {}
    cash = _first(d, "cash", "balance", "available_cash", "cash_balance", "available_funds", default=0)
    equity = _first(d, "total_asset", "equity", "net_asset", "net_asset_value", "total_assets", default=cash)
    return {"cash": float(cash), "equity": float(equity),
            "market_value": float(_first(d, "mv", "market_value", "market_val", "securities_assets", default=0) or 0),
            "long_mv": float(_first(d, "long_mv", default=0) or 0),
            "short_mv": float(_first(d, "short_mv", default=0) or 0),
            "buying_power": _first(d, "max_power_long", "power", "buying_power"),
            "frozen_cash": float(_first(d, "hold", "frozen_cash", "frozen", default=0) or 0),
            "currency": _first(d, "currency", "money_type")}


def normalize_positions(raw) -> tuple[dict[str, int], dict[str, float], list[dict]]:
    rows = rows_of(raw, "positions", "position_list", "holdings", "data")
    positions: dict[str, int] = {}
    prices: dict[str, float] = {}
    kept: list[dict] = []
    for p in rows:
        code = _first(p, "code", "symbol", "stock_code", "ticker")
        if not code:
            continue
        sym = str(code).upper().split(".", 1)[-1] if str(code).upper().startswith(("US.", "HK.", "SG.")) else str(code).upper()
        qty = float(_first(p, "qty", "quantity", "position", "volume", "can_sell_qty", default=0) or 0)
        if qty == 0:
            continue
        side = str(_first(p, "position_side", "side", "direction", default="long")).lower()
        if side in ("short", "sell", "2", "s") or qty < 0:
            qty = -abs(qty)
        positions[sym] = positions.get(sym, 0) + int(qty)
        px = _first(p, "nominal_price", "last_price", "market_price", "cur_price", "price", "cost_price", "avg_cost")
        if px not in (None, "", 0):
            prices[sym] = float(px)
        kept.append({**p, "symbol": sym, "qty": int(qty), "price": prices.get(sym)})
    return positions, prices, kept


def normalize_calendar(raw) -> dict[str, dict]:
    rows = rows_of(raw, "trading_days", "days", "data")
    out = {}
    for r in rows:
        day = _first(r, "time", "date", "day")
        if not day:
            continue
        out[str(day)[:10]] = {"type": _first(r, "trade_date_type", "type", default="WHOLE"),
                              "seconds": _first(r, "trade_second", "seconds")}
    return out


def save_symbol(folder: str | Path, symbol: str, df: pd.DataFrame) -> Path:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"{symbol}.csv"
    out = df.copy()
    out.index.name = "date"
    out.reset_index().to_csv(p, index=False)
    return p



def apply_snapshot(bars: dict[str, pd.DataFrame], snap: dict[str, dict], day: pd.Timestamp) -> dict[str, pd.DataFrame]:
    """Add today's partial bar (from a late-session quote) so the close-of-day plan can run before the close."""
    out = {}
    for s, df in bars.items():
        q = snap.get(s)
        if not q:
            out[s] = df
            continue
        last = float(q.get("last") or q.get("price") or q["close"])
        row = pd.DataFrame([{"open": float(q.get("open", last)), "high": float(q.get("high", last)),
                             "low": float(q.get("low", last)), "close": last,
                             "volume": float(q.get("volume", 0))}], index=[day.normalize()])
        out[s] = pd.concat([df[df.index < day.normalize()], row])
    return out


def fetch_yfinance(symbols: list[str], folder: str | Path, years: int = 10) -> list[str]:
    """Optional: download daily history with yfinance where the network allows (Qoder env, a laptop)."""
    import yfinance as yf  # optional dependency

    got = []
    for s in symbols:
        df = yf.download(s, period=f"{years}y", interval="1d", auto_adjust=True, progress=False)
        if df is None or df.empty:
            continue
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.rename(columns=str.lower).reset_index().rename(columns={"Date": "date"})
        save_symbol(folder, s, normalize(df))
        got.append(s)
    return got


def snapshot_yfinance(symbols: list[str], day: pd.Timestamp) -> dict[str, dict]:
    """Late-session quotes: today's partial daily bar per symbol, in the state/snapshot.json format."""
    import yfinance as yf  # optional dependency

    df = yf.download(symbols, period="5d", interval="1d", auto_adjust=True, progress=False,
                     group_by="ticker", threads=True)
    out: dict[str, dict] = {}
    for s in symbols:
        try:
            d = df[s] if isinstance(df.columns, pd.MultiIndex) else df
        except KeyError:
            continue
        d = d.dropna(how="all")
        if d.empty or pd.Timestamp(d.index[-1]).normalize() != day.normalize():
            continue
        r = d.iloc[-1]
        out[s] = {"last": float(r["Close"]), "open": float(r["Open"]), "high": float(r["High"]),
                  "low": float(r["Low"]), "volume": float(r["Volume"])}
    return out
