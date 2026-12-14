#!/usr/bin/env bash
# One-command, offline re-verification of Part A after dependencies are installed.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
mkdir -p results/environment build/direct .cache/matplotlib
exec > >(tee results/environment/verification.txt) 2>&1
export LC_ALL=C
export TZ=Asia/Karachi
export OMP_DYNAMIC=false
export OMP_PROC_BIND=true
export OMP_PLACES=cores
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export MPLCONFIGDIR="$root/.cache/matplotlib"
printf 'Part A verification only; no graph benchmark has been implemented.\n'
date --iso-8601=seconds
bash scripts/capture_environment.sh
printf '\nDirect g++ build with -fopenmp; default OpenMP thread count:\n'
g++ -std=c++17 -O3 -march=native -fopenmp src/openmp_hello.cpp -o build/direct/openmp_hello
env -u OMP_NUM_THREADS -u OMP_THREAD_LIMIT build/direct/openmp_hello
for mode in Release Debug; do
    if [[ "$mode" == Release ]]; then build_dir=build/release; else build_dir=build/debug; fi
    cmake -S . -B "$build_dir" -DCMAKE_BUILD_TYPE="$mode"
    # Limit build parallelism while Windows is low on free RAM.
    cmake --build "$build_dir" --parallel 2
    ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 \
        ctest --test-dir "$build_dir" --output-on-failure --parallel 1
done
printf '\nVerified compilation commands:\n'
cat build/release/compile_commands.json build/debug/compile_commands.json
printf '\nDebug runtime dependencies:\n'
ldd build/debug/openmp_hello
printf '\nChecking Python packages:\n'
.venv/bin/python -m pip check
.venv/bin/python tests/check_python.py
printf '\nValgrind (one thread, release executable):\n'
OMP_NUM_THREADS=1 valgrind --leak-check=full --errors-for-leak-kinds=definite,indirect \
    --error-exitcode=99 build/release/openmp_hello 1
printf '\nPerf capability probe:\n'
bash scripts/probe_perf.sh > results/environment/perf.txt 2>&1
cat results/environment/perf.txt
printf '\nPart A required build/Python/OpenMP checks: PASS\n'
printf 'Optional perf availability is recorded separately in results/environment/perf.txt.\n'
