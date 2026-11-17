"""Watchlist: what the desk is watching, and the one setup that would turn each name into a trade.

Read-only view for the dashboard and the pre-market run. Rule sleeves come from `config/active.yaml`
(`dip_sleeves`, `universe`), the radar from `research.themes`, dated catalysts from `research.events`, and the
Strategist can add news names in `state/watchlist_notes.json`
({"day": "YYYY-MM-DD", "notes": [{"symbol", "why", "playbook"}]}). Levels are from the last daily bar; the
dashboard overlays live quotes on top for last price.
"""
from __future__ import annotations

import datetime as dt
import os
import re
from pathlib import Path

import pandas as pd

from . import data, indicators, store

ROOT = Path(__file__).resolve().parent.parent
MAX_ROWS = 24
NEAR_RSI = 20.0
EVENT_DAYS = 2                       # show a dated event up to two sessions ahead
_ORDER = {"held": 0, "news": 1, "event": 2, "armed": 3, "near": 4, "watch": 5, "blocked": 6}
_CACHE: dict = {}


def default_folder() -> Path:
    return Path(os.environ.get("BALLAST_BARS") or ROOT / "data" / "bars")


def _load(folder: Path, syms: list[str]) -> dict[str, pd.DataFrame]:
    """Load once per folder revision: the dashboard rebuilds status on every refresh."""
    try:
        files = list(folder.iterdir())
        key = (str(folder), len(files), max(f.stat().st_mtime_ns for f in files), tuple(syms))
    except OSError:
        return data.load_all(folder, syms)
    hit = _CACHE.get(key)
    if hit is not None:
        return hit
    bars = data.load_all(folder, syms)
    if len(_CACHE) > 4:
        _CACHE.clear()
    _CACHE[key] = bars
    return bars


def _sleeves(cfg) -> dict[str, dict]:
    """Symbol -> the enabled rule sleeve it belongs to (entry RSI, slice size, playbook)."""
    uni = cfg.universe
    out: dict[str, dict] = {}
    for sl in cfg.get("dip_sleeves") or []:
        if not sl.get("enabled", True):
            continue
        names = uni.get(sl["symbols"]) if isinstance(sl.get("symbols"), str) else sl.get("symbols")
        label = "ETF dip" if str(sl.get("name", "")).startswith("etf") else "stock dip"
        for s in names or []:
            out.setdefault(s, {"label": label, "rsi": float(sl.get("rsi_entry", 10)),
                               "weight": float(sl.get("weight", 0.15)), "playbook": "pullback_bounce"})
    for s in uni.get("leveraged") or []:
        out.setdefault(s, {"label": "leveraged (catalyst only)", "rsi": None, "weight": None,
                           "playbook": "catalyst_momentum (2.5:1)"})
    return out


def _themes(cfg) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for th in (cfg.get("research") or {}).get("themes") or []:
        for s in th.get("symbols") or []:
            out.setdefault(s, {"theme": th.get("name", ""), "watch": th.get("watch", "")})
    return out


def _events(cfg, day: pd.Timestamp) -> list[dict]:
    end = day + pd.Timedelta(days=EVENT_DAYS)
    out = []
    for e in (cfg.get("research") or {}).get("events") or []:
        try:
            d = pd.Timestamp(e["date"])
        except (KeyError, ValueError):
            continue
        if day <= d <= end:
            out.append({"date": str(d.date()), "event": e.get("event", "")})
    return out


def _notes(day: pd.Timestamp, notes=None) -> dict[str, dict]:
    doc = store.read("watchlist_notes.json", {}) if notes is None else notes
    if not doc or str(doc.get("day", "")) != str(day.date()):
        return {}
    return {str(n.get("symbol")).upper(): n for n in doc.get("notes") or [] if n.get("symbol")}


