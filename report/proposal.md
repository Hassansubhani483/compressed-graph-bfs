# Byte-Aware OpenMP Scheduling for Compressed Graph BFS

**Semester research proposal**  
**Selected paper:** Shun, Dhulipala and Blelloch, *Smaller and Faster: Parallel Processing of Compressed Graphs with Ligra+*, IEEE DCC 2015 [1].  
**Date:** 22 November 2026

This project will investigate whether scheduling compressed graph blocks by their encoded byte lengths improves parallel breadth-first search. An independent C++17/OpenMP implementation will compare byte-balanced, edge-balanced and dynamic block assignment on two fixed datasets. The required contribution is a controlled evaluation of byte-aware scheduling, including its load-balance benefits, scheduling overhead and limitations on a four-core laptop.

## 1. Paper Understanding

### Graph problem and research objective

The selected paper studies parallel in-memory graph processing under memory-capacity and bandwidth constraints. Graph traversals frequently fetch adjacency entries and irregularly indexed vertex state while doing relatively little arithmetic. More cores can increase contention for memory bandwidth. Compression reduces transferred adjacency data but adds decoding work; the research objective is to determine whether that trade-off can save memory while maintaining or improving parallel performance [1].

The original Ligra framework supplies vertex subsets, `vertexMap` and `edgeMap`, with sparse/dense traversal selected according to the active frontier. It simplifies shared-memory graph algorithms while allowing atomic updates where necessary [2].

### Core contribution and methodology

Ligra+ incorporates compression into Ligra without changing its application interface. Sorted adjacency lists use a signed first difference relative to the source vertex, followed by gaps between successive neighbors. Its k-bit variable-length codes allocate a continuation bit per unit: byte and nibble variants use eight- and four-bit units. Run-length byte coding groups values with equal byte widths under a shared header. Decoding occurs inside `edgeMap`, and high-degree lists can be split into independently decodable chunks [1].

### Reported results and research motivation

Ligra+ reports average graph sizes of 49–56% of the original representation, depending on the codec, and approximately 14% faster execution on average with its fastest scheme [1, p. 404]. Experiments used a 40-core machine with two-way hyper-threading, and storage measurements included vertices and edges [1, p. 409]. These aggregate results cover the paper's benchmark collection; web-Google and roadNet-CA were not included.

The central research question is **whether encoded byte counts provide a better scheduling weight than edge counts for parallel BFS on compressed graphs**. A fixed codec and block size will isolate the effect of work assignment. The proposed study uses a different representation, CSR baseline and hardware from Ligra+, requiring an independent evaluation of storage savings and traversal costs.

## 2. Selected Scope and Complexity

### Included implementation

The project implements **BFS only**, using sorted symmetric CSR and one delta/variable-byte representation. Both formats support five OpenMP schedulers: static and dynamic per-vertex scheduling (V1/V2), and edge-balanced, dynamic and byte-balanced block scheduling (E/D/B). Block size remains fixed at **T = 256 neighbors**. Serial CSR and serial compressed BFS provide correctness and runtime references. A serial encoder and reproducible benchmark harness complete the implementation.

The required experiments use web-Google and one fixed R-MAT sample at **one and four threads**. A small set of graph fixtures will test disconnected components, isolates, self-loops and codec boundaries. Existing input-audit and generator utilities will be reused, avoiding new dataset tooling.

SNAP labels will be compacted in ascending original-ID order. Directed input will undergo union symmetrization and duplicate removal; conclusions will concern the resulting graph. Synthetic input will retain all declared vertices, including isolates. Self-loops will contribute one adjacency entry, differing from the paper's loop-free assumption. CSR will use 64-bit offsets and 32-bit neighbor IDs.

### Excluded work

