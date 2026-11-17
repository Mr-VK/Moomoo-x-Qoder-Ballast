"""Target portfolio for the close of a given session.

Three sleeves, all long-only, all in liquid ETFs:
  1. Trend sleeve: the strongest `top_n` risk assets that are above their 200-day average with a positive
     3-month return, weighted by inverse volatility, scaled so the whole portfolio hits the volatility target.
  2. Dip-buy sleeves (the main active sleeve since the 15 Nov research): large/mid-cap stocks and ETFs that are in
     an uptrend (above their 200-day average, with SPY above its own) and have just had a sharp short pullback
     (RSI(2) under 5) get a fixed small slice; exit when the close recovers above the 5-day average, after
     5 sessions, or on an ATR stop. Most oversold first when there are more signals than free slots.
  3. Pre-holiday overlay: an extra SPY slice held from the prior close to the close of configured sessions.
Everything not allocated stays in cash; SGOV is never bought (owner rule, 17 Nov). The risk mode from
`risk.py` can shrink or zero the risk sleeves; it can never enlarge them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import indicators as ind
from .config import Cfg

RISK_SCALE = {"normal": 1.0, "soft": 0.5, "kill_day": 0.0, "kill_dd": 0.0}


@dataclass
class Plan:
    day: pd.Timestamp
    weights: dict[str, float]
    reasons: dict[str, str]
    diagnostics: dict = field(default_factory=dict)
    mr_state: dict = field(default_factory=dict)
    playbooks: dict[str, str] = field(default_factory=dict)


def _upto(df: pd.DataFrame, day: pd.Timestamp) -> pd.DataFrame:
    return df[df.index <= day]


def trend_candidates(cfg: Cfg, bars: dict[str, pd.DataFrame], day: pd.Timestamp) -> pd.DataFrame:
    p = cfg.portfolio
    rows = []
    for s in cfg.universe.risk_assets:
        if s not in bars:
            continue
        df = bars[s]
        if day not in df.index or df.index.get_loc(day) < max(p.trend_sma, p.momentum_lookback) + 2:
            continue
        if (p.vol_lookback, p.momentum_lookback, p.trend_sma) == (20, 63, 200):
            row = ind.frame(df).loc[day]
            vol, mom, above = row["vol20"], row["mom63"], row["close"] > row["sma200"]
        else:                                   # non-default lookbacks: compute directly
            c = _upto(df, day)["close"]
            vol = ind.realized_vol(c, p.vol_lookback).iloc[-1]
            mom = ind.momentum(c, p.momentum_lookback).iloc[-1]
            above = c.iloc[-1] > ind.sma(c, p.trend_sma).iloc[-1]
        if not np.isfinite(vol) or vol <= 0:
            continue
        rows.append({"symbol": s, "vol": vol, "mom": mom, "above_sma": bool(above),
                     "eligible": bool(above and mom > 0), "score": mom / vol})
    return pd.DataFrame(rows)


def portfolio_vol(weights: dict[str, float], bars: dict[str, pd.DataFrame], day: pd.Timestamp, n: int) -> float:
    syms = [s for s, w in weights.items() if w > 0]
    if not syms:
        return 0.0
    rets = pd.concat({s: np.log(_upto(bars[s], day)["close"]).diff() for s in syms}, axis=1).dropna().tail(n)
    if len(rets) < 10:
        return float("nan")
    w = np.array([weights[s] for s in syms])
    cov = rets.cov().values * 252
    return float(np.sqrt(max(w @ cov @ w, 0.0)))


def scale_to_target(weights: dict[str, float], cfg: Cfg, bars, day) -> tuple[dict[str, float], float]:
    p = cfg.portfolio
    if not weights:
        return {}, 0.0
    pv = portfolio_vol(weights, bars, day, p.cov_lookback)
    k = p.target_vol_annual / pv if pv and np.isfinite(pv) and pv > 0 else 1.0
    out = {s: min(w * k, p.max_weight) for s, w in weights.items()}
    gross = sum(out.values())
    if gross > p.max_gross_risk:
        out = {s: w * p.max_gross_risk / gross for s, w in out.items()}
    return out, pv


def regime_scale(cfg: Cfg, bars, day) -> tuple[float, list[str]]:
    r, notes, k = cfg.regime, [], 1.0
    b = cfg.universe.benchmark
    if b in bars:
        c = _upto(bars[b], day)["close"]
        if len(c) > 200:
            v = ind.realized_vol(c, 20).iloc[-1]
            if v > r.high_vol_annual:
                k *= r.high_vol_scale
                notes.append(f"{b} 20d vol {v:.0%} > {r.high_vol_annual:.0%}: risk x{r.high_vol_scale}")
            if c.iloc[-1] < ind.sma(c, 200).iloc[-1]:
                k *= r.benchmark_below_sma_scale
                notes.append(f"{b} below 200-day average: risk x{r.benchmark_below_sma_scale}")
    return k, notes


def _symbols(cfg: Cfg, ref) -> list[str]:
    """A sleeve's symbols: a list, or the name of a universe list such as "stocks" or "risk_assets"."""
    return list(cfg.universe[ref]) if isinstance(ref, str) else list(ref)


