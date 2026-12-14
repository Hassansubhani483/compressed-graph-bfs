# Compressed Graph BFS

C++17/OpenMP breadth-first search with restartable compression and five scheduling policies.

## Problem and motivation

This Parallel and Distributed Computing coursework project explores c++17/OpenMP breadth-first search with restartable compression and five scheduling policies. The portfolio copy documents the implementation and its limits without claiming production readiness.

## Approach

A CSR reference checks compressed BFS distances. Static/dynamic vertex and edge/dynamic/byte-balanced block policies separate storage from scheduling.

**Stack:** C++17, OpenMP, CMake, Python, NetworkX.

## Dataset

Six graphs are described in scripts/datasets.json. Large graph inputs and offline wheels are omitted; the generator and small fixtures support correctness checks. External graphs require their original terms.

## Results

No new model metric or performance improvement is claimed. See [VALIDATION.md](VALIDATION.md) for actual checks. Original benchmark CSVs are retained under results/benchmarks/; see their accompanying caveats.

## Install and run

Run from the repository root unless the notebook instructions say otherwise. C/POSIX projects target Linux or WSL; install the compiler/development libraries required by the build file. Python projects should use a fresh virtual environment.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
```

Python requirements specify compatible ranges, not a fully pinned training environment. Only checks in VALIDATION.md have been run; full training and database integration are not implied.

## Project structure

- `.clang-format`
- `.gitignore`
- `ATTRIBUTION.md`
- `BUNDLE_MANIFEST.json`
- `CMakeLists.txt`
- `data /`
- `DEMO.md`
- `evidence /`
- `include /`
- `LICENSE`
- `plots /`
- `README.md`
- `REFERENCES.md`
- `report /`
- `requirements.in`
- `requirements.lock.txt`
- `requirements.txt`
- `results /`
- `RUN_ME_FIRST.txt`
- `RUN_PROJECT.sh`
- `scripts /`
- `SOURCE_REVISION.txt`
- `src /`
- `tests /`
- `vendor /`

## Limitations and future work

Archived six-graph measurements are exploratory: swap activity affected some graphs and power telemetry was incomplete. No universal speedup claim. Full benchmark reproduction requires acquiring data and controlling hardware conditions.

TODO: confirm exact dataset release/licensing, team contributions and any missing input files before making new empirical claims. See [AUDIT.md](AUDIT.md).

## Author and course

Hassan Subhani — BS Artificial Intelligence, FAST-NUCES. Course: Parallel and Distributed Computing; source: Google Classroom coursework/local submission copies.

[GitHub](https://github.com/Hassansubhani483) · LinkedIn: TODO — provide your verified profile URL.

Original algorithms are retained. Portfolio changes cover packaging, configuration, documentation and checks. Course scaffolding and third-party dependencies retain their original rights; MIT covers original contributions only. Existing AI-assistance disclosures are preserved where available; this portfolio cleanup was AI-assisted. TODO: confirm individual/team roles.