PageRank, other graph algorithms, parallel encoding, alternate codecs, a block-size sweep, vertex reordering, eight-thread scaling and larger generated inputs are excluded from this implementation. The project also excludes the complete Ligra interface, direction-optimizing BFS, weighted graphs, MPI, OpenCL, SIMD decoding, GPU execution, NUMA tuning and out-of-core processing. These remain future research directions rather than scheduled extensions.

### Technical difficulty and computational cost

- **Dependent decoding:** delta values require earlier decoded neighbors. Independent block restarts expose parallel work while adding metadata.
- **Irregular work:** equal edge counts can require different numbers of encoded bytes; vertex-state accesses and discovery contention introduce additional variation.
- **Parallel correctness:** competing discoveries require atomic ownership, exactly-once frontier insertion and synchronization between BFS levels.
- **Scheduling overhead:** byte-prefix construction and partitioning must save more worker time than they consume, especially for small frontiers.
- **Representation correctness:** signed first differences, overflow, malformed streams, empty lists and final partial blocks require explicit validation.

Sorting input may require O(A log A) work. Encoding and complete decoding require O(V + A) work, where V is the vertex count and A is the number of normalized adjacency entries. BFS edge processing requires O(V_r + A_r) work on the reachable subgraph. For a frontier with f vertices and m active blocks, canonical ordering adds O(f log f), while prefix construction and a monotone boundary scan add O(m + p) work for p threads. These costs, along with level barriers, remain inside traversal timing.

The difficulty lies in integrating a correct streaming decoder, concurrent BFS and a fair scheduling comparison. Restricting the algorithm, codec and experiment matrix preserves these challenges while keeping development bounded.

## 3. Proposed Contribution

### Mandatory byte-aware scheduling

**The implementation compares all five proposal schedulers.** V1/V2 schedule frontier vertices, while E/D/B schedule independently decodable blocks of at most 256 neighbors. The byte-weight hypothesis is that encoded length can estimate decoding work more accurately than edge count when variable-byte widths differ.

| Variant | Allocation rule | Experimental role |
|---|---|---|
| V1 | OpenMP static scheduling over frontier vertices | Low-overhead per-vertex reference |
| V2 | OpenMP dynamic scheduling, chunk 1, over frontier vertices | Required per-vertex dynamic baseline |
| E | Contiguous ranges balanced by edge count | Matched weighting control |
| D | OpenMP dynamic scheduling, chunk 1, over blocks | Dynamic per-block baseline |
| B | Contiguous ranges balanced by encoded bytes | Byte-aware proposed method |

For active block j, E uses its neighbor count as weight; B uses its encoded byte length, obtained from block offsets. Both variants call the same prefix-sum partitioner. With total weight W and p threads, a monotone scan selects block boundaries near the cumulative targets kW/p. Each thread receives a contiguous range. Blocks remain indivisible; empty ranges are allowed, and an empty frontier terminates BFS.

The block order, graph representation, decoder and BFS operations remain fixed. Thus, **B versus E isolates the scheduling weight**, while B versus D evaluates practical benefit over dynamic dispatch. Ordering, weight construction and partitioning costs are included in runtime. Since scheduling does not alter encoding, any storage reduction is attributable to compression, not byte-aware assignment.

### Research questions and hypotheses

1. How do per-vertex schedulers V1/V2 compare with per-block schedulers E/D/B, especially on skewed degrees?
2. Does B reduce worker imbalance relative to E when encoded widths vary?
3. Does byte balancing translate into lower end-to-end BFS time after scheduling overhead, and how does B compare with D?

Benefits are expected when byte widths vary and decoding contributes materially to worker time. Similar widths, narrow frontiers, scattered vertex accesses or atomic contention may limit improvement. Encoded-width distributions and separate worker-time measurements will test this explanation. A heterogeneous-width synthetic fixture will validate the weighting mechanism, without being used as evidence of real-graph speedup.

### Contribution relative to prior work

