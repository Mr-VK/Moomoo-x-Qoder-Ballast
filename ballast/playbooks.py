"""Per-setup action plans, so one recipe is not asked to fit every stock or ETF.

The owner's rule (17 Nov): an opening-range break, a gap fade and a dated-catalyst momentum trade have
different entries, stops, targets and holding periods. The plans live in `config/active.yaml` under
`playbooks:`; the dip sleeves are `kind: rule` (their own code enforces them), and every catalyst idea must
name one of the `kind: catalyst` plans.

`check` rejects an idea whose session, horizon, stop distance or reward:risk does not fit the plan it claims.
`rules` travels with the ticket so the guard can move the stop to breakeven at +1R and trail it behind the
trade, per setup. Rejections are hard: a score below the floor is the only thing the owner can override.
"""
from __future__ import annotations

from .config import Cfg


def table(cfg: Cfg) -> dict[str, dict]:
    return {str(p["name"]): dict(p) for p in (cfg.get("playbooks") or [])}


def names(cfg: Cfg) -> list[str]:
    return [n for n, p in table(cfg).items() if p.get("kind", "catalyst") == "catalyst"]


def get(cfg: Cfg, name: str | None) -> dict | None:
    return table(cfg).get(str(name or ""))


def check(cfg: Cfg, idea: dict, atr: float, stop_atr: float, rr: float,
          now_hhmm: str | None = None) -> dict:
    """Validate one idea against its plan. Anything wrong is a hard reject (never overridable)."""
    name = idea.get("playbook")
    pb = get(cfg, name)
    if pb is None or pb.get("kind", "catalyst") != "catalyst":
        opts = ", ".join(names(cfg))
        return {"playbook": None, "rules": {}, "notes": [], "fails": [
            f"playbook must be one of: {opts} (got {name!r})"]}
    fails, notes = [], []
    sess = str(idea.get("session", "regular"))
    allowed = [str(s) for s in (pb.get("sessions") or ["regular"])]
    if sess not in allowed:
        fails.append(f"{name} trades in the {'/'.join(allowed)} session, not {sess}")
    need = pb.get("post_strength_min")
    if sess == "post" and need is not None and int(idea.get("catalyst_strength") or 0) < int(need):
        fails.append(f"after-hours {name} needs catalyst strength {need}+")
    hor = str(idea.get("horizon", "intraday"))
    if pb.get("horizons") and hor not in pb["horizons"]:
        fails.append(f"{name} holds {'/'.join(pb['horizons'])}, not {hor}")
    floor = float(pb.get("min_reward_risk") or 0)
    if floor and rr < floor:
        fails.append(f"reward:risk {rr:.2f} below the {name} floor {floor:.1f}")
    top = float(pb.get("max_reward_risk") or 0)
    if top and rr > top:
        fails.append(f"reward:risk {rr:.2f} above the {name} ceiling {top:.1f}: a target that far cannot "
                     f"fill inside the hold")
    lo, hi = pb.get("stop_atr") or [0, 99]
    if atr and stop_atr and not (float(lo) <= float(stop_atr) <= float(hi)):
        fails.append(f"stop {stop_atr:.2f} ATR outside the {name} band {lo}-{hi}")
    after = pb.get("entry_after")
    if after and now_hhmm and now_hhmm < after:
        fails.append(f"{name} entries start at {after} ET: write it at the 09:50 run, not before")
    notes.append(f"{name}: {pb.get('entry', '')}"
                 + (f" | exit: {pb['exit']}" if pb.get("exit") else ""))
    keep = ("sessions", "horizons", "min_reward_risk", "breakeven_at_r", "trail_atr", "stop_atr",
            "profit_lock_at_r", "profit_lock_keep_r")
    return {"playbook": name, "rules": {k: pb[k] for k in keep if k in pb}, "notes": notes, "fails": fails}
