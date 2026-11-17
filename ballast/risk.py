"""Risk officer: the risk mode state machine and the independent order check.

The risk officer can only say no or make things smaller. It never adds risk.

Modes (the most severe one reached during a session sticks until the next session):
  normal    full size
  soft      day P&L <= -2%: risk sleeves halved, no new entries
  kill_day  day P&L <= -3%: every risk position is sold, the desk holds cash for the session
  kill_dd   equity -6% from peak: same, hold cash for `cooloff_sessions`, then restart with a new peak

Owner limits enforced on every ticket: at most `portfolio.max_positions` open positions at once and no
single position above `portfolio.max_position_pct` of equity (defaults 6 and 25%).
"""
from __future__ import annotations

import pandas as pd

from .config import Cfg

SEVERITY = {"normal": 0, "soft": 1, "kill_day": 2, "kill_dd": 3}


def new_state(cfg: Cfg, start_equity: float | None = None) -> dict:
    eq = float(start_equity if start_equity is not None else cfg.account.start_equity)
    return {"peak_equity": eq, "day": None, "day_start_equity": eq, "mode_today": "normal",
            "kill_dd_until": None, "mr": {}, "history": []}



def _sessions_after(day: pd.Timestamp, n: int, cfg: Cfg) -> pd.Timestamp:
    from .strategy import next_session
    d = day
    for _ in range(n):
        d = next_session(d, cfg)
    return d


def update_mode(cfg: Cfg, state: dict, equity: float, day, prev_close_equity: float | None = None) -> tuple[str, dict, list[str]]:
    r, notes = cfg.risk, []
    day = pd.Timestamp(day).normalize()
    s = dict(state)
    if s.get("day") != str(day.date()):
        s["day"] = str(day.date())
        s["day_start_equity"] = float(prev_close_equity if prev_close_equity is not None else equity)
        s["mode_today"] = "normal"
        until = s.get("kill_dd_until")
        if until and day > pd.Timestamp(until):
            s["kill_dd_until"] = None
            s["peak_equity"] = float(s["day_start_equity"])
            notes.append(f"cool-off over: restarting with peak = {s['peak_equity']:.2f}")
    s["peak_equity"] = max(float(s["peak_equity"]), float(equity))
    dd = equity / s["peak_equity"] - 1
    day_pnl = equity / s["day_start_equity"] - 1

    mode = "normal"
    if s.get("kill_dd_until") and day <= pd.Timestamp(s["kill_dd_until"]):
        mode = "kill_dd"
    elif dd <= r.drawdown_kill:
        mode = "kill_dd"
        s["kill_dd_until"] = str(_sessions_after(day, int(r.cooloff_sessions), cfg).date())
        notes.append(f"drawdown {dd:.2%} from peak: kill switch until {s['kill_dd_until']}")
    elif day_pnl <= r.daily_kill:
        mode = "kill_day"
        notes.append(f"day P&L {day_pnl:.2%}: daily kill switch")
    elif day_pnl <= r.daily_soft_stop:
        mode = "soft"
        notes.append(f"day P&L {day_pnl:.2%}: soft stop")
    if SEVERITY[s["mode_today"]] > SEVERITY[mode]:
        mode = s["mode_today"]
    s["mode_today"] = mode
    s["last_check"] = {"equity": round(equity, 2), "drawdown": round(dd, 5), "day_pnl": round(day_pnl, 5), "mode": mode}
    return mode, s, notes


def allowance(cfg: Cfg, symbol: str) -> float:
    """Largest weight a single symbol may reach: trend cap plus any overlay it can carry."""
    trend_on = (cfg.get("trend") or {}).get("enabled", True)
    w = cfg.portfolio.max_weight if (trend_on and symbol in cfg.universe.risk_assets) else 0.0
    for sl in cfg.get("dip_sleeves") or []:
        syms = cfg.universe[sl["symbols"]] if isinstance(sl["symbols"], str) else sl["symbols"]
        if sl.get("enabled", True) and symbol in syms:
            w += sl["weight"]
    if cfg.calendar.enabled and symbol == cfg.calendar.symbol:
        w += cfg.calendar.extra_weight
    core = cfg.get("core") or {}
    if core.get("enabled", False):
        w += float((core.get("weights") or {}).get(symbol, 0.0))
    return w


