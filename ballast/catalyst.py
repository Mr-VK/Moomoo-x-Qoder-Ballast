"""Catalyst sleeve: news / event trades proposed by the Strategist, scored 0-100, taken only at min_score+.

Flow (all files in state/):
  Strategist writes ideas.json -> `ballast ideas` scores + sizes them -> catalyst_tickets.json
  Risk Officer `risk-check` also checks catalyst tickets -> approved.json (sleeve "catalyst")
  Executor places them; `record-fills` opens/closes positions in catalyst_book.json
  Risk Officer `guard` writes exit_tickets.json for stops, targets, time exits and kills.

Idea format (one per object):
  {"id", "symbol", "side": "long"|"short", "instrument": "stock"|"etf"|"option", "entry", "stop", "target",
   "horizon": "intraday"|"swing", "playbook": "<one of config playbooks>", "catalyst": text,
   "catalyst_strength": 0-3, "sources": [urls], "session": "regular"|"pre"|"post",
   option only: "option_symbol" (moomoo code), "option_premium" (per share), "option_stop", "option_target"}
Stop/target/entry are prices of the underlying. For options, sizing uses the premium (max loss = premium paid).
The named playbook (ballast/playbooks.py) sets the session, horizon, stop band and reward:risk floor, and the
trailing rule the guard applies; a missing or mismatched playbook is a hard reject.

Score (0-100), each part documented so judges and the owner can audit every decision:
  reward:risk   40  (>=3: 40, >=2.5: 34, >=2: 28; below 2.0 is rejected, 2.5 for options/leveraged)
  trend         20  (long: close > SMA20 +10, SMA20 > SMA50 +10; short mirrored)
  catalyst      20  (strength 0/1/2/3 -> 0/8/14/20; no source -> 0)
  liquidity     10  (20-day average dollar volume >= $1B: 10, >= $250M: 6, >= min: 2; below min rejected)
  stop sanity   10  (stop distance 0.5-2.0 x ATR(10): 10; 0.3-3.0: 5; else 0)
Hard rejects: price under min_price (no penny stocks), stop on the wrong side, missing bars, shorts disabled,
reward:risk under the owner floor (owner, 17 Nov: at least 2:1, 2.5:1 for leveraged names and options).
An owner override (`state/override.json`) can accept a 55-69 score, never a hard reject.
"""
from __future__ import annotations

import datetime as dt
import math
import uuid

import numpy as np
import pandas as pd

from .config import Cfg
from . import playbooks, store


def _rr_points(rr: float) -> int:
    """Owner, 19 Nov: a day trade banks 0.5-1R. A target at that distance scores full marks; the old 2.5-3R
    dreams scored highest but never filled, so distance is now a penalty, not a virtue."""
    if 0.6 <= rr <= 1.5:
        return 40
    if 0.5 <= rr < 0.6 or 1.5 < rr <= 2.0:
        return 30
    if 2.0 < rr <= 3.0:
        return 15
    return 0


def _ind(df: pd.DataFrame) -> dict:
    c = df["close"]
    tr = pd.concat([df["high"] - df["low"], (df["high"] - c.shift()).abs(), (df["low"] - c.shift()).abs()], axis=1).max(axis=1)
    return {"close": float(c.iloc[-1]), "sma20": float(c.rolling(20).mean().iloc[-1]),
            "sma50": float(c.rolling(50).mean().iloc[-1]),
            "sma200": float(c.rolling(200).mean().iloc[-1]) if len(c) >= 200 else float("nan"),
            "atr": float(tr.rolling(10).mean().iloc[-1]),
            "adv": float((c * df["volume"]).rolling(20).mean().iloc[-1])}


