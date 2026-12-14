#!/usr/bin/env bash
# Full Part B reproduction. Pass --offline to verify existing cached datasets.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
if (( $# > 1 )) || { (( $# == 1 )) && [[ "$1" != --offline ]]; }; then
    printf 'Usage: bash scripts/run_part_b.sh [--offline]\n' >&2
    exit 2
fi
mkdir -p results/datasets
exec > >(tee results/datasets/end-to-end.txt) 2>&1
python3 - <<'PY'
import json
from scripts.audit_datasets import ROOT, OUT, memory_snapshot, guard, MIB
registry=json.loads((ROOT/'scripts/datasets.json').read_text())
planned=max(8*d['record_limit'] + 9*4194304 + 8*MIB for d in registry if d['download'])
snapshot=memory_snapshot('end-to-end preflight')
(OUT/'preflight-latest.json').write_text(json.dumps(snapshot,indent=2)+'\n')
print(json.dumps(snapshot,indent=2))
guard(snapshot,planned)
PY
bash scripts/verify_part_b.sh
python3 scripts/fetch_datasets.py "$@"
python3 scripts/audit_datasets.py
OPENBLAS_NUM_THREADS=1 .venv/bin/python scripts/plot_datasets.py
printf '\nPart B end-to-end: PASS\n'
