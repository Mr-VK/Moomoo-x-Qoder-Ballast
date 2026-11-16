#!/usr/bin/env bash
# Real-data backtest on a laptop (needs internet). Run from the repo root: ./scripts/backtest_local.sh
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
[ -d .venv ] || $PY -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt yfinance
python -m ballast --data data/bars fetch --years 12          # ~160 symbols, a few minutes
python -m ballast --data data/bars check-data
mkdir -p reports/backtest
python -m ballast --data data/bars gate                          # PLAN section 5: ~3 minutes per profile
python -m ballast --data data/bars --config config/conservative.yaml gate
python -m ballast --data data/bars backtest > reports/backtest/last_run.json
echo "Gate results: reports/backtest/gate_*.json; equity curve: reports/backtest/backtest.html"