def _score_fresh_ipo(cfg: Cfg, idea: dict, df: pd.DataFrame | None) -> dict:
    """A first-day IPO has no 50-day history, so the trend and 200-day gates cannot be scored. What can be
    checked is the trade itself: a liquid, heavily covered first day, a stop inside the opening range and at
    least 2:1. The owner's 19 Nov ANT trade (+10.3% in one session) is the template."""
    k = cfg.catalyst
    side, e, s, t = idea.get("side", "long"), float(idea["entry"]), float(idea["stop"]), float(idea["target"])
    fails, parts = [], {}
    if side != "long":
        fails.append("fresh IPOs trade long only: there is no borrow story on day one")
    risk = e - s
    reward = t - e
    rr = reward / risk if risk > 0 and reward > 0 else 0.0
    if rr <= 0:
        fails.append("stop/target on the wrong side of entry")
    bar = df.iloc[-1] if df is not None and len(df) else None
    px = float(idea.get("last") or (bar["close"] if bar is not None else 0) or 0)
    if px and px < k.min_price:
        fails.append(f"price under ${k.min_price} (no penny stocks)")
    rr_min = float(k.get("min_reward_risk", 2.0))
    if rr and rr < rr_min:
        fails.append(f"reward:risk {rr:.2f} below {rr_min:.1f}")
    parts["reward_risk"] = _rr_points(rr)
    strength = int(idea.get("catalyst_strength", 0)) if idea.get("sources") else 0
    parts["catalyst"] = [0, 14, 22, 30][max(0, min(3, strength))]
    dollar = float(idea.get("day_dollar_volume") or 0) or (
        float(bar["close"]) * float(bar["volume"]) if bar is not None else 0.0)
    parts["liquidity"] = 20 if dollar >= 5e8 else 12 if dollar >= 1.5e8 else 6 if dollar >= k.min_dollar_volume else 0
    if dollar < k.min_dollar_volume:
        fails.append(f"first-day dollar volume ${dollar/1e6:.0f}M below ${k.min_dollar_volume/1e6:.0f}M")
    atr = float(bar["high"] - bar["low"]) if bar is not None else 0.0
    m = risk / atr if atr > 0 and risk > 0 else 0
    parts["stop_sanity"] = 10 if 0.3 <= m <= 1.5 else 0
    return {"score": int(sum(parts.values())), "parts": parts, "fails": fails, "reward_risk": round(rr, 2),
            "stop_atr": round(m, 2), "adv_musd": round(dollar / 1e6, 1), "last_close": round(px, 2),
            "atr": round(atr, 4), "fresh_ipo": True}