def gross_of(cfg: Cfg, positions: dict[str, float], prices: dict[str, float], equity: float) -> float:
    """Risk-asset gross weight, excluding the T-bill ballast. Options use the cash premium (already a multiplier
    in the position quantity on the account snapshot)."""
    if not equity:
        return 0.0
    return sum(abs(q) * prices.get(s, 0) for s, q in positions.items()
               if s != cfg.universe.ballast) / equity


def check_orders(cfg: Cfg, tickets: list[dict], positions: dict[str, float], cash: float,
                 prices: dict[str, float], mode: str, orders_today: int = 0,
                 equity: float | None = None, occupied: dict[str, float] | None = None
                 ) -> tuple[list[dict], list[dict]]:
    r, u, p = cfg.risk, cfg.universe, cfg.portfolio
    allowed = {u.ballast, *u.risk_assets, *(u.get("stocks") or []), *(u.get("leveraged") or [])}
    if equity is None:
        equity = cash + sum(q * prices.get(s, 0) for s, q in positions.items())
    reserve = float(p.get("min_cash_reserve", 0.0)) * equity
    cap_pct = float(p.get("max_position_pct", 0.25))
    max_pos = int(p.get("max_positions", 6))
    pos = dict(positions)
    occupied = dict(positions if occupied is None else occupied)     # every sleeve: guided and catalyst fill slots too
    approved, rejected = [], []
    budget = cash

    def reject(t, why):
        rejected.append({**t, "rejected": why})

    for t in sorted(tickets, key=lambda t: t["side"] != "SELL"):     # sells first: they fund the buys
        s, q, side = t["symbol"], t["qty"], t["side"]
        last = prices.get(s)
        if s not in allowed:
            reject(t, "symbol not in contest universe"); continue
        if not isinstance(q, int) or q <= 0:
            reject(t, "quantity must be a positive whole number"); continue
        if not last or abs(t["limit"] / last - 1) > r.price_band:
            reject(t, f"limit {t['limit']} more than {r.price_band:.0%} from last {last}"); continue
        if orders_today + len(approved) >= r.max_orders_per_day:
            reject(t, "daily order limit reached"); continue
        if side == "SELL":
            if q > pos.get(s, 0):
                reject(t, "sell exceeds position (no shorting)"); continue
            pos[s] = pos.get(s, 0) - q
            if pos[s] <= 0:
                occupied.pop(s, None)
            budget += q * t["limit"]
            approved.append(t); continue
        # BUY
        if mode in ("kill_day", "kill_dd"):
            reject(t, f"risk mode {mode}: no new buys, the desk is flat to cash"); continue
        cost = q * t["limit"]
        if cost > budget + 1e-6:
            reject(t, "not enough cash after sells"); continue
        if s != u.ballast and budget - cost < reserve - 1e-6:
            reject(t, f"cash after trade would be below the {p.get('min_cash_reserve', 0):.0%} reserve"); continue
        open_now = sum(1 for qty in occupied.values() if qty)
        if pos.get(s, 0) == 0 and open_now >= max_pos:
            reject(t, f"{max_pos} open positions already; exit one before opening {s}"); continue
        new_w = (pos.get(s, 0) + q) * last / equity if equity else 1
        if new_w > cap_pct + 0.005:
            reject(t, f"post-trade position {new_w:.1%} above the {cap_pct:.0%} single-position ceiling"); continue
        if s != u.ballast and new_w > allowance(cfg, s) + 0.005:
            reject(t, f"post-trade weight {new_w:.1%} above limit {allowance(cfg, s):.1%}"); continue
        gross = sum((pos.get(x, 0) + (q if x == s else 0)) * prices.get(x, 0) for x in set(pos) | {s}
                    if x != u.ballast) / equity
        cap = p.max_gross_risk
        if s != u.ballast and gross > cap + 0.005:
            reject(t, f"post-trade gross risk {gross:.1%} above {cap:.1%}"); continue
        pos[s] = pos.get(s, 0) + q
        occupied[s] = pos[s]
        budget -= cost
        approved.append(t)
    return approved, rejected
