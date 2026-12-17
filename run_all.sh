#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ -x ".venv/bin/python" ]; then
  PY=".venv/bin/python"
else
  PY="${PYTHON:-python3}"
fi

echo "[1/4] Downloading market data (SPY, ^GSPC, ^VIX, ^IRX)..."
$PY src/download_data.py

echo "[2/4] Running 16-configuration backtest, baselines, DSR, stress tests & Greek attribution..."
$PY src/run_iterations_v2.py

echo "[3/4] Generating 6 QuantCU-theme charts..."
$PY src/generate_charts_quantcu.py

echo "[4/4] Building final PDF report (TH Sarabun New 14 pt)..."
$PY src/build_report_v7_quantcu.py

echo "=== DONE: All data, backtests, charts, and PDF report reproduced ==="