def score_idea(cfg: Cfg, idea: dict, df: pd.DataFrame | None) -> dict:
    if idea.get("fresh_ipo") and (cfg.catalyst.get("fresh_ipo") or {}).get("enabled", True):
        return _score_fresh_ipo(cfg, idea, df)
    k = cfg.catalyst
    side, e, s, t = idea.get("side", "long"), float(idea["entry"]), float(idea["stop"]), float(idea["target"])
    fails, parts = [], {}
    if df is None or len(df) < 50:
        return {"score": 0, "parts": {}, "fails": ["no daily bars for the underlying (fetch them first)"]}
    x = _ind(df)
    if side == "short" and not k.get("allow_short", True):
        fails.append("shorts disabled")
    risk = (e - s) if side == "long" else (s - e)
    reward = (t - e) if side == "long" else (e - t)
    if risk <= 0 or reward <= 0:
        fails.append("stop/target on the wrong side of entry")
        rr = 0.0
    else:
        rr = reward / risk
    if min(e, x["close"]) < k.min_price:
        fails.append(f"price under ${k.min_price} (no penny stocks)")
    parts["reward_risk"] = _rr_points(rr)
    lev = is_leveraged(cfg, idea["symbol"].upper().removeprefix("US.")) or idea.get("instrument") == "option"
    rr_min = float(k.get("min_reward_risk_leveraged" if lev else "min_reward_risk", 2.0))
    if rr < rr_min:
        fails.append(f"reward:risk {rr:.2f} below {rr_min:.1f}")
    up1, up2 = x["close"] > x["sma20"], x["sma20"] > x["sma50"]
    parts["trend"] = (10 * up1 + 10 * up2) if side == "long" else (10 * (not up1) + 10 * (not up2))
    if side == "long" and x["atr"] > 0 and np.isfinite(x["sma200"]):
        cushion = (e - x["sma200"]) / x["atr"]
        need = float(k.get("long_min_cushion_atr", 1.0))
        if cushion < need:
            fails.append(f"entry only {cushion:.2f} ATR above the 200-day (needs {need:.1f}): no room if the "
                         f"200-day gives way")
        cap = float(k.get("long_stop_beyond_sma_atr", 0.25))
        if risk > (e - x["sma200"]) + cap * x["atr"]:
            fails.append(f"stop sits more than {cap:.2f} ATR below the 200-day: the thesis dies before the stop")
    strength = int(idea.get("catalyst_strength", 0)) if idea.get("sources") else 0
    parts["catalyst"] = [0, 8, 14, 20][max(0, min(3, strength))]
    adv = x["adv"]
    parts["liquidity"] = 10 if adv >= 1e9 else 6 if adv >= 2.5e8 else 2 if adv >= k.min_dollar_volume else 0
    if adv < k.min_dollar_volume:
        fails.append(f"average dollar volume ${adv/1e6:.0f}M below ${k.min_dollar_volume/1e6:.0f}M")
    m = risk / x["atr"] if x["atr"] > 0 and risk > 0 else 0
    parts["stop_sanity"] = 10 if 0.5 <= m <= 2.0 else 5 if 0.3 <= m <= 3.0 else 0
    score = int(sum(parts.values()))
    return {"score": score, "parts": parts, "fails": fails, "reward_risk": round(rr, 2),
            "stop_atr": round(m, 2), "adv_musd": round(adv / 1e6, 1), "last_close": round(x["close"], 2),
            "atr": round(x["atr"], 4)}


def is_leveraged(cfg: Cfg, symbol: str) -> bool:
    return symbol in set(cfg.catalyst.get("leveraged_list") or []) | set(cfg.universe.get("leveraged") or [])


def size_idea(cfg: Cfg, idea: dict, equity: float, score: int = 0) -> tuple[int, float]:
    """Quantity and money at risk. Stocks/ETFs: risk_per_trade to the stop, capped by position size.
    Options: contracts so the premium (the maximum loss) stays under the premium cap; a score-90+ setup
    (owner, 17 Nov: "adjust position sizing if there is a clear winner") may use the higher cap."""
    k = cfg.catalyst
    if idea.get("instrument") == "option":
        prem = float(idea.get("option_premium") or 0) * 100
        cap_key = "max_premium_per_trade_high" if score >= 90 else "max_premium_per_trade"
        cap = float(k.options.get(cap_key) or k.options.max_premium_per_trade)
        n = math.floor(cap * equity / prem) if prem > 0 else 0
        return n, n * prem
    e, s = float(idea["entry"]), float(idea["stop"])
    per = abs(e - s)
    q = math.floor(k.risk_per_trade * equity / per) if per > 0 else 0
    cap = k.max_position_leveraged if is_leveraged(cfg, idea["symbol"]) else k.max_position
    cap = min(float(cap), float(cfg.portfolio.get("max_position_pct", 0.25)))
    q = min(q, math.floor(cap * equity / e))
    return max(q, 0), q * per


