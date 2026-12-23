#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PY="${PY:-.venv/bin/python}"

# 1) Download raw SPY historical EOD option chains (2008-2025) if not already present
mkdir -p data/raw_options
if [ ! -f data/raw_options/SPY_underlying.parquet ]; then
  curl -L --fail -o data/raw_options/SPY_underlying.parquet \
    "https://github.com/lambdaclass/options_portfolio_backtester/releases/download/data-v1/SPY_underlying.parquet"
fi
if [ ! -f data/raw_options/SPY_options.parquet ]; then
  curl -L --fail -o data/raw_options/SPY_options.parquet \
    "https://github.com/lambdaclass/options_portfolio_backtester/releases/download/data-v1/SPY_options.parquet"
fi

# 2) Prepare real option panel, compute daily 30D ATM IV via implied_vol_scratch, & generate 4-leg solver walkthrough
$PY src/prepare_real_options_data.py

# 3) Run 16-iteration backtest on real SPY option chains (2015-2025) + comparison vs VIX-proxy
$PY src/run_real_options_backtest.py

# 4) Generate 6 research charts and Revised PDF report
$PY src/generate_charts_real_options.py
$PY src/build_report_revised.py

echo "=== DONE: Revised Real-Options pipeline reproduced end-to-end ==="
