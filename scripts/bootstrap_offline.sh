#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for tool in python3 cmake g++ make; do
    if ! command -v "$tool" >/dev/null; then
        echo "Missing system tool: $tool. See RUN_ME_FIRST.txt for Ubuntu prerequisites." >&2
        exit 1
    fi
done
python3 scripts/setup_offline.py
python3 scripts/verify_bundle.py --inputs-only
echo 'Offline setup complete. Python packages and datasets are ready.'