def tickets_from_ideas(cfg: Cfg, day: str, ideas: list[dict], bars: dict[str, pd.DataFrame],
                       equity: float, now_hhmm: str | None = None,
                       flat_by: str | None = None, override: dict | None = None
                       ) -> tuple[list[dict], list[dict]]:
    k, taken, scored = cfg.catalyst, [], []
    ov_min = int(k.get("override_min_score", 55))
    ov_id = str((override or {}).get("idea_id") or "")
    ov_used = False                      # a ticker-style override covers one idea only
    for idea in ideas:
        sym = idea["symbol"].upper().removeprefix("US.")
        sc = score_idea(cfg, idea, bars.get(sym))
        pb = playbooks.check(cfg, idea, sc.get("atr", 0), sc.get("stop_atr", 0),
                             sc.get("reward_risk", 0), now_hhmm)
        sc["fails"] = sc["fails"] + pb["fails"]
        row = {"day": day, "idea_id": idea.get("id"), "symbol": sym, "side": idea.get("side", "long"),
               "instrument": idea.get("instrument", "stock"), "playbook": pb["playbook"],
               "playbook_notes": pb["notes"], **sc}
        floor = int(k.min_score)
        by_symbol = ov_id.upper() == sym and not ov_used
        if override and (idea.get("id") == ov_id or by_symbol) and sc["score"] >= ov_min:
            floor = ov_min
            row["override"] = override.get("note", "owner override")
            ov_used = ov_used or by_symbol
        if now_hhmm and flat_by and idea.get("horizon", "intraday") == "intraday" and now_hhmm >= flat_by:
            row["decision"] = f"skip: intraday entries are closed after {flat_by} ET"
            scored.append(row)
            continue
        if sc["fails"] or sc["score"] < floor:
            row["decision"] = "skip: " + ("; ".join(sc["fails"]) or f"score {sc['score']} < {floor}")
            scored.append(row)
            continue
        opt = idea.get("instrument") == "option"
        if opt:
            if not k.options.enabled:
                row["decision"] = "skip: options disabled"
                scored.append(row)
                continue
            exp = store.option_expiry(idea.get("option_symbol") or "")
            days = (exp - dt.date.fromisoformat(str(day))).days if exp else None
            lo, hi = int(k.options.get("expiry_days_min", 5)), int(k.options.get("expiry_days_max", 9))
            if days is None:
                row["decision"] = "skip: option_symbol is not a moomoo option code"
                scored.append(row)
                continue
            if not lo <= days <= hi:
                row["decision"] = f"skip: {days} days to expiry, outside {lo}-{hi}"
                scored.append(row)
                continue
            if not float(idea.get("option_premium") or 0):
                row["decision"] = "skip: no option premium quoted"
                scored.append(row)
                continue
        qty, at_risk = size_idea(cfg, idea, equity, sc["score"])
        if qty <= 0:
            row["decision"] = "skip: size rounds to zero"
            scored.append(row)
            continue
        prem = float(idea.get("option_premium", 0))
        stop_frac = float(k.options.get("premium_stop", 0.5))
        target_frac = float(k.options.get("premium_target", 0.6))
        tk = {"id": f"{day}-C-{sym}-{uuid.uuid4().hex[:6]}", "day": day, "sleeve": "catalyst", "action": "open",
              "idea_id": idea.get("id"), "symbol": idea["option_symbol"] if opt else sym, "underlying": sym,
              "instrument": idea.get("instrument", "stock"),
              "side": "BUY" if (opt or idea.get("side", "long") == "long") else "SELL",
              "position_side": "long" if opt else idea.get("side", "long"),
              "qty": int(qty), "limit": round(prem if opt else float(idea["entry"]), 2),
              "order_type": "LIMIT", "tif": "DAY", "session": idea.get("session", "regular"),
              "horizon": idea.get("horizon", "intraday"),
              "stop": round(float(idea.get("option_stop") or prem * (1 - stop_frac)) if opt else float(idea["stop"]), 2),
              "target": round(float(idea.get("option_target") or prem * (1 + target_frac)) if opt else float(idea["target"]), 2),
              "underlying_stop": float(idea["stop"]), "underlying_target": float(idea["target"]),
              "money_at_risk": round(at_risk, 2), "score": sc["score"], "reason": idea.get("catalyst", ""),
              "playbook": pb["playbook"], "playbook_rules": pb["rules"], "atr": sc.get("atr"),
              "sources": idea.get("sources", [])}
        tk["est_value"] = round(tk["qty"] * tk["limit"] * (100 if opt else 1), 2)
        row["decision"] = f"take: score {sc['score']}, qty {qty}, risk ${at_risk:,.0f}"
        scored.append(row)
        taken.append(tk)
    return taken, scored


