#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
mkdir -p results/datasets
exec > >(tee results/datasets/tool-verification.txt) 2>&1
export LC_ALL=C OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for mode in Release Debug; do
    if [[ "$mode" == Release ]]; then directory=build/release; else directory=build/debug; fi
    cmake -S . -B "$directory" -DCMAKE_BUILD_TYPE="$mode"
    cmake --build "$directory" --parallel 1 --target dataset_audit generate_graph
    ctest --test-dir "$directory" --output-on-failure -R '^dataset_tools$'
    cp "$directory/Testing/Temporary/LastTest.log" "results/datasets/${mode,,}-tests.txt"
done
python3 tests/check_download_policy.py
printf '\nPart B release + ASan/UBSan dataset-tool checks: PASS\n'