def build(cfg, day: pd.Timestamp | None = None, folder=None, positions=None, notes=None,
          limit: int = MAX_ROWS) -> dict:
    day = (pd.Timestamp(day) if day is not None
           else pd.Timestamp(dt.datetime.now().date())).normalize()
    folder = Path(folder or default_folder())
    held = {str(s).upper() for s in (positions or [])}
    sleeves, themes = _sleeves(cfg), _themes(cfg)
    events = _events(cfg, day)
    notes_map = _notes(day, notes)
    syms = list(dict.fromkeys([*sleeves, *themes, *notes_map, cfg.universe.benchmark]))
    bars = _load(folder, syms)
    if not bars:
        return {"day": str(day.date()), "rows": [], "error": f"no bars in {folder}"}

    last_bar = max(df.index[-1].normalize() for df in bars.values())
    rows = []
    bench = None
    for sym in syms:
        df = bars.get(sym)
        if sym == cfg.universe.benchmark and df is not None and len(df):
            b = indicators.frame(df).iloc[-1]
            bench = {"symbol": sym, "above200": bool(pd.notna(b["sma200"]) and b["close"] > b["sma200"]),
                     "vs200": round((b["close"] / b["sma200"] - 1) * 100, 2) if pd.notna(b["sma200"]) else None}
        if df is None or len(df) < 2:
            if sym in notes_map:
                note = notes_map[sym]
                rows.append({"symbol": sym, "theme": (themes.get(sym) or {}).get("theme", ""),
                             "theme_watch": (themes.get(sym) or {}).get("watch", ""),
                             "setup": f"news · {note['playbook']}" if note.get("playbook") else "news · no bars",
                             "playbook": note.get("playbook") or "",
                             "status": "news", "trigger": note.get("why", ""), "price": None,
                             "day_pct": None, "rsi2": None, "vs200": None, "atr_pct": None,
                             "last": None, "held": False})
            continue
        f = indicators.frame(df).iloc[-1]
        price, prev = float(f["close"]), float(df["close"].iloc[-2])
        sma200 = float(f["sma200"]) if pd.notna(f["sma200"]) else None
        rsi2 = float(f["rsi2"]) if pd.notna(f["rsi2"]) else None
        sl, th = sleeves.get(sym), themes.get(sym)
        above = None if sma200 is None else price > sma200
        row = {"symbol": sym, "theme": (th or {}).get("theme", ""), "theme_watch": (th or {}).get("watch", ""),
               "sleeve": (sl or {}).get("label", "catalyst watch" if th else "note"),
               "setup": f"{sl['label']} · {sl['playbook']}" if sl else
                        "catalyst only · catalyst_momentum / trend_continuation",
               "playbook": sl["playbook"] if sl else "catalyst_momentum / trend_continuation",
               "price": round(price, 4), "day_pct": round((price / prev - 1) * 100, 2) if prev else None,
               "rsi2": round(rsi2, 1) if rsi2 is not None else None,
               "vs200": round((price / sma200 - 1) * 100, 2) if sma200 else None,
               "atr_pct": round(float(f["atr10"]) / price * 100, 2) if pd.notna(f["atr10"]) else None,
               "last": str(df.index[-1].date()), "held": sym in held,
               "event": next((e["event"] for e in events if re.search(rf"\b{re.escape(sym)}\b", e["event"])), "")}
        note = notes_map.get(sym)
        entry = (sl or {}).get("rsi")
        if sym in held:
            row["status"] = "held"
            row["trigger"] = "in the book: the plan and the guard manage the exit"
        elif note:
            row["status"] = "news"
            row["trigger"] = note.get("why", "")
            if note.get("playbook"):
                row["setup"] = f"news · {note['playbook']}"
                row["playbook"] = note["playbook"]
        elif row["event"] and th:
            row["status"] = "event"
            row["trigger"] = f"{row['event']}: needs price/volume confirmation and a 70+ score"
        elif sl and entry is not None and above is not None:
            gate = "" if (bench or {}).get("above200", True) else \
                f"SPY is {(bench or {}).get('vs200')}% vs its 200-day: dip entries are paused until it recovers"
            if above and rsi2 is not None and rsi2 < entry and (bench or {}).get("above200", True):
                row["status"] = "armed"
                row["trigger"] = (f"RSI2 {rsi2:.1f} < {entry:g} inside the 200-day uptrend: the next plan run "
                                  f"can buy a {sl['weight']:.0%} slice if a slot is free")
            elif above and rsi2 is not None and rsi2 < NEAR_RSI:
                row["status"] = "near"
                row["trigger"] = f"RSI2 {rsi2:.1f}: needs < {entry:g} to arm" + (f" · {gate}" if gate else "")
            elif not above:
                row["status"] = "blocked"
                row["trigger"] = f"{(row['vs200'] or 0):.1f}% below its 200-day: stock dips are not bought here"
            else:
                row["status"] = "watch"
                row["trigger"] = f"RSI2 {rsi2:.1f}: no pullback signal" + (f" · {gate}" if gate else "")
        else:
            row["status"] = "watch"
            row["trigger"] = ("no dip rule: waits for a headline that price and volume confirm, scored 70+"
                              if th else "leveraged and single names: catalyst sleeve only")
        rows.append(row)

    rows.sort(key=lambda r: (_ORDER.get(r["status"], 9),
                             r["rsi2"] if r["status"] in ("armed", "near") and r["rsi2"] is not None
                             else -abs(r.get("day_pct") or 0.0)))
    return {"day": str(day.date()), "basis": str(last_bar.date()), "benchmark": bench,
            "events": events, "rows": rows[:limit], "shown": min(len(rows), limit), "total": len(rows)}


def write(cfg, day: pd.Timestamp | None = None, folder=None) -> Path:
    doc = build(cfg, day, folder)
    return store.write("watchlist.json", doc)