def check(cfg: Cfg, tickets: list[dict], book: dict, equity: float, cash: float, prices: dict[str, float],
          mode: str, opened_today: int, core_gross: float = 0.0,
          max_total_gross: float | None = None, min_cash_reserve: float = 0.0,
          now_hhmm: str | None = None, flat_by: str | None = None,
          core_count: int = 0) -> tuple[list[dict], list[dict]]:
    """Independent check of catalyst entries. Can only reject. `core_gross` is the post-trade gross weight of
    the rule-based book, so the two sleeves cannot add up to a margin-funded portfolio. `core_count` is the
    number of open core positions: every sleeve shares the owner's maximum of 6 positions."""
    k, ok, bad = cfg.catalyst, [], []
    open_n = len(book)
    cap_pct = float(cfg.portfolio.get("max_position_pct", 0.25))
    max_pos = int(cfg.portfolio.get("max_positions", 6))
    gross = sum(abs(b["qty"]) * b.get("mark", b["entry"]) * (100 if b.get("instrument") == "option" else 1)
                for b in book.values()) / equity
    risk_open = sum(b.get("money_at_risk", 0) for b in book.values())
    opt_open = sum(1 for b in book.values() if b.get("instrument") == "option")
    opt_premium = sum(abs(float(b.get("qty") or 0)) * float(b.get("entry") or 0) * 100
                      for b in book.values() if b.get("instrument") == "option")
    opt_max = int((k.get("options") or {}).get("max_positions", 2))
    opt_premium_cap = float((k.get("options") or {}).get("max_total_premium", 0.02)) * equity
    opt_taken = 0
    total_cap = 1.0 if max_total_gross is None else float(max_total_gross)
    reserve = float(min_cash_reserve) * equity
    budget = cash
    for t in tickets:
        why = None
        mult = 100 if t.get("instrument") == "option" else 1
        value = t["qty"] * t["limit"] * mult
        last = prices.get(t["underlying"])
        band = 0.05 if t.get("session") in ("pre", "post") else cfg.risk.price_band
        if mode != "normal":
            why = f"risk mode {mode}: no new catalyst trades"
        elif not k.get("enabled", True):
            why = "catalyst sleeve disabled"
        elif now_hhmm and flat_by and t.get("horizon", "intraday") == "intraday" and now_hhmm >= flat_by:
            why = f"intraday entries are closed after {flat_by} ET"
        elif open_n + len(ok) >= k.max_open:
            why = f"{k.max_open} catalyst trades already open"
        elif core_count + open_n + len(ok) >= max_pos:
            why = f"{max_pos} open positions already (core + catalyst); exit one first"
        elif value / equity > cap_pct + 0.005:
            why = f"position {value / equity:.1%} above the {cap_pct:.0%} single-position ceiling"
        elif opened_today + len(ok) >= k.max_new_per_day:
            why = f"{k.max_new_per_day} new catalyst trades today already"
        elif t.get("money_at_risk", 0) > k.risk_per_trade * equity * 1.05 and t.get("instrument") != "option":
            why = "money at risk above the per-trade limit"
        elif t.get("instrument") == "option" and value > max(k.options.max_premium_per_trade,
                                                              k.options.get("max_premium_per_trade_high", 0)) * equity * 1.05:
            why = "option premium above the per-trade limit"
        elif t.get("instrument") == "option" and opt_open + opt_taken >= opt_max:
            why = f"{opt_max} option positions already open"
        elif t.get("instrument") == "option" and opt_premium + value > opt_premium_cap * 1.05:
            why = f"option premium would exceed {opt_premium_cap / equity:.0%} of equity for the book"
        elif t.get("instrument") != "option" and last and abs(t["limit"] / last - 1) > band:
            why = f"entry {t['limit']} more than {band:.0%} from last {last}"
        elif gross + value / equity > k.max_gross + 0.005:
            why = f"catalyst gross would exceed {k.max_gross:.0%}"
        elif core_gross + gross + value / equity > total_cap + 0.005:
            why = f"total gross would exceed {total_cap:.0%} (core {core_gross:.0%} + catalyst {gross + value / equity:.0%})"
        elif (risk_open + t.get("money_at_risk", 0)) > k.max_open_risk * equity:
            why = f"open catalyst risk would exceed {k.max_open_risk:.1%} of equity"
        elif t["side"] == "BUY" and value > budget:
            why = "not enough cash"
        elif t["side"] == "BUY" and budget - value < reserve - 1e-6:
            why = f"cash after trade would be below the {min_cash_reserve:.0%} reserve"
        if why:
            bad.append({**t, "rejected": why})
            continue
        if t["side"] == "BUY":
            budget -= value
        gross += value / equity
        risk_open += t.get("money_at_risk", 0)
        if t.get("instrument") == "option":
            opt_taken += 1
            opt_premium += value
        ok.append(t)
    return ok, bad


