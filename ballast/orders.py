"""Turn target weights into order tickets, and fills back into positions.

Tickets are plain JSON so the Executor agent can place them through the moomoo MCP and write fills back.
"""
from __future__ import annotations

import math
import uuid

from .config import Cfg


def make_tickets(cfg: Cfg, day: str, weights: dict[str, float], positions: dict[str, float], cash: float,
                 prices: dict[str, float], reasons: dict[str, str] | None = None,
                 equity: float | None = None, playbooks: dict[str, str] | None = None) -> list[dict]:
    p, e = cfg.portfolio, cfg.execution
    if equity is None:
        equity = cash + sum(q * prices.get(s, 0) for s, q in positions.items())
    off = e.limit_offset_bps / 1e4
    out = []
    for s in sorted(set(weights) | set(positions)):
        px = prices.get(s)
        if not px:
            continue
        target_w = weights.get(s, 0.0)
        cur = positions.get(s, 0)
        target_q = math.floor(target_w * equity / px)
        dq = target_q - cur
        if dq == 0:
            continue
        full_exit = target_q == 0 and cur > 0
        new_open = cur == 0 and target_q > 0          # opening a position is a decision, not drift
        drift = p.get("ballast_drift", p.rebalance_drift) if s == cfg.universe.ballast else p.rebalance_drift
        if full_exit:
            pass
        elif abs(dq * px) < p.min_trade_value or (not new_open and abs(dq * px) / equity < drift):
            continue
        side = "BUY" if dq > 0 else "SELL"
        limit = round(px * (1 + off) if side == "BUY" else px * (1 - off), 2)
        out.append({"id": f"{day}-{s}-{uuid.uuid4().hex[:6]}", "day": day, "symbol": s, "side": side,
                    "qty": int(abs(dq)), "limit": limit, "order_type": "LIMIT", "tif": "DAY",
                    "est_value": round(abs(dq) * px, 2), "target_weight": target_w,
                    "sleeve": "core", "action": "close" if full_exit else "open" if new_open else "rebalance",
                    "playbook": (playbooks or {}).get(s, ""),
                    "reason": (reasons or {}).get(s) or
                              ("exit: plan target is zero" if full_exit else "rebalance to target weight")})
    return sorted(out, key=lambda t: t["side"] != "SELL")


def apply_fills(positions: dict[str, float], cash: float, fills: list[dict], fee: float = 0.0) -> tuple[dict, float]:
    pos = dict(positions)
    for f in fills:
        q, px = int(f["qty"]), float(f["price"])
        if f["side"] == "BUY":
            pos[f["symbol"]] = pos.get(f["symbol"], 0) + q
            cash -= q * px + fee
        else:
            pos[f["symbol"]] = pos.get(f["symbol"], 0) - q
            cash += q * px - fee
        if pos[f["symbol"]] == 0:
            pos.pop(f["symbol"])
    return pos, cash
