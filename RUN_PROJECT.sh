#!/usr/bin/env bash
# Invoke with bash so Windows ZIP extraction need not preserve executable modes.
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:---test-only}
if [[ "$mode" != --test-only && "$mode" != --benchmark ]]; then
    echo 'Usage: bash RUN_PROJECT.sh [--test-only|--benchmark]' >&2
    exit 2
fi
bash scripts/bootstrap_offline.sh
if [[ "$mode" == --benchmark ]]; then
    bash scripts/run_all.sh
else
    for kind in Release Debug; do
        directory="build/${kind,,}"
        cmake -S . -B "$directory" -DCMAKE_BUILD_TYPE="$kind"
        cmake --build "$directory" --parallel 1
        ctest --test-dir "$directory" --output-on-failure
    done
fi
