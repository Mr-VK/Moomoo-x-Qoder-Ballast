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


def _stop_price(sl, entry: float, atr: float, sma200: float) -> float:
    """The tighter of the ATR stop and just under the 200-day.

    A long is only in play while it holds the 200-day, so a stop far below that line lets the thesis die without
    the trade ending (CRM was bought 0.2% above its 200-day with the stop 11% lower, 17 Nov)."""
    atr_stop = entry - float(sl.get("stop_atr", 3.0)) * atr
    if atr <= 0 or not np.isfinite(sma200) or sma200 > entry:   # already invalid, or no 200-day to lean on
        return round(atr_stop, 4)
    return round(max(atr_stop, sma200 - float(sl.get("stop_beyond_sma_atr", 0.25)) * atr), 4)


def _hold_or_exit(sl, held: dict, row, ec: str, days: int) -> tuple[dict, str | None]:
    """Keep an open dip position up to date (bank half at the target, stop to breakeven, trail the runner) or
    name the exit. The owner's rule (18 Nov): take the profit when it is there; a 2R target is not reachable
    inside a two-session hold, so the plan exits in pieces instead of waiting for it."""
    p = dict(held)
    entry, atr, close = float(p["entry_price"]), float(p.get("atr") or 0), float(row["close"])
    stop = float(p.get("stop_price") or _stop_price(sl, entry, atr, float(row["sma200"])))
    hw = max(float(p.get("high_water") or entry), close)
    if days >= 1:                                          # today's high predates a same-day entry
        hw = max(hw, float(row["high"]))
    p["high_water"] = round(hw, 4)
    if atr > 0:
        if hw >= entry + float(sl.get("breakeven_at_atr", 0.5)) * atr:
            stop = max(stop, entry)
        if hw >= entry + float(sl.get("trail_from_atr", 1.0)) * atr:
            stop = max(stop, hw - float(sl.get("trail_atr", 1.0)) * atr)
    p["stop_price"] = round(stop, 4)
    p["low_water"] = round(min(float(p.get("low_water") or entry), close), 4)
    if atr > 0 and not p.get("scaled") and close >= entry + float(sl.get("scale_out_at_atr", 1.5)) * atr:
        p["scaled"] = True                     # bank half by sizing the runner at scale_out_frac
        return p, None
    winner = close > entry
    loser = close < entry and close < float(row[ec])
    if close < stop:
        return p, f"stop {stop:.2f} hit (last {close:.2f})"
    if (atr > 0 and p["low_water"] <= entry - 0.1 * atr and entry <= close < entry + 0.5 * atr):
        return p, (f"recovered to breakeven ({close:.2f} vs entry {entry:.2f}) after trading under it: "
                   f"bank the small gain instead of waiting for the target")
    if close > float(row[ec]):
        return p, f"recovered above {sl.exit_sma}-day average"
    if days >= 1 and loser:
        return p, (f"loser on day {days}: below entry {entry:.2f} and below the "
                   f"{sl.exit_sma}-day, so it would likely lose again")
    if days >= int(sl.get("winner_max_days", 5)) and winner:
        return p, f"winner held {days} sessions (hard cap)"
    if days >= sl.max_hold_days and not winner:
        return p, f"time ({days} sessions, not a winner)"
    return p, None


