"""Daily bars: load from CSV or from JSON saved by the Research agent (moomoo MCP K-line output).

Everything downstream works on one DataFrame per symbol, indexed by date, columns open/high/low/close/volume.
The moomoo MCP output format is not documented publicly, so `normalize` accepts the common field names
(time_key/date/time/timestamp, open/high/low/close, volume/vol) and ignores the rest.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

COLS = ["open", "high", "low", "close", "volume"]
ALIASES = {"time_key": "date", "time": "date", "timestamp": "date", "datetime": "date", "vol": "volume",
           "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume", "close_price": "close",
           "open_price": "open", "high_price": "high", "low_price": "low"}


def normalize(rows: list[dict] | pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame(rows).copy()
    df.columns = [ALIASES.get(str(c).lower(), str(c).lower()) for c in df.columns]
    if "date" not in df.columns:
        raise ValueError(f"no date column in {list(df.columns)}")
    d = df["date"]
    if pd.api.types.is_numeric_dtype(d):
        d = pd.to_datetime(d, unit="ms" if d.max() > 1e11 else "s")
    df["date"] = pd.to_datetime(d).dt.tz_localize(None).dt.normalize()
    if "volume" not in df.columns:
        df["volume"] = 0
    df = df[["date", *COLS]].dropna(subset=["close"])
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
            if isinstance(raw, dict):           # {"data": [...]} or {"kline": [...]} wrappers
                raw = next((v for v in raw.values() if isinstance(v, list)), [])
            return normalize(raw)
    return None


def load_all(folder: str | Path, symbols: list[str]) -> dict[str, pd.DataFrame]:
    out = {}
    for s in symbols:
        df = load_symbol(folder, s)
        if df is not None and len(df):
            out[s] = df
    return out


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