Building on Ligra+'s parallel block decoding [1], the contribution is an original implementation and controlled empirical study of scheduling granularity and **byte-weighted assignment for compressed BFS**. Weighted scheduling is an established concept; the study evaluates its application and overhead in this setting. Completion requires V1/V2/E/D/B, their correctness checks and the fixed experiment matrix. An unfavorable result remains informative if it identifies why byte count fails to predict total work or why scheduling overhead dominates.

## 4. Implementation Plan

### Baseline and compressed representation

Development will begin with serial CSR BFS, followed by a serial compressed implementation. All variants will share graph normalization, source vertices and BFS semantics. The encoder will remain serial throughout this project; encoding time will be measured separately.

Each block will encode its first neighbor's signed difference from the source vertex using ZigZag, followed by nonnegative neighbor gaps. Variable-byte coding will use seven payload bits and one continuation bit per byte. This layout differs from Ligra+'s sign-bit format. Wide intermediate arithmetic and explicit stream validation will reject overflow and truncated or overlong values. The decoder will process neighbors as they are recovered.

CSR representation bytes are `8(V + 1) + 4A`. Compressed representation bytes will include the encoded payload, **64-bit vertex offsets, stored degrees, every block offset/header, restart metadata and layout padding**. Scheduling descriptors, byte weights and frontier buffers will be reported separately, together with total resident memory. The same encoded representation at T = 256 will be used by every scheduler.

### OpenMP implementation

**BFS execution:** level-synchronous expansion will use atomic compare-and-swap for discovery and per-thread frontier buffers. A barrier will separate levels, and prefix-sum placement will merge local buffers into the next frontier. Shared discovery state will use consistent atomic access; each vertex will enter the frontier once.

**Work assignment:** active vertices will be ordered by source ID, with blocks ordered by their index within each vertex. V1 uses static scheduling over frontier vertices; V2 uses `schedule(dynamic, 1)` over frontier vertices. E and B will differ only in the weights supplied to the shared block partitioner. D will process the same block list using `schedule(dynamic, 1)`. One persistent OpenMP team will be used for the traversal, with the same level synchronization across methods.

**Matched CSR controls:** CSR and compressed runs use the same normalized graph and sources. V1/V2 schedule the same frontier vertices and scan each full CSR or compressed adjacency list on its assigned worker. E and B use identical logical block ranges; D uses dynamic dispatch over that same active block list. The CSR B control reuses byte lengths computed during compression. The origin, preprocessing cost and storage of these auxiliary weights will be recorded. Frontier ordering, task construction, prefix sums, assignment and frontier merging remain inside traversal timing where the selected scheduler uses them.

### Expected improvements

Ligra+'s reported size range corresponds to approximately **1.8–2.0x compression** [1, p. 404]. This provides an exploratory expectation for web-Google, subject to the different codec layout and metadata costs. Compressed BFS may be slower at one thread and approach CSR performance at four threads as adjacency traffic becomes more significant. B is expected to reduce imbalance relative to E where encoded widths vary; its end-to-end benefit depends on whether that saving exceeds partitioning overhead. The study will measure this trade-off without assuming a speedup.

### Hardware and inputs

Experiments will use a Dell Latitude 7490 with an Intel i5-8350U, **four physical cores**, eight hardware threads and approximately 8 GB host RAM. Ubuntu 24.04.4 runs under WSL2 with 3.8 GiB guest RAM. GCC 13.3.0 release builds will use C++17 and `-O3 -march=native -fopenmp`; debug builds will enable AddressSanitizer and UndefinedBehaviorSanitizer.

| Dataset | Fixed size and estimated CSR payload | Role |
|---|---|---|
| web-Google | V = 875,713; A = 8,644,102; 39.66 MiB | Primary real-world input after symmetrization |
| R-MAT, seed 42 | V = 65,536 declared; A = 955,627; 4.15 MiB | Fixed synthetic input with degree skew |

