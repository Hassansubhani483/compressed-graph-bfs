# Five-minute defense outline and questions

## Presentation sequence

**0:00–0:45: Problem and paper.** Explain that graph traversal often waits for memory. Ligra+ compresses sorted neighbor lists and decodes them while processing edges. Its interface and parallel chunk decoding inspired the project. The paper's 40-core results are background, not our measurements.

**0:45–1:30: Implemented scope.** Show original CSR, the variable-byte codec with independent 256-neighbor blocks and level-synchronous OpenMP BFS. Explain signed first deltas, atomics and barriers. Compare V1 static per-vertex, V2 dynamic per-vertex, and E/D/B per-block assignment. PageRank and the complete Ligra framework remain outside scope.

**1:30–2:30: Contribution and controls.** Explain why equal edge counts may have different encoded byte costs. E and B use the same partitioner with different weights; D is the dynamic baseline. The heterogeneous fixture verifies the mechanism, while real graphs determine its practical usefulness.

**2:30–3:45: Measured evidence.** Show the storage figure and scheduling-ratio plot. Compression is 1.258x on web-Google and 1.922x on R-MAT. Byte-aware scheduling balances bytes closely but does not consistently beat E or D. Report the source-specific spread rather than selecting the best run. Explain that 420 timings and 84 warm-ups use fixed sources and randomized order.

**3:45–4:30: Correctness and interpretation.** Cite independent NetworkX checks, full round trips, exact distance comparisons, 2,160 repeated fixture traversals, 240 full-graph comparisons, sanitizer tests, and exactly-once task diagnostics for vertices or blocks. Distinguish the correctness argument from tests.

**4:30–5:00: Limitations and conclusion.** Four cores and WSL limit generalization. Byte counts estimate only part of the work; locality, atomics and serial frontier preparation can dominate. The result is a reproducible explanation of the memory/time trade-off and a measured limit of byte-only cost modeling.

## Likely questions

**What is your contribution if compression and scheduling already exist?**
An independently implemented, controlled comparison of byte-weighted assignment against a matched edge-weighted method and dynamic dispatch for compressed BFS. We do not claim invention of weighted scheduling or a new graph algorithm.

**Did byte-aware scheduling win?**
Not consistently in this batch. The four-thread compressed B/E ratios are 1.009 and 1.031 for web-Google and R-MAT. B/D is 0.966 and 1.002. Variation and the three source-specific comparisons matter. We cannot support a universal speedup claim.

**What useful result did it produce?**
It distinguishes balanced encoded bytes from balanced execution time. R-MAT byte imbalance falls from roughly 1.08 to 1.00, but worker-time balance and total time do not improve consistently. That limits the usefulness of byte count as a complete cost model.

**Why did web-Google compress less than expected?**
The measurement includes all metadata. Its encoded values are mostly two or three bytes and it has many short lists with restart values. Its byte stream is about 22.54 million bytes plus about 10.53 million bytes of metadata. The proposal's 1.8–2x estimate was exploratory and came from different graphs/layouts/hardware in the paper.

**How is the comparison fair?**
The same normalized graph, source, block order, decoder and BFS semantics are used. B/E changes only the weights. All scheduling work stays in the timer. CSR controls use the same logical blocks, including byte weights obtained from compression for B; that preprocessing is disclosed.

**Can different parallel parent trees still be correct?**
Yes. We compare complete distance arrays, not arbitrary choices of parent. Atomic ownership ensures each vertex enters a frontier once, and level barriers preserve shortest distances.

**Does ASan prove there are no data races?**
No. ASan and UBSan detect classes of memory and undefined-behavior errors. Repeated runs and exactly-once coverage checks support the argument, while the atomic-access/barrier invariants explain concurrency correctness.

**What does the reported memory number include?**
Logical graph bytes include offsets, degrees and all restart headers. Workspace, allocation capacity and peak RSS are recorded separately. The main benchmark holds both formats and references; isolated-residency probes measure only one representation after construction temporaries are released.

**Why is four-thread speedup much smaller than four?**
Frontier sorting, task construction and partitioning have serial portions. Atomic contention, cache behavior, small frontiers, barriers and WSL scheduling also contribute. Four times the threads is not a guarantee of four times the speed.

**What would you do next?**
Investigate a cost model that incorporates both decoded edge work and bytes, or reduce serial task-construction overhead. Test additional graphs and hardware in a new, declared experiment. These are future directions, not claims made by this implementation.
