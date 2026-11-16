# Research lab

Fast, vectorized experiments used to choose the strategy (15 Nov 2026). Not used by the live desk.
The winner was then built into `ballast/strategy.py` and re-tested with the full engine (`python -m ballast gate`).

- `lab.py`: data loading, a weights-based simulator (weights set at close t earn day t+1; 5 bps per side), stats
  including 8-session window statistics.
- `exp1.py`: benchmarks, ETF trend, stock momentum, stock and index dip-buys.
- `exp2.py`: combinations, regime scaling, dip-buy parameter variants.
- `exp3.py`: 8-session "contest" metrics (in-window Sharpe, return/drawdown, trades per window).
- `exp4.py`: survivorship-free ETF dip-buy, cost and timing sensitivity, year-by-year.

Run from the repo root after the data is in `data/bars` and `data/stocks`: `python research/exp1.py`.
Results and conclusions: `docs/RESEARCH.md`.