V and A are audited counts after normalization. CSR estimates use `8(V + 1) + 4A`, excluding construction buffers and algorithm state. The R-MAT sample uses edge factor 8 and fixed quadrant probabilities 0.57/0.19/0.19/0.05 [6]; declared isolates are retained. Its maximum adjacency-list length is 6,242. Both inputs are already available, and no larger dataset download is required for the core study.

### Laptop limitations

Four physical cores limit conclusions about larger parallel systems. Host RAM and WSL memory are shared resources, so their capacities are not additive; construction buffers and scheduling workspace may dominate peak memory. Laptop power and thermal behavior can affect timings. WSL does not expose thermal sensors or CPU governor control in the current setup. The selected graph payloads are modest, but peak allocation still requires measurement. Their sizes may also limit memory-bandwidth pressure and conceal compression benefits. Results will characterize this platform rather than large servers.

### Priority tiers and fallback

- **Must:** serial references, the fixed codec, all five V1/V2/E/D/B schedulers, correctness tests, the two-dataset experiment at one/four threads, full memory accounting and a reproducible report. Byte-aware scheduling remains mandatory.
- **Should:** one additional roadNet-CA source at four threads, using the same formats and five methods, to examine narrow-frontier overhead. This adds ten timed configurations.
- **Could:** one two-thread measurement point on web-Google with one declared source, using the same formats and five methods. This adds ten timed configurations without new implementation work.

PageRank, codec variants, a block-size sweep and eight-thread tests are outside all three tiers. Schedule pressure will remove only the bounded optional measurements; the byte-aware method, matched controls, correctness checks and repeat count remain part of core completion.

### Sequence and expected deliverables

| Stage | Planned work | Completion criterion |
|---|---|---|
| Groundwork completed | Toolchain, input audits and generator | Existing checks pass |
| Day 1 | CSR loading and serial BFS | Reference distances verified |
| Day 2 | Serial codec and compressed BFS | Round trips and distances match |
| Day 3 | Shared OpenMP BFS with V1/V2 and block scheduler D | Concurrent correctness and task-coverage checks pass |
| Day 4 | E/B weighting methods and diagnostics | Exact block coverage; B/E isolation verified |
| Day 5 | Fixed core benchmark matrix | Repeated timings and memory data complete |
| Days 6–7 | Analysis, report and presentation | Reproducible package and documented conclusions |

The core study is estimated at **five to seven focused working days** after completed groundwork, subject to debugging and measurement stability. Deliverables include source code, tests, a benchmark runner, README, raw CSVs, plots, a research report, attribution records and a five-minute presentation. B/E and B/D comparisons, storage costs and platform limitations will form the central results.

## 5. Evaluation Plan

### Correctness validation

- **Codec:** `decode(encode(G)) == G` will be required for both datasets. Fixtures will cover degree zero/one, signed first differences, variable byte widths, maximum-width values, malformed streams and lengths around the 256-entry boundary.
- **Scheduling coverage:** V1/V2 must process every frontier vertex exactly once; D/E/B must process every active block exactly once. E and B must not overlap and must cover all active blocks. Tests will include empty frontiers, fewer tasks than threads, uneven weights and a single dominant block. The same partitioning code will be exercised with edge and byte weights.
- **BFS:** all methods and formats must match serial CSR distances for at least five fixed-seed sources per graph. Small disconnected and isolated cases will also be checked with NetworkX. Different valid parent trees will be accepted.
- **Concurrency:** repeated one-, two- and four-thread runs on small fixtures will be combined with ASan/UBSan, a review of atomic ownership and barriers, and Valgrind where practical. These checks support correctness but cannot alone establish freedom from data races.

### Fixed experimental design

The required parallel matrix is **2 datasets × 2 formats × 5 schedulers × 2 thread counts × 3 sources = 120 configurations**. Each configuration receives one warm-up and five measured runs, producing **600 measured parallel BFS traversals**. Serial CSR and compressed references add 12 configurations and 60 measured traversals, for a core total of **660 measured runs and 132 warm-ups**. Every run completes BFS; there are no algorithm, codec or block-size sweeps.

