#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
run=${1:-$(cat results/latest-benchmark.txt)}
out="$run/${2:-auxiliary}"
mkdir -p "$out"
bash scripts/probe_perf.sh > "$out/perf-availability.log" 2>&1
perf_bin=$(find /usr/lib -maxdepth 2 -path '/usr/lib/linux-tools-*/perf' -type f | sort -V | tail -n 1)
export OMP_DYNAMIC=false OMP_PROC_BIND=true OMP_PLACES=cores
for format in csr compressed; do
    if [[ -n "$perf_bin" ]] && grep -q 'hardware_probe_exit=0' "$out/perf-availability.log"; then
        control="$out/$format-control.fifo"
        ack="$out/$format-ack.fifo"
        mkfifo "$control" "$ack"
        set +e
        timeout 90 "$perf_bin" stat --delay=-1 --control="fifo:$control,$ack" -x, -o "$out/perf-$format.csv" -e cycles:u,instructions:u,cache-references:u,cache-misses:u -- build/release/bfs_probe data/raw/web-Google.txt "$format" 276820 10 "$out/residency-$format.json" "$control" "$ack" > "$out/probe-$format.log" 2>&1
        status=$?
        set -e
        rm -- "$control" "$ack"
        if (( status != 0 )); then
            printf 'Gated perf failed with status %s; counters are unavailable.\n' "$status" >> "$out/probe-$format.log"
            build/release/bfs_probe data/raw/web-Google.txt "$format" 276820 3 "$out/residency-$format.json" >> "$out/probe-$format.log" 2>&1
        fi
    else
        build/release/bfs_probe data/raw/web-Google.txt "$format" 276820 3 "$out/residency-$format.json" > "$out/probe-$format.log" 2>&1
    fi
    cat "$out/probe-$format.log"
done
valgrind --tool=memcheck --leak-check=full --errors-for-leak-kinds=definite,indirect --error-exitcode=9 build/release/test_codec > "$out/valgrind-codec.log" 2>&1
grep -E 'PASS|ERROR SUMMARY|definitely lost|indirectly lost|All heap' "$out/valgrind-codec.log"
