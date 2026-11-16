"""Load the contest config (YAML) into a plain dict with attribute access."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import os

import yaml

DEFAULT = Path(__file__).resolve().parent.parent / "config" / "contest.yaml"


class Cfg(dict):
    """dict with attribute access, recursively."""

    def __getattr__(self, k: str) -> Any:
        try:
            v = self[k]
        except KeyError as e:
            raise AttributeError(k) from e
        return Cfg(v) if isinstance(v, dict) and not isinstance(v, Cfg) else v


def load(path: str | Path | None = None) -> Cfg:
    with open(path or os.environ.get("BALLAST_CONFIG") or DEFAULT) as f:
        return Cfg(yaml.safe_load(f))


def symbols(cfg: Cfg) -> list[str]:
    u = cfg.universe
    out = [u.ballast, *u.risk_assets, *(u.get("stocks") or []), *(u.get("leveraged") or []), u.benchmark]
    return list(dict.fromkeys(out))