Timing sources will be selected using a declared fixed seed from the largest connected component of each normalized graph, ensuring substantial comparable traversals. Disconnected components and isolates remain in correctness tests. Source IDs, graph hashes and all configuration values will be retained. The same sources and canonical block order will be used across methods.

On compressed input, B/E is the primary comparison and B/D the practical baseline comparison. CSR/compressed pairs at matched method and thread count isolate representation effects. Four-thread timings will also be compared with the same method's one-thread timing. No parameters will be selected using the final timing results.

Each result will include median time, interquartile range and raw samples. File I/O, graph construction, encoding and state resets will occur outside traversal timing and be measured separately where applicable. Work-list ordering, weight-prefix construction, partitioning, frontier merging and synchronization remain inside traversal timing.

### Completion and interpretation criteria

Core completion requires identical BFS distances, exact block coverage and the complete fixed comparison with metadata-inclusive memory accounting. Lower B/E and B/D runtime ratios indicate faster byte-aware traversal. Improvement will be considered convincing only when repeated timing differences exceed observed variation and diagnostic evidence supports the explanation; results within the observed spread will be treated as inconclusive. Success as a study does not require B to win on every input.

| Metric | Definition or reporting rule |
|---|---|
| Scheduling comparison | Median B time divided by E or D time, at matched graph, format, source and thread count |
| Parallel speedup | Same-format, same-method one-thread time divided by four-thread time |
| Parallel efficiency | Four-thread speedup divided by four |
| Representation effect | CSR time divided by compressed time at matched method and thread count |
| Compression ratio | Full CSR representation bytes divided by full compressed representation bytes |
| Memory and preparation | Bytes per adjacency entry, graph/workspace breakdown, peak RSS and encoding time |
| Throughput | Examined adjacency entries divided by elapsed traversal time |
| Work balance | Per-thread edges, encoded bytes and processing time; maximum/mean processing time |
| Frontier behavior | Level count and frontier-size distribution for each source |

### Diagnostics and measurement control

Separate instrumented runs will record byte-width distributions, worker processing time excluding barrier wait, scheduling time and frontier statistics. For levels with useful work, maximum/mean worker time will quantify imbalance; median and worst-level values will be reported. Diagnostics will not add per-edge counters to timed runs. Optional perf counters will provide supporting evidence, not substitute for end-to-end timings.

Experiments will run on AC power with low background load and cooling intervals between sustained batches. Configuration order will be randomized/interleaved. `OMP_PROC_BIND=true`, `OMP_PLACES=cores` and `OMP_DYNAMIC=false` will control placement and team size. Compiler flags, software versions, graph hashes and power policy will be recorded. Available host and guest memory will be checked before runs; swapping or heavy system contention will invalidate a timing batch.

The optional roadNet-CA case addresses a specific risk: SNAP reports diameter 849 [4], so hundreds of narrow BFS levels may make barrier and dispatch overhead dominant. Its runtime will be interpreted alongside observed frontier sizes. The installed perf binary supports tested counter events, but WSL timing, unavailable thermal telemetry and a single laptop limit generalization. Both gains and regressions will be reported, including cases where byte weights do not predict total processing cost.

## 6. References and Attribution

The implementation will be developed independently, with the official Ligra repository [3] serving as a reference. Its landing page and README have been consulted; no implementation source has been copied. Adapted design ideas will be credited in code comments and `ATTRIBUTION.md`, with repository revisions and applicable licenses recorded for any further source use.

The primary real-world input and optional road-network case come from SNAP [4, 5]. The R-MAT generator follows the fixed-quadrant approach associated with [6]. The inspected SNAP pages and downloaded headers did not provide explicit dataset license terms. Dataset files will remain outside Git and exported source archives. Input counts and storage estimates derive from recorded audits; traversal performance remains to be measured.

