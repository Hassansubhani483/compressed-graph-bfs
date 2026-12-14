# Implementation and requirement coverage

## Implemented scope

The implementation covers BFS, one delta/variable-byte codec, T=256 and all five proposal schedulers. V1/V2 schedule frontier vertices; E/D/B schedule independently decodable blocks. PageRank, parallel encoding, a block-size sweep, reordering, SIMD, MPI and GPU execution remain excluded. The work does not recreate the full Ligra framework.

| Requirement | Implementation | Evidence |
| --- | --- | --- |
| Paper understanding | Proposal Section 1 and paper-understanding.md | Primary papers and explicit separation of published and measured results |
| Scope and complexity | Fixed BFS/codec/block-size study | This document and original proposal Section 2 |
| Scheduling comparison | V1 static vertex; V2 dynamic vertex; E edge-balanced blocks; D dynamic blocks; B byte-balanced blocks | src/bfs.cpp, tests/test_parallel.cpp, benchmark method IDs 1/2/E/D/B |
| Baseline implementation | Normalized CSR and serial queue BFS; serial compressed BFS | graph.cpp, codec.cpp, independent NetworkX comparisons |
| Parallel implementation | Persistent OpenMP team, atomic ownership, private frontier buffers, prefix merging and barriers | bfs.cpp, repeated 1/2/4-thread tests |
| Correctness | Round trips, malformed-input checks, full distance-array equality, exactly-once block coverage | CTest logs, correctness.csv, correctness-argument.md |
| Performance | Original resource-validated batch covers E/D/B; latest all-six-dataset run covers V1/V2/E/D/B with 1,980 measured traversals, flagged exploratory due to swap activity | `results/benchmarks/all-datasets-20261206T103952Z-i5-1145G7/` raw timings, report and resource manifest |
| Memory fairness | Full representation metadata, workspace and allocated-capacity accounting | metadata.json and results report |
| Explanation of outcomes | Byte widths, assigned work, worker time, frontier shape and scheduling costs | Separate diagnostics and seven generated figures |
| Reproducibility | Input/source hashes, fixed seeds, randomized round order, affinity, compiler and AC/swap checks | manifest.json, resource CSVs and scripts/run_all.sh |
| Attribution | Papers, official repository, datasets, toolchain and AI assistance | REFERENCES.md and ATTRIBUTION.md |

## File map

- `include/graph.hpp`, `src/graph.cpp`: bounded edge-list loading, ascending-ID compaction, symmetric deduplication, sorted CSR, reference BFS and largest-component selection.
- `include/codec.hpp`, `src/codec.cpp`: scalar ZigZag first deltas, positive gaps, seven-payload-bit variable bytes, 64-bit restart headers and streaming traversal.
- `include/bfs.hpp`, `src/bfs.cpp`: serial timing references, V1/V2 per-vertex and E/D/B per-block scheduling, atomic OpenMP traversal and separate diagnostic records.
- `src/graph_bench.cpp`: graph validation, fixed source selection, interleaved warm-up/timing rounds, full-array verification and CSV/JSON output.
- `scripts/run_experiments.py`: offline execution, memory/power checks, build/test evidence, hashes and per-second WSL resource monitoring.
- `scripts/run_all_dataset_timings.py`, `scripts/analyze_all_dataset_timings.py`: complete all-six-dataset timing matrix and its reproducible CSV/Markdown summary.
- `scripts/analyze_results.py`: raw-to-summary calculations, seven PNG/SVG figures and a local evidence report.
- `tests/`: independent NetworkX checks, codec boundaries, partition invariants, repeated concurrent BFS and benchmark-accounting checks.

## Computational challenge

The loader sorts canonical pairs and each adjacency list, with worst-case O(A log A) preprocessing. Encoding and complete validation require O(V+A) work. Each BFS examines every reachable adjacency entry once. At a level with f frontier vertices and m blocks, canonical sorting costs O(f log f); active-list construction and weighted partitioning cost O(m+p). Those costs remain inside timed BFS. Space includes graph arrays, distance state, frontier buffers, active-block descriptors and prefix/cut arrays.

The graph loader caps records at six million and original labels/declarations at roughly 2^22 to bound construction memory on this laptop. Raw input limits differ from normalized adjacency counts because symmetrization can produce two entries per record. The benchmark graphs satisfy these limits. Large arbitrary sparse labels or larger files require an explicit loader extension and a new memory audit.

## What makes the study defensible

The central experimental control is that B and E use the same code and differ only in weights. This is stronger evidence about the weight than comparing unrelated traversal implementations. The dynamic baseline answers a separate practical question about dispatch overhead. Diagnostic runs distinguish byte balance from actual worker-time balance instead of assuming bytes perfectly model work. A deliberately heterogeneous fixture confirms the mechanism without being presented as evidence of real-data speedup.

The project treats regressions as results. Storage savings come from the codec, not the scheduler. Hardware is one four-core laptop; results cannot demonstrate server-scale scalability or a globally novel scheduling algorithm. Complete raw measurements and a deterministic analysis make each reported number inspectable.