def _exit_col(f: pd.DataFrame, n: int) -> str:
    col = f"sma{n}"
    if col not in f:
        f[col] = ind.sma(f["close"], n)
    return col


def benchmark_uptrend(cfg: Cfg, bars, day) -> bool:
    b = cfg.universe.benchmark
    if b not in bars or day not in bars[b].index:
        return False
    row = ind.frame(bars[b]).loc[day]
    return bool(row["close"] > row["sma200"])


def rotation_pick(cfg: Cfg, held: dict, bars, day) -> tuple[str, str] | None:
    """Slot rotation when the book is full: take profit on a winner first, else cut a loser near its stop.

    Owner rule (17 Nov): before the desk opens a new position beyond the slot limit it exits a high-flying
    winner, or a trade that has turned negative and is running toward its stop.
    """
    p = cfg.portfolio
    win = float(p.get("rotate_win_gain", 0.06))
    loss = float(p.get("rotate_loss_gain", -0.03))
    rows = []
    for s, h in held.items():
        df = bars.get(s)
        if df is None or day not in df.index or not h.get("entry_price"):
            continue
        rows.append((float(df.loc[day, "close"]) / float(h["entry_price"]) - 1, s))
    if not rows:
        return None
    gain, best = max(rows)
    if gain >= win:
        return best, f"winner {gain:+.1%}: take profit to free a slot"
    gain, worst = min(rows)
    if gain <= loss:
        return worst, f"loser {gain:+.1%}: running toward its stop, cut to free a slot"
    return None


