"""Synthetic daily bars for tests. Results on these mean nothing about real markets."""
from __future__ import annotations

import numpy as np
import pandas as pd


def make(symbols: list[str], days: int = 900, seed: int = 7, ballast: str = "SGOV") -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2023-01-02", periods=days)
    market = rng.normal(0.0004, 0.010, days)
    out = {}
    for i, s in enumerate(symbols):
        if s == ballast:
            r = np.full(days, 0.038 / 252) + rng.normal(0, 0.00005, days)
        else:
            beta = 0.4 + (i % 5) * 0.25
            r = beta * market + rng.normal(0.0002 * (i % 3), 0.008 + 0.002 * (i % 4), days)
        close = 100 * np.exp(np.cumsum(r))
        rngd = np.abs(rng.normal(0, 0.006, days)) * close
        open_ = close * (1 + rng.normal(0, 0.003, days))
        high = np.maximum(open_, close) + rngd * rng.uniform(0.2, 1, days)
        low = np.minimum(open_, close) - rngd * rng.uniform(0.2, 1, days)
        out[s] = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close,
                               "volume": rng.integers(1e6, 5e6, days)}, index=idx)
    return out
