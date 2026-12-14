#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
mkdir -p "$root/results/environment"
exec > >(tee "$root/results/environment/linux-environment.txt") 2>&1
run() { printf '\n$'; printf ' %q' "$@"; printf '\n'; "$@"; }
run date -u --iso-8601=seconds
run cat /etc/os-release
run uname -a
run lscpu
run lscpu -e=CPU,CORE,SOCKET,NODE,ONLINE
run free -h
run df -h
run grep -m1 -o avx2 /proc/cpuinfo
run g++ --version
run cmake --version
run make --version
run git --version
run python3 --version
run .venv/bin/python -m pip --version
run valgrind --version
run gdb --version
run htop --version
run dpkg-query -W build-essential g++ cmake make git python3 python3-pip python3-venv linux-tools-common linux-tools-generic valgrind gdb htop
printf '\nCPU governor:\n'
if [[ -r /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor ]]; then
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
else
    printf 'Not exposed by this WSL guest; host controls CPU power policy.\n'
fi
printf '\nThermal zones:\n'
find /sys/class/thermal -maxdepth 1 -name 'thermal_zone*' -print 2>/dev/null
printf '\nAffinity:\n'
run taskset -pc "$$"
printf '\nWSL mount backing for project:\n'
run findmnt -T "$root" -o TARGET,SOURCE,FSTYPE,OPTIONS