def dip_sleeves(cfg: Cfg, bars, day, book: dict, allow_entries: bool = True
                ) -> tuple[dict[str, float], dict, dict[str, str]]:
    """Run every enabled dip-buy sleeve. `book` maps symbol -> open position info (entry date/price/ATR, sleeve).

    Thesis: liquid stocks and ETFs in a long-term uptrend tend to recover after a sharp 1-3 day pullback
    (short-horizon mean reversion; Connors RSI(2) studies, and our own 10-year test). Invalidation per trade:
    the ATR stop or the time limit. Invalidation of the sleeve: SPY below its 200-day average (no new entries).
    """
    w, new_book, why = {}, {}, {}
    spy_up = benchmark_uptrend(cfg, bars, day)
    for sl in cfg.get("dip_sleeves") or []:
        sl = Cfg(sl)
        if not sl.get("enabled", True):
            continue
        name = sl.name
        syms = [s for s in _symbols(cfg, sl.symbols) if s in bars]
        held_here = {s: v for s, v in book.items() if v.get("sleeve", name) == name and s in syms}
        cands = []
        for s in syms:
            df = bars[s]
            if day not in df.index or df.index.get_loc(day) < 210:
                if s in held_here:
                    new_book[s] = held_here[s]
                    w[s] = w.get(s, 0) + sl.weight
                continue
            f = ind.frame(df)
            ec = _exit_col(f, sl.exit_sma)
            i = f.index.get_loc(day)
            row = f.iloc[i]
            held = held_here.get(s)
            if held:
                days = int((f.index[: i + 1] > pd.Timestamp(held["entry_date"])).sum())
                stop = sl.get("stop_atr")
                exit_reason = None
                loser = row["close"] < held["entry_price"] and row["close"] < row[ec]
                winner = row["close"] > held["entry_price"]
                if row["close"] > row[ec]:
                    exit_reason = f"recovered above {sl.exit_sma}-day average"
                elif days >= 1 and loser:
                    exit_reason = (f"loser on day {days}: below entry {held['entry_price']:.2f} and below the "
                                   f"{sl.exit_sma}-day, so it would likely lose again")
                elif days >= int(sl.get("winner_max_days", 5)) and winner:
                    exit_reason = f"winner held {days} sessions (hard cap)"
                elif days >= sl.max_hold_days and not winner:
                    exit_reason = f"time ({days} sessions, not a winner)"
                elif stop and row["close"] < held["entry_price"] - stop * held["atr"]:
                    exit_reason = f"stop ({stop} ATR below entry)"
                if exit_reason:
                    why[s] = f"{name} exit: {exit_reason}"
                else:
                    w[s] = w.get(s, 0) + sl.weight
                    new_book[s] = held
                continue
            up = row["close"] > row["sma200"]
            if up and row["rsi2"] < sl.rsi_entry and (spy_up or not sl.get("require_benchmark_uptrend", True)):
                cands.append((row["rsi2"], s, row))
        free = int(sl.max_positions) - sum(1 for s in new_book if new_book[s].get("sleeve") == name)
        if free <= 0 and cands:
            rot = rotation_pick(cfg, held_here, bars, day)
            if rot:
                old, txt = rot
                new_book.pop(old, None)
                w.pop(old, None)
                why[old] = f"{name} rotate out: {txt}"
                free += 1
        for r2, s, row in sorted(cands, key=lambda x: x[0])[:max(free, 0)]:
            if not allow_entries:
                why[s] = f"{name} entry skipped (risk mode)"
                continue
            w[s] = w.get(s, 0) + sl.weight
            new_book[s] = {"sleeve": name, "entry_date": str(day.date()), "entry_price": float(row["close"]),
                           "atr": float(row["atr10"]), "playbook": sl.get("playbook", "pullback_bounce")}
            why[s] = (f"{name} entry: RSI(2) {r2:.1f} < {sl.rsi_entry}, above 200-day average, "
                      f"{cfg.universe.benchmark} in uptrend")
    return w, new_book, why


def core_sleeve(cfg: Cfg, bars, day) -> tuple[dict[str, float], dict[str, str]]:
    """Growth profile core: fixed weights in broad index ETFs, held only while each is above its 200-day average.

    Thesis: broad US equity indexes compound over time; a 200-day trend filter steps aside in long bear markets
    (2008, 2022), roughly halving the worst drawdown for a small cost in return. Invalidation per asset: a close
    below its 200-day average (it moves to T-bills at the next plan)."""
    c = cfg.get("core") or {}
    if not c.get("enabled", False):
        return {}, {}
    w, why = {}, {}
    for sym, wt in (c.get("weights") or {}).items():
        if sym not in bars or day not in bars[sym].index:
            continue
        row = ind.frame(bars[sym]).loc[day]
        if row["close"] > row["sma200"]:
            w[sym] = float(wt)
            why[sym] = f"core: above 200-day average, hold {float(wt):.0%}"
        else:
            why[sym] = "core: below 200-day average, in T-bills"
    return w, why


def next_session(day: pd.Timestamp, cfg: Cfg) -> pd.Timestamp:
    hol = {pd.Timestamp(h) for h in cfg.execution.get("holidays", [])}
    d = day + pd.Timedelta(days=1)
    while d.weekday() >= 5 or d in hol:
        d += pd.Timedelta(days=1)
    return d


