# Measured implementation and evaluation

This report is generated from `results/benchmarks/core-20261203-02`. The core experiment completed **420 measured traversals, 84 warm-ups and 72 separate diagnostic traversals**. All timed distance vectors match the serial CSR reference. The final scope is BFS, one codec, T=256 and E/D/B scheduling.

## Correctness evidence

Both release and ASan/UBSan CTest suites pass all 10 checks. Independent NetworkX checks validate normalization and serial distances. Unit checks exercise 1–5 byte widths, signed first deltas, malformed input, independent restarts and block boundaries. Partition testing includes 4,000 randomized cases and adversarial empty/dominant-block cases. Repeated 1/2/4-thread fixtures perform 1,296 exact distance comparisons. Full datasets contribute **240 additional exact distance comparisons** and complete round trips. Diagnostic traversals check every active block is processed exactly once.

These tests are evidence, not a formal proof of an entire compiled program. The algorithm invariants and concurrency argument are in `report/correctness-argument.md`. ASan/UBSan do not detect every data race.

## Storage and input accounting

| Graph | Vertices | Adjacency entries | CSR MiB | Compressed MiB | Ratio | Distance checks |
| --- | --- | --- | --- | --- | --- | --- |
| web-Google | 875,713 | 8,644,102 | 39.656 | 31.533 | 1.258× | 100 |
| R-MAT | 65,536 | 955,627 | 4.145 | 2.157 | 1.922× | 100 |
| roadNet-CA | 1,965,206 | 5,533,214 | 36.101 | 29.644 | 1.218× | 10 |
| com-DBLP | 317,080 | 2,099,732 | 10.429 | 8.076 | 1.291× | 10 |
| soc-Epinions1 | 75,879 | 811,480 | 3.674 | 2.084 | 1.763× | 10 |
| uniform | 65,536 | 1,048,475 | 4.500 | 2.783 | 1.617× | 10 |

CSR bytes are 8(V+1)+4A. Compressed bytes include the complete byte stream, all 64-bit restart offsets, 64-bit vertex offsets, 32-bit degrees and the 4-byte block-limit parameter. There is no hidden padding inside the byte stream. Allocated capacities and C++ object overhead are recorded separately in each metadata file. The vertex-label mapping is provenance, outside both logical representations, and is separately counted.

The largest observed **whole-process peak RSS was 209.8 MiB**. This includes loading/construction, both formats, correctness reference vectors, workspace, allocator retention and diagnostics. It is not an isolated CSR-versus-compressed RSS comparison. Timings deliberately retain both immutable formats to keep paired conditions comparable. Graph representation savings do not imply the same reduction in whole-process memory.

## Required contribution: byte-aware scheduling

| Graph | Comparison at 4 threads | Geometric mean ratio | Source median ratio range | B Q3 below baseline Q1 |
| --- | --- | --- | --- | --- |
| web-Google | B/E | 1.009 | 0.916–1.162 | 0/3 |
| web-Google | B/D | 0.966 | 0.921–1.016 | 1/3 |
| R-MAT | B/E | 1.031 | 0.971–1.080 | 0/3 |
| R-MAT | B/D | 1.002 | 0.966–1.078 | 0/3 |

The last column counts descriptive separation of within-configuration interquartile ranges; it is **not a significance test**. Five repeats on one laptop cannot establish general performance superiority.

- **web-Google:** B/E = 1.009, B/D = 0.966. These are geometric means of source-specific median runtime ratios; below 1 favors B. The coefficient of variation of encoded bytes per neighbor across blocks is 0.067.
- **R-MAT:** B/E = 1.031, B/D = 1.002. These are geometric means of source-specific median runtime ratios; below 1 favors B. The coefficient of variation of encoded bytes per neighbor across blocks is 0.230.

## Parallel scaling

| Graph | Compressed method | 1-to-4-thread speedup | Four-thread efficiency |
| --- | --- | --- | --- |
| web-Google | E | 1.578× | 39.4% |
| web-Google | D | 1.532× | 38.3% |
| web-Google | B | 1.586× | 39.7% |
| R-MAT | E | 1.436× | 35.9% |
| R-MAT | D | 1.336× | 33.4% |
| R-MAT | B | 1.271× | 31.8% |

