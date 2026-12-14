# Compressed Graph Traversal with Degree- and Byte-Aware OpenMP Scheduling

**PDC Semester Project — Technical Report**  
**Platform:** 11th Gen Intel(R) Core(TM) i5-1145G7 @ 2.60GHz; GCC 13.3.0; Linux; OpenMP 4.5  
**Run:** `results/benchmarks/all-datasets-20261206T103952Z-i5-1145G7/`

## Abstract

Graph traversal performs little arithmetic per edge and can be limited by irregular memory traffic. This project implements a sorted CSR baseline, a streaming delta/variable-byte adjacency codec, and level-synchronous C++17/OpenMP breadth-first search (BFS). Five policies are compared: static and dynamic per-vertex work (V1/V2), edge-balanced blocks (E), dynamic blocks (D), and encoded-byte-balanced blocks (B). The all-dataset run completed 1,980 measured traversals across six graphs. Byte-aware scheduling did not consistently beat other policies; static per-vertex scheduling had the lowest four-thread aggregate on five graphs, while E was lowest on R-MAT. Swap-in activity occurred during three dataset runs, so these performance comparisons are exploratory.

## 1. Problem and selected paper

Graph BFS repeatedly follows neighbor IDs and updates vertex state at irregular memory locations. Each edge requires little arithmetic, so memory capacity, cache behavior, synchronization and load imbalance can dominate. Compression can reduce adjacency storage and memory traffic, but decoding consumes instructions. The project asks how this trade-off interacts with scheduling grain and whether encoded byte count is a useful estimate of per-task cost.

The selected paper is Shun, Dhulipala and Blelloch's *Smaller and Faster: Parallel Processing of Compressed Graphs with Ligra+* [1]. Ligra+ delta-encodes sorted adjacency lists and decodes neighbors during traversal; independently decodable chunks expose work within high-degree lists. The paper reports aggregate storage and performance gains on a 40-core system, but those results are not directly comparable to this project: the codec layout, framework, hardware, compiler, inputs and scheduling experiments differ. This project independently implements its codec and BFS; it does not copy the Ligra source.

## 2. Methodology and graph representation

Input edge lists are normalized into sorted, deduplicated symmetric CSR. Present SNAP labels are compacted in ascending order; directed web-Google and Epinions inputs are union-symmetrized. Synthetic inputs retain declared isolated vertices. A non-loop undirected edge contributes two adjacency entries and a retained loop one. The serial CSR queue BFS is the reference. A serial compressed BFS isolates decoding cost.

Each vertex's sorted neighbors are encoded as a signed ZigZag first difference from the source, followed by positive gaps. Seven payload bits and a continuation bit form each variable byte. Lists are divided into blocks of at most 256 neighbors; every block restarts from the source vertex, so blocks decode independently. The streaming decoder applies BFS operations as values are recovered rather than materializing full lists. The logical compressed-size accounting includes payload, vertex offsets, degrees and restart metadata. Ratios below are CSR bytes divided by complete compressed bytes.

| Graph | Vertices | Adjacency entries | Input role |
|---|---:|---:|---|
| web-Google | 875,713 | 8,644,102 | Symmetrized web hyperlinks |
| R-MAT | 65,536 | 955,627 | Synthetic degree-skewed graph |
| roadNet-CA | 1,965,206 | 5,533,214 | California road network |
| com-DBLP | 317,080 | 2,099,732 | Co-authorship graph |
| soc-Epinions1 | 75,879 | 811,480 | Symmetrized trust network |
| Uniform | 65,536 | 1,048,475 | Synthetic uniform-sampling control |

## 3. Parallel implementation and scheduling variants

BFS expands one frontier level at a time. A compare-and-swap claims the first discovery of each vertex; the winner appends it to a thread-local next-frontier vector. Barriers separate expansion, prefix-sum placement and frontier swap. This preserves shortest distances and avoids concurrent non-atomic distance updates.

| Variant | Work unit and assignment |
|---|---|
| V1 | Static OpenMP scheduling over frontier vertices; one worker processes a vertex's full adjacency list |
| V2 | Dynamic OpenMP scheduling, chunk one, over frontier vertices |
| E | Contiguous block ranges partitioned by neighbor count |
| D | OpenMP dynamic block scheduling, chunk one |
| B | Contiguous block ranges partitioned by encoded byte length |

E and B use the same canonical block order and prefix partitioner, changing only the weight. D provides a dynamic block baseline. CSR and compressed formats use matched graph semantics. The experiment uses serial CSR and compressed references plus all five parallel policies.

## 4. Correctness and experimental design

Codec validation checks complete round trips, signed first deltas, 1–5 byte widths, malformed input, block boundaries and independent restarts. Parallel correctness compares full distance vectors with serial CSR. V1/V2 diagnostics require each active vertex task exactly once; E/D/B diagnostics require each active block exactly once. Release and ASan/UBSan Debug CTest suites each pass 10/10 tests. The randomized fixture suite covers 2,160 repeated BFS comparisons across methods, formats and 1/2/4 threads, including a high-degree source.