def build_plan(cfg: Cfg, bars: dict[str, pd.DataFrame], day: pd.Timestamp, mode: str = "normal",
               mr_state: dict | None = None, events: dict[str, str] | None = None) -> Plan:
    day = pd.Timestamp(day).normalize()
    reasons: dict[str, str] = {}
    diag: dict = {"mode": mode}

    trend_on = (cfg.get("trend") or {}).get("enabled", True)
    cand = trend_candidates(cfg, bars, day) if trend_on else pd.DataFrame()
    picks = cand[cand.eligible].nlargest(cfg.portfolio.top_n, "score") if len(cand) else cand
    raw = {r.symbol: 1 / r.vol for r in picks.itertuples()}
    tot = sum(raw.values())
    raw = {s: v / tot for s, v in raw.items()} if tot else {}
    trend_w, pv = scale_to_target(raw, cfg, bars, day)
    for r in picks.itertuples():
        reasons[r.symbol] = f"trend: 3m {r.mom:+.1%}, vol {r.vol:.0%}, above 200-day average"
    diag["trend_candidates"] = cand.round(4).to_dict("records") if len(cand) else []
    diag["unscaled_portfolio_vol"] = round(pv, 4) if pv == pv else None

    # no new dip-buy entries once a stop has triggered
    mr_w, new_mr, mr_why = dip_sleeves(cfg, bars, day, mr_state or {}, allow_entries=(mode == "normal"))
    for s, txt in mr_why.items():
        reasons[s] = (reasons[s] + "; " + txt) if s in reasons else txt

    core_w, core_why = core_sleeve(cfg, bars, day)
    for sym, txt in core_why.items():
        reasons[sym] = (reasons[sym] + "; " + txt) if sym in reasons else txt

    cal_w = {}
    nxt = next_session(day, cfg)
    if cfg.calendar.enabled and str(nxt.date()) in set(cfg.calendar.sessions):
        cal_w = {cfg.calendar.symbol: cfg.calendar.extra_weight}
        reasons[cfg.calendar.symbol] = (reasons.get(cfg.calendar.symbol, "") +
                                        f"; pre-holiday hold into {nxt.date()}").lstrip("; ")

    k, notes = regime_scale(cfg, bars, day)
    ev = (events or {}) | dict(cfg.events.get("sessions") or {})
    if str(nxt.date()) in ev:
        k *= cfg.events.scale
        notes.append(f"event next session ({ev[str(nxt.date())]}): risk x{cfg.events.scale}")
    k *= RISK_SCALE[mode]
    if mode != "normal":
        notes.append(f"risk mode {mode}: risk x{RISK_SCALE[mode]}")
    diag["regime_notes"], diag["risk_scale"] = notes, k

    w: dict[str, float] = {}
    pb: dict[str, str] = {}
    for s in picks["symbol"] if len(picks) else []:
        pb[s] = "trend_continuation"
    for s in mr_w:
        pb[s] = (new_mr.get(s) or {}).get("playbook", "pullback_bounce")
    for s in core_w:
        pb[s] = "trend_filter"
    for part in (core_w, trend_w, mr_w, cal_w):
        for s, x in part.items():
            w[s] = w.get(s, 0) + x
    p = cfg.portfolio
    w = {s: x * k for s, x in w.items()}          # trend part is already capped at max_weight
    gross = sum(w.values())
    if gross > p.max_gross_risk:
        w = {s: x * p.max_gross_risk / gross for s, x in w.items()}
    cap = float(p.get("max_position_pct", 0.25))   # hard ceiling per position (owner rule)
    for s in list(w):
        if w[s] > cap:
            w[s] = cap
            reasons[s] = (reasons.get(s, "") + f"; capped at {cap:.0%} per position").lstrip("; ")
    if k == 0:                                     # kill mode: sell everything, hold cash
        w = {}
        notes.append("kill mode: flat to cash")
    if p.get("use_ballast", False):                # optional T-bill sleeve, off by default
        w[cfg.universe.ballast] = round(max(0.0, 1 - sum(w.values())), 4)
        reasons[cfg.universe.ballast] = "ballast: T-bills hold everything not at risk"
    w = {s: round(x, 4) for s, x in w.items() if x > 0.0005}
    diag["gross_risk"] = round(sum(x for s, x in w.items() if s != cfg.universe.ballast), 4)
    diag["positions"] = len([s for s in w if s != cfg.universe.ballast])
    return Plan(day, w, reasons, diag, new_mr, {s: pb[s] for s in w if s in pb})
