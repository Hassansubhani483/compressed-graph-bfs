# Live demonstration instructions

Run these commands from the extracted `Byte_Aware_BFS_Complete` folder in Ubuntu 24.04:

```bash
bash RUN_PROJECT.sh --test-only
mkdir -p results/demo-rmat
build/release/graph_bench --input data/synthetic/rmat-s16-ef8-seed42.txt --name demo-rmat --output results/demo-rmat --mode core --smoke
```

The smoke run exercises serial references and all five schedulers on CSR and compressed representations at one and four threads. It uses one source and one measured repetition per configuration, checks distances against serial CSR, and writes `results/demo-rmat/timings.csv`. If that output directory already has `metadata.json`, choose a new `--name` and output directory; the benchmark refuses to overwrite completed output.

Filter the CSV to `phase=measured`. The `method` values are `1` (V1 static per-vertex), `2` (V2 dynamic per-vertex, chunk one), `E` (edge-balanced blocks), `D` (dynamic blocks, chunk one), and `B` (byte-balanced blocks). `S` is the serial reference. Filter `format` and `threads` to compare like-for-like runs.

This is a demonstration run, not the full performance experiment. The complete all-dataset raw timing tables and machine/resource caveats are under `results/benchmarks/all-datasets-20261206T103952Z-i5-1145G7/`.
