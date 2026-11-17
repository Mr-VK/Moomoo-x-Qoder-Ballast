"""Long-put candidates from the daily bars: a rally that failed, or a breakdown under the 200-day.

The scanner places nothing and picks no contract. It writes `state/put_candidates.json`; the Strategist
confirms the setup, quotes the chain, and writes a normal catalyst idea (playbook `failed_rally_put`) with
a 5-9 DTE put, which `ballast ideas` scores and sizes like any other trade.
"""
from __future__ import annotations

import pandas as pd

from . import indicators as ind


def scan(cfg, bars: dict[str, pd.DataFrame], day: pd.Timestamp, limit: int = 12) -> dict:
    k = cfg.catalyst
    rows = []
    for sym, df in bars.items():
        f = df[df.index <= day]
        if len(f) < 210:
            continue
        x = ind.frame(f)
        row = x.iloc[-1]
        close, rsi2 = float(row["close"]), float(row["rsi2"])
        if close < float(k.min_price):
            continue
        adv = float((f["close"] * f["volume"]).rolling(20).mean().iloc[-1])
        if adv < float(k.min_dollar_volume):
            continue
        sma20 = float(f["close"].rolling(20).mean().iloc[-1])
        failed_rally = rsi2 >= 90 and close < sma20
        breakdown = close < float(row["sma200"]) and rsi2 >= 60
        if not (failed_rally or breakdown):
            continue
        atr = float(row["atr10"])
        rows.append({
            "symbol": sym, "close": round(close, 2), "rsi2": round(rsi2, 1),
            "sma20_gap_pct": round((close / sma20 - 1) * 100, 2),
            "sma200_gap_pct": round((close / float(row["sma200"]) - 1) * 100, 2),
            "atr10": round(atr, 2), "adv_musd": round(adv / 1e6),
            "setup": "failed rally" if failed_rally else "breakdown under the 200-day",
            "underlying_entry": round(close, 2),
            "underlying_stop": round(close + atr, 2),
            "underlying_target": round(close - 2.5 * atr, 2),
            "why": (f"RSI(2) {rsi2:.0f} yet back under the 20-day: the rally failed" if failed_rally
                    else f"under the 200-day with RSI(2) {rsi2:.0f}: the bounce is weak"),
        })
    rows.sort(key=lambda r: (-r["rsi2"], r["sma200_gap_pct"]))
    return {"as_of": str(day.date()), "count": len(rows[:limit]), "rows": rows[:limit],
            "note": "confirm on the option chain: 5-9 DTE, strike within 2% of spot; never a 0DTE put"}