For each of six graphs, the benchmark uses three fixed sources, both CSR and compressed representations, serial S, all five policies at one and four threads, one warm-up and five measured repetitions per configuration. That gives 330 measured runs and 66 warm-ups per graph. Every timed output is checked against the serial reference. Separate diagnostics contribute 60 traversals per graph; full graph correctness contributes 160 distance comparisons per graph. Totals are 1,980 measured runs, 396 warm-ups, 360 diagnostics and 960 full distance comparisons.

The host exposed four physical cores and eight hardware threads. OpenMP placement was pinned to cores, dynamic teams disabled, and GCC 13.3.0 used for the C++17 build. Resource sampling recorded AC and swap status. The available host was an Intel i5-1145G7, not the i5-8350U listed in the original proposal.

## 5. Results, interpretation and limitations

Table times are geometric means of three source-specific medians for compressed BFS at four threads, in milliseconds. Lower is faster.

| Dataset | V1 | V2 | E | D | B | Compression |
|---|---:|---:|---:|---:|---:|---:|
| web-Google | 256.60 | 287.23 | 297.54 | 320.45 | 292.44 | 1.258× |
| R-MAT | 15.91 | 15.43 | 15.26 | 17.40 | 15.59 | 1.922× |
| roadNet-CA | 331.80 | 513.65 | 504.49 | 657.65 | 499.10 | 1.218× |
| com-DBLP | 104.73 | 106.41 | 117.33 | 126.63 | 114.52 | 1.291× |
| soc-Epinions1 | 18.92 | 21.68 | 21.71 | 24.95 | 23.38 | 1.763× |
| uniform | 21.72 | 24.77 | 25.85 | 27.05 | 26.54 | 1.617× |

Compression ranged from 1.218× on roadNet-CA to 1.922× on R-MAT, including metadata. V1 had the lowest aggregate time on five graphs; E was lowest on R-MAT. D was slowest in the table for all six graphs. V2 was close to E/B on several graphs. These are descriptive comparisons of three sources on one machine, not statistical significance tests. Source-specific ratios are retained in `vertex-vs-block-ratios.csv`.

Byte weighting did not consistently win. It balances encoded byte totals, but bytes only approximate decode work; atomics, vertex-state access, frontier shape, task construction and barriers also affect elapsed time. The measured data cannot establish a universal scheduling rule or explain every difference causally.

**Resource warning:** the runner detected changes in swap-in counters during web-Google, roadNet-CA and com-DBLP. It retained all samples and marked the batch `complete_with_resource_warnings`. AC telemetry was unavailable at the start of the run. Treat the measured runtimes as exploratory; rerun under stable, no-swap conditions on the intended presentation laptop before making strong performance claims. Results are limited to one laptop and three sources per graph. Eight-thread BFS scaling, PageRank, parallel encoding, codec variants and block-size sweeps were outside this study.

## Conclusion

The project delivers an independently implemented compressed BFS system and a controlled five-policy comparison. Compression reduced logical representation size on all six graphs. Static per-vertex work was fastest in five observed aggregates; R-MAT slightly favored edge-balanced blocks. Byte-aware scheduling was not a consistent runtime winner. The clearest conclusion is that scheduler performance depends on graph structure and measurement conditions, so the saved raw samples and resource records are essential to interpreting the results.

## Reproducible demonstration

After extracting the source package in Ubuntu 24.04, build and run a quick R-MAT demo:

```bash
bash RUN_PROJECT.sh --test-only
mkdir -p results/demo-rmat
build/release/graph_bench --input data/synthetic/rmat-s16-ef8-seed42.txt --name demo-rmat --output results/demo-rmat --mode core --smoke
```

The `method` column in `results/demo-rmat/timings.csv` identifies V1 (`1`), V2 (`2`), E, D and B; filter `phase=measured` to exclude warm-ups. Full raw measurements for this report are in the all-dataset run directory cited above.

## References and attribution

[1] J. Shun, L. Dhulipala, and G. E. Blelloch, “Smaller and Faster: Parallel Processing of Compressed Graphs with Ligra+,” *Data Compression Conference*, pp. 403–412, 2015, doi:10.1109/DCC.2015.8.  
[2] J. Shun and G. E. Blelloch, “Ligra: A Lightweight Graph Processing Framework for Shared Memory,” *PPoPP*, pp. 135–146, 2013, doi:10.1145/2442516.2442530.  
[3] J. Leskovec and A. Krevl, “SNAP Datasets: Stanford Large Network Dataset Collection,” 2014; dataset-specific sources are listed in `REFERENCES.md`.  
[4] D. Chakrabarti, Y. Zhan, and C. Faloutsos, “R-MAT: A Recursive Model for Graph Mining,” *SIAM International Conference on Data Mining*, pp. 442–446, 2004, doi:10.1137/1.9781611972740.43.  
[5] OpenMP Architecture Review Board, “OpenMP API Specifications,” openmp.org.  

No Ligra code was copied. OpenAI Codex assisted with implementation, testing, benchmark execution, analysis and document preparation; this assistance is disclosed in `ATTRIBUTION.md`.