def correlation_cap(cfg: Cfg, weights: dict[str, float], others: dict[str, float] | None = None,
                    notes: list[str] | None = None) -> dict[str, float]:
    """One economic bet, one ceiling. Six positions bought in one session were really one long-US-beta trade
    (SPY, DIA and XLY moved within 0.2 points of each other on 17 Nov), so overlapping names are counted
    together. `others` is the weight the plan does not manage (guided and catalyst positions)."""
    out = dict(weights)
    held = {s: float(v) for s, v in (others or {}).items()}
    for b in cfg.portfolio.get("correlation_buckets") or []:
        cap = float(b.get("max_weight") or 1.0)
        syms = list(b.get("symbols") or [])
        mine = [s for s in syms if out.get(s, 0) > 0]
        have = sum(held.get(s, 0.0) for s in syms)
        if not mine or have + sum(out[s] for s in mine) <= cap + 1e-9:
            continue
        room = max(cap - have, 0.0)
        scale = min(room / sum(out[s] for s in mine), 1.0)
        for s in mine:
            out[s] *= scale
        if notes is not None:
            notes.append(f"{b.get('name', 'bucket')} cap {cap:.0%}: {', '.join(syms)} counted as one bet, "
                         f"plan cut to {sum(out[s] for s in mine):.0%} (already held {have:.0%})")
    return out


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
    the stop just under the 200-day, or the time limit. Invalidation of the sleeve: SPY below its 200-day.

    Owner rules (18 Nov): a long needs 1 ATR of air above the 200-day, entries are staged two per session and
    only while the book has no open loser, and half of a winner is banked at +1.5 ATR instead of waiting for a
    target a two-session hold cannot reach.
    """
    w, new_book, why = {}, {}, {}
    spy_up = benchmark_uptrend(cfg, bars, day)
    sleeves = [Cfg(sl) for sl in (cfg.get("dip_sleeves") or []) if sl.get("enabled", True)]
    cands: dict[str, list] = {sl.name: [] for sl in sleeves}
    cuts: list[str] = []
    for sl in sleeves:                                   # pass 1: exits and holds, for every sleeve
        name = sl.name
        syms = [s for s in _symbols(cfg, sl.symbols) if s in bars]
        held_here = {s: v for s, v in book.items() if v.get("sleeve", name) == name and s in syms}
        for s in syms:
            df = bars[s]
            if day not in df.index or df.index.get_loc(day) < 210:
                if s in held_here:
                    new_book[s] = held_here[s]
                    w[s] = w.get(s, 0) + _sleeve_weight(sl, held_here[s])
                continue
            f = ind.frame(df)
            ec = _exit_col(f, sl.exit_sma)
            i = f.index.get_loc(day)
            row = f.iloc[i]
            held = held_here.get(s)
            if held:
                days = int((f.index[: i + 1] > pd.Timestamp(held["entry_date"])).sum())
                keep, txt = _hold_or_exit(sl, held, row, ec, days)
                if txt:
                    why[s] = f"{name} exit: {txt}"
                    if "stop " in txt or "loser on day" in txt:
                        cuts.append(s)
                else:
                    new_book[s] = keep
                    w[s] = w.get(s, 0) + _sleeve_weight(sl, keep)
                continue
            atr, sma200 = float(row["atr10"]), float(row["sma200"])
            cushion = (float(row["close"]) - sma200) / atr if atr > 0 else -99.0
            ready = (float(row["close"]) > sma200 and float(row["rsi2"]) < sl.rsi_entry
                     and (spy_up or not sl.get("require_benchmark_uptrend", True)))
            if ready and cushion < float(sl.get("min_cushion_atr", 1.0)):
                why[s] = (f"{name} entry skipped: only {cushion:.1f} ATR above the 200-day, "
                          f"needs {sl.get('min_cushion_atr', 1.0):.1f} so the stop lands under the line")
                continue
            if ready:
                cands[name].append((float(row["rsi2"]), s, row))
    if allow_entries:                                    # pass 2: staged entries
        budget = int(cfg.portfolio.get("max_new_core_entries", 2))
        for sl in sleeves:
            name = sl.name
            free = int(sl.max_positions) - sum(1 for s in new_book if new_book[s].get("sleeve") == name)
            if free <= 0 and cands[name]:
                rot = rotation_pick(cfg, {s: v for s, v in new_book.items() if v.get("sleeve") == name}, bars, day)
                if rot:
                    old, txt = rot
                    new_book.pop(old, None)
                    w.pop(old, None)
                    why[old] = f"{name} rotate out: {txt}"
                    free += 1
            for r2, s, row in sorted(cands[name], key=lambda x: x[0])[:max(free, 0)]:
                if cuts and not cfg.portfolio.get("entries_after_cut", False):
                    why[s] = (f"{name} entry skipped: the book cut {cuts[0]} today; no new risk in the "
                              f"same session")
                    continue
                if budget <= 0:
                    why[s] = (f"{name} entry skipped (staged: at most "
                              f"{cfg.portfolio.get('max_new_core_entries', 2)} new core entries per session)")
                    continue
                atr, entry = float(row["atr10"]), float(row["close"])
                w[s] = w.get(s, 0) + _sleeve_weight(sl, {})
                new_book[s] = {"sleeve": name, "entry_date": str(day.date()), "entry_price": entry,
                               "atr": atr, "stop_price": _stop_price(sl, entry, atr, float(row["sma200"])),
                               "high_water": entry, "playbook": sl.get("playbook", "pullback_bounce")}
                why[s] = (f"{name} entry: RSI(2) {r2:.1f} < {sl.rsi_entry}, "
                          f"{(entry - float(row['sma200'])) / atr:.1f} ATR above the 200-day, "
                          f"{cfg.universe.benchmark} in uptrend")
                budget -= 1
    return w, new_book, why


def _sleeve_weight(sl, held: dict) -> float:
    """Half the sleeve after the first scale-out; the runner keeps its tighter stop."""
    if held.get("scaled"):
        return float(sl.weight) * float(sl.get("scale_out_frac", 0.5))
    return float(sl.weight)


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
