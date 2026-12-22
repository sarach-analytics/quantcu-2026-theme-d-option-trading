#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ -x ".venv/bin/python" ]; then
  PY=".venv/bin/python"
else
  PY="${PYTHON:-python3}"
fi

echo "[1/5] Downloading market data (SPY, ^GSPC, ^VIX, ^IRX)..."
$PY src/download_data.py

echo "[2/5] Running 16-configuration backtest, baselines, DSR, stress tests & Greek attribution..."
$PY src/run_iterations_v2.py

echo "[3/5] Generating 6 institutional research charts..."
$PY src/generate_charts_research.py

echo "[4/5] Building Final PDF report (IBM Plex Sans Thai + IBM Plex Mono)..."
$PY src/build_report_final.py

echo "[5/5] Building Interactive Presentation Deck..."
$PY src/build_interactive_deck.py

echo "=== DONE: All data, backtests, charts, Final PDF report, and Interactive Deck reproduced ==="
