"""Indicators on daily bars. Every function uses only data up to and including the row it returns."""
from __future__ import annotations

import numpy as np
import pandas as pd


def realized_vol(close: pd.Series, n: int = 20) -> pd.Series:
    return np.log(close).diff().rolling(n).std() * np.sqrt(252)


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n).mean()


def momentum(close: pd.Series, n: int) -> pd.Series:
    return close / close.shift(n) - 1


def ibs(df: pd.DataFrame) -> pd.Series:
    """Internal bar strength: where the close sits in the day's range (0 = at the low, 1 = at the high)."""
    rng = (df["high"] - df["low"]).replace(0, np.nan)
    return ((df["close"] - df["low"]) / rng).fillna(0.5)


def rsi(close: pd.Series, n: int = 2) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(100)


def atr(df: pd.DataFrame, n: int = 10) -> pd.Series:
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


_CACHE: dict = {}


def frame(df: pd.DataFrame) -> pd.DataFrame:
    """All per-symbol indicators the strategy needs, computed once per bars object (they are all causal, so
    the row for day t only uses data up to t). Cached by object identity and length: a new or extended
    DataFrame (e.g. with today's partial bar) gets fresh values."""
    key = (id(df), len(df), df.index[-1] if len(df) else None)
    hit = _CACHE.get(key)
    if hit is not None and hit[0] is df:
        return hit[1]
    c = df["close"]
    out = pd.DataFrame({"close": c, "high": df["high"], "sma200": sma(c, 200), "sma5": sma(c, 5),
                        "rsi2": rsi(c, 2), "atr10": atr(df, 10), "vol20": realized_vol(c, 20),
                        "mom63": momentum(c, 63), "ibs": ibs(df)})
    if len(_CACHE) > 2000:
        _CACHE.clear()
    _CACHE[key] = (df, out)
    return out
