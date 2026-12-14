#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python scripts/run_experiments.py --extended-validation "$@"
bash scripts/probe_bfs.sh
.venv/bin/python scripts/analyze_results.py "$(cat results/latest-benchmark.txt)"