The toolchain includes Ubuntu/WSL2, GCC/OpenMP, CMake, Make, Git, Python, perf, Valgrind, GDB and htop [7, 8]. NumPy, pandas, Matplotlib and SciPy support analysis; NetworkX supports small-graph correctness checks [9]. Package versions and hashes are retained in environment records. OpenAI Codex assisted setup, code scaffolding, generator/auditor development, testing and proposal drafting [10]. Experimental results and interpretation will be documented separately from these preparatory contributions.

[1] J. Shun, L. Dhulipala, and G. E. Blelloch, "Smaller and Faster: Parallel Processing of Compressed Graphs with Ligra+," in *Proc. Data Compression Conference*, pp. 403–412, 2015, doi: [10.1109/DCC.2015.8](https://doi.org/10.1109/DCC.2015.8). [Author-hosted paper](https://www.cs.cmu.edu/~guyb/papers/SDB15.pdf).

[2] J. Shun and G. E. Blelloch, "Ligra: A Lightweight Graph Processing Framework for Shared Memory," in *Proc. PPoPP*, pp. 135–146, 2013, doi: [10.1145/2442516.2442530](https://doi.org/10.1145/2442516.2442530). [Author-hosted paper](https://www.cs.cmu.edu/~blelloch/papers/SB13.pdf).

[3] J. Shun et al., "Ligra," source repository. [Online]. Available: [github.com/jshun/ligra](https://github.com/jshun/ligra). Accessed: Nov. 22, 2026. Reference only; no implementation copied.

[4] J. Leskovec and A. Krevl, "SNAP Datasets: Stanford Large Network Dataset Collection," Jun. 2014. [Online]. Available: [SNAP collection](https://snap.stanford.edu/data/). Dataset pages: [web-Google](https://snap.stanford.edu/data/web-Google.html) and [roadNet-CA](https://snap.stanford.edu/data/roadNet-CA.html). Accessed: Nov. 22, 2026.

[5] J. Leskovec, K. Lang, A. Dasgupta, and M. Mahoney, "Community Structure in Large Networks: Natural Cluster Sizes and the Absence of Large Well-Defined Clusters," *Internet Mathematics*, vol. 6, no. 1, pp. 29–123, 2009. Source cited by the roadNet-CA and web-Google pages. [Author preprint](https://arxiv.org/abs/0810.1355).

[6] D. Chakrabarti, Y. Zhan, and C. Faloutsos, "R-MAT: A Recursive Model for Graph Mining," in *Proc. SIAM International Conference on Data Mining*, pp. 442–446, 2004, doi: [10.1137/1.9781611972740.43](https://doi.org/10.1137/1.9781611972740.43).

[7] OpenMP Architecture Review Board, "OpenMP API Specifications." [Online]. Available: [openmp.org/specifications](https://www.openmp.org/specifications/). The project's compiler advertises OpenMP 4.5 support.

[8] Free Software Foundation, "GNU Compiler Collection." [Online]. Available: [gcc.gnu.org](https://gcc.gnu.org/). Kitware, "CMake." Available: [cmake.org](https://cmake.org/). Python Software Foundation, "Python." Available: [python.org](https://www.python.org/). Versions and additional development tools are recorded in the project environment report.

[9] NumPy, pandas, Matplotlib, SciPy and NetworkX developer communities, scientific Python libraries. Official documentation: [NumPy](https://numpy.org/), [pandas](https://pandas.pydata.org/), [Matplotlib](https://matplotlib.org/), [SciPy](https://scipy.org/) and [NetworkX](https://networkx.org/).

[10] OpenAI, "Codex," AI-assisted development tool, used Nov. 22, 2026. [Online]. Available: [openai.com/codex](https://openai.com/codex/). Specific assistance is disclosed above and in the project attribution record.