def apply_fill(book: dict, ticket: dict, fill: dict) -> dict:
    """Open or reduce a catalyst position from a fill of one of its tickets."""
    sym, q, px = ticket["symbol"], int(fill["qty"]), float(fill["price"])
    if ticket.get("action") == "open":
        b = book.get(sym)
        sign = 1 if ticket.get("position_side", "long") == "long" else -1
        if b:
            tot = abs(b["qty"]) + q
            b["entry"] = (b["entry"] * abs(b["qty"]) + px * q) / tot
            b["qty"] = sign * tot
        else:
            book[sym] = {k: ticket.get(k) for k in ("underlying", "instrument", "horizon", "stop", "target",
                                                    "money_at_risk", "idea_id", "score", "reason", "playbook",
                                                    "playbook_rules", "atr")}
            book[sym].update({"qty": sign * q, "entry": px, "opened": fill.get("day") or ticket["day"],
                              "side": ticket.get("position_side", "long"), "ticket_id": ticket["id"],
                              "risk": round(abs(float(ticket.get("stop") or px) - px), 4) or None})
    else:
        b = book.get(sym)
        if b:
            left = abs(b["qty"]) - q
            if left <= 0:
                book.pop(sym)
            else:
                b["qty"] = left if b["qty"] > 0 else -left
    return book


def trail_stops(book: dict, prices: dict[str, float]) -> list[dict]:
    """Move stops with the trade, per playbook: to breakeven at +1R, then `trail_atr` ATR behind the high
    (in front of the low for shorts). Mutates `book`; returns the moves so the guard can journal them."""
    out = []
    for sym, b in book.items():
        px, rules = prices.get(sym), b.get("playbook_rules") or {}
        atr, trail = float(b.get("atr") or 0), float(rules.get("trail_atr") or 0)
        if px is None or atr <= 0 or trail <= 0:
            continue
        long_ = b["qty"] > 0
        entry, stop = float(b["entry"]), float(b["stop"])
        risk = float(b.get("risk") or 0)                     # the original 1R: a raised stop must not reset it
        if risk <= 0:
            risk = (entry - stop) if long_ else (stop - entry)
        if risk <= 0:
            continue
        if long_:
            hw = max(float(b.get("high_water") or entry), px)
            b["high_water"] = hw
            gain = hw - entry
        else:
            lw = min(float(b.get("low_water") or entry), px)
            b["low_water"] = lw
            gain = entry - lw
        gate = float(rules.get("breakeven_at_r") or 1.0)
        new = stop
        lock_at = float(rules.get("profit_lock_at_r") or 0)      # owner, 19 Nov: never round-trip a gain
        lock_keep = float(rules.get("profit_lock_keep_r") or 0.25)
        if lock_at and gain >= lock_at * risk:
            new = max(new, entry + lock_keep * risk) if long_ else min(new, entry - lock_keep * risk)
        if gain >= gate * risk:
            new = max(new, entry) if long_ else min(new, entry)
        if gain >= risk:
            new = max(new, hw - trail * atr) if long_ else min(new, lw + trail * atr)
        if (long_ and new > stop) or (not long_ and new < stop):
            b["stop"] = round(new, 2)
            out.append({"symbol": sym, "playbook": b.get("playbook"), "old_stop": stop, "new_stop": b["stop"],
                        "last": px})
    return out