Speedup compares the same representation and method at one and four threads. Serial S references are also recorded; OpenMP one-thread timing is not interchangeable with the serial queue implementation. `representation-ratios.csv` compares CSR against compression at matched scheduler, source and thread count.

## Why results may differ

- **web-Google:** assigned-byte imbalance changes from 1.0050 (E) to 1.0001 (B), while worker-time imbalance changes from 1.099 to 1.105. Three-byte integers account for 62.8% of its adjacency values. A lower byte imbalance therefore cannot be treated as proof of a lower runtime.
- **R-MAT:** assigned-byte imbalance changes from 1.0763 (E) to 1.0009 (B), while worker-time imbalance changes from 1.147 to 1.183. Three-byte integers account for 4.8% of its adjacency values. A lower byte imbalance therefore cannot be treated as proof of a lower runtime.

Byte weighting estimates decoder work. Vertex-state accesses, cache locality and atomic contention also affect cost. B and E share canonical block ordering and the same nearest-prefix partitioner, so their difference isolates the weight. B/D compares static byte partitioning against dynamic dispatch and therefore includes different dispatch overheads.

Use the separate diagnostic figures to distinguish assigned-byte balance from observed worker-time balance. Diagnostic runs add block counters, clocks and coverage checks and are excluded from headline runtime results. Active-block creation, frontier sorting, prefix construction, partitioning, merging, barriers and OpenMP team creation are included in traversal time. Loading, encoding, validation, state initialization and final result copying/checking are excluded.

CSR B uses byte lengths computed by our codec as auxiliary weights. The reported encoding time is therefore a preprocessing cost for this control too. All matched CSR methods use the same active-block metadata construction. This baseline is designed to isolate representation and scheduling, and is not a claim to reproduce optimized Ligra.

## Auxiliary residency and counter evidence

Separate processes holding only one graph representation report graph-only resident sets of 43.71 MiB for CSR and 35.61 MiB for compression on web-Google. Construction temporaries and the other graph format are released before sampling. Runtime/allocator overhead remains in RSS. These values are distinct from peak construction RSS. Both probes verify every distance hash against the serial reference.

| Format | Traversals | Cycles/traversal | Instructions/traversal | Generic cache miss/reference ratio |
| --- | --- | --- | --- | --- |
| csr | 10 | 383896831 | 115848005 | 59.1% |
| compressed | 10 | 900566495 | 419198656 | 60.0% |

The Linux perf control FIFO enables counters only around the serial BFS wrapper, including allocation/reset and queue handling, while excluding loading, encoding, reference construction and result hashing. Counter synchronization overhead can also be counted. These auxiliary measurements are outside the main OpenMP matrix. Generic virtualized cache events are not a direct DRAM-bandwidth measurement; higher cache counts must not be presented as proof of a particular cache-level mechanism. The original failed FIFO-acknowledgment attempt is retained in auxiliary/ and must not be used; the verified retry is in auxiliary-verified/ when present.

## Reproducibility and limitations

Inputs and implementation files have SHA-256 hashes in `manifest.json`. Sources are chosen with seed 42 from the largest connected component. Configuration order is shuffled each round with seed 20261203. Every configuration has one warm-up and five measured runs. Fixed 15 ms cooling intervals occur outside timing. CPU placement uses OMP_PLACES=cores, OMP_PROC_BIND=true and OMP_DYNAMIC=false. The run records CPU topology, affinity, compiler version, available host/guest memory and one-second power/swap samples.

The runner rejects a batch if WSL swaps or AC power disconnects. This does not detect every form of host contention or thermal throttling. Four physical cores, modest inputs, WSL virtualization, no thermal telemetry and only three timing sources limit generalization. No hardware-counter-based bandwidth claim is made without a successful separate perf probe. No result has been selected by tuning the algorithm on final timings.

## Figures and raw evidence

Figures in this run's `plots/` directory: memory, runtime, scheduling-ratios, scaling, balance, byte-widths and frontiers (PNG and SVG). `summary.csv` contains 84 configuration summaries; `all-timings.csv` retains warm-up and measured samples. Per-dataset correctness, diagnostic and encoding-profile CSVs remain available. The original proposal's expected speedups were hypotheses; measured ratios above replace those expectations.
