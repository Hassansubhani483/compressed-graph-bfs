#!/usr/bin/env bash
# Hardware-counter availability is observational; never change kernel policy.
set -uo pipefail
printf 'perf_event_paranoid=%s\n' "$(cat /proc/sys/kernel/perf_event_paranoid)"
printf '\nDefault launcher:\n'
perf --version
launcher_status=$?
perf_bin=""
if (( launcher_status == 0 )); then
    perf_bin=$(command -v perf)
else
    mapfile -t candidates < <(find /usr/lib -maxdepth 2 -path '/usr/lib/linux-tools-*/perf' -type f 2>/dev/null | sort -V)
    if (( ${#candidates[@]} > 0 )); then
        perf_bin=${candidates[-1]}
    fi
fi
if [[ -z "$perf_bin" ]]; then
    printf '\nNo usable perf binary found. Cache-miss measurements unavailable.\n'
    exit 0
fi
printf '\nSelected binary: %s\n' "$perf_bin"
"$perf_bin" --version
printf '\nSoftware event probe:\n'
"$perf_bin" stat -e task-clock -- sleep 0.1
printf 'software_probe_exit=%s\n' "$?"
printf '\nHardware event probe (user space only):\n'
"$perf_bin" stat -e cycles:u,instructions:u,cache-references:u,cache-misses:u -- sleep 0.1
printf 'hardware_probe_exit=%s\n' "$?"
printf '\nMissing hardware events must be reported as unavailable, never as zero.\n'