def exits(cfg: Cfg, day: str, book: dict, prices: dict[str, float], now_hhmm: str, mode: str,
          flat_by: str, sessions_held: dict[str, int] | None = None) -> list[dict]:
    """Exit tickets: stop, target, intraday flat time, loser cut, swing time limit, kill switch.

    Owner's two-session rule (17 Nov): a swing position that is losing at the next session is cut, not held;
    a winner may run to the winner cap; a flat trade leaves at max_swing_sessions."""
    k, out = cfg.catalyst, []
    for sym, b in book.items():
        opt = b.get("instrument") == "option"
        px = prices.get(sym)
        if px is None:
            continue
        long_ = b["qty"] > 0
        held = sessions_held.get(sym, 0) if sessions_held else 0
        entry = float(b.get("entry") or px)
        winning = (long_ and px > entry) or (not long_ and px < entry)
        why = None
        if mode in ("kill_day", "kill_dd"):
            why = f"kill switch ({mode})"
        elif (long_ and px <= b["stop"]) or (not long_ and px >= b["stop"]):
            why = f"stop {b['stop']} hit (last {px})"
        elif (long_ and px >= b["target"]) or (not long_ and px <= b["target"]):
            why = f"target {b['target']} reached (last {px})"
        elif b.get("horizon") == "intraday" and float(b.get("risk") or 0) > 0 and (
                ((px - entry) / float(b["risk"]) if long_ else (entry - px) / float(b["risk"]))
                >= float(k.get("intraday_bank_at_r", 1.0))):
            # Owner, 19 Nov: his winning day trades left at +1.5-2.5% (PLTR, SPCX twice), not at a 2R target
            # that never filled. A day trade that reaches +1R is banked whole and the risk is gone.
            why = f"intraday bank at +{abs(px - entry) / float(b['risk']):.1f}R (last {px})"
        elif b.get("horizon", "intraday") == "intraday" and now_hhmm >= flat_by:
            why = f"intraday trade: flat by {flat_by} ET"
        elif held >= 1 and not winning:
            why = f"loser at the next session (last {px} vs entry {entry})"
        elif held >= int(k.get("winner_max_sessions", 5)) and winning:
            why = f"winner held {held} sessions (hard cap)"
        elif held >= k.max_swing_sessions:
            why = f"held {k.max_swing_sessions} sessions"
        if not why:
            continue
        off = cfg.execution.limit_offset_bps / 1e4 * (4 if "stop" in why or "kill" in why else 1)
        side = "SELL" if long_ else "BUY"
        limit = round(px * (1 - off) if side == "SELL" else px * (1 + off), 2)
        out.append({"id": f"{day}-X-{sym}-{uuid.uuid4().hex[:6]}", "day": day, "sleeve": "catalyst",
                    "action": "close", "symbol": sym, "underlying": b.get("underlying", sym),
                    "instrument": b.get("instrument", "stock"), "side": side, "qty": abs(int(b["qty"])),
                    "limit": limit, "order_type": "LIMIT", "tif": "DAY", "reason": why,
                    "tp_order_id": b.get("tp_order_id"), "est_value": round(abs(b["qty"]) * px * (100 if opt else 1), 2)})
    return out
