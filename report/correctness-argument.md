# Correctness argument and executable evidence

This document states the invariants of the implementation. It is a mathematical argument about the algorithms under the stated assumptions, supplemented by executable checks. It is not a machine-checked verification of the compiler, operating system or complete C++ program.

## 1. Graph normalization

The loader reads nonnegative endpoint IDs and rejects malformed records, conflicting declarations and inputs beyond its explicit laptop limits. Each undirected pair is represented as `(min(u,v), max(u,v))`. Sorting and uniquing therefore keeps exactly one representative of every unordered input pair. A non-loop contributes two adjacency entries, and a self-loop contributes one. Prefix sums of degrees determine disjoint CSR intervals. Sorting each interval gives strictly increasing neighbor lists.

For SNAP inputs, present labels are compacted in ascending original-label order. An explicit `graphlab_vertices` declaration preserves the complete synthetic vertex universe, including isolates. The original-ID mapping is retained and source IDs are exported in both spaces. The project studies these normalized symmetric graphs, not the original directed graphs.

Evidence: `tests/check_reference.py` compares distances, normalized IDs, adjacency-entry counts and representation bytes with NetworkX on reproducible random cases, including disconnected graphs and loops. It also checks malformed records. `results/datasets/` contains the earlier independent input audits; the experiment runner verifies the two core input counts against those audits.

## 2. Codec inversion

For a block whose first neighbor is x and source is v, the first stored integer is ZigZag(x-v). For a nonnegative delta d, ZigZag(d)=2d; for negative d, ZigZag(d)=-2d-1. Parity determines the sign, so decoding uniquely recovers d and then x. With 32-bit vertex IDs, the largest encoded first delta is 2(2^32-1), which fits in 33 bits and at most five variable bytes.

Later neighbors use positive gaps. Inductively, if the previous neighbor is correct, adding the next decoded gap reconstructs the next original neighbor. Each block restarts from its source, so this argument does not depend on another block's decoder state. The first value may be zero for a self-loop; subsequent zero gaps are rejected because lists are unique.

Variable-byte coding writes seven payload bits per byte and a continuation bit. The checked decoder rejects truncation, excess continuation bytes, noncanonical encodings, range overflow and trailing bytes. Metadata validation checks list boundaries, degrees, restart order and neighbor bounds. The fast streaming decoder is used only after full validation of the immutable representation. Restart offsets are explicitly serialized as eight little-endian bytes, so the stream has no implicit structure padding.

Evidence: unit tests cover every 1–5 byte transition, extreme supported integers, negative first differences, degrees 0/1 and 255/256/257/511/512/513/4097, malformed streams, random round trips and serial compressed BFS. Every cached dataset receives a complete adjacency-by-adjacency round-trip comparison. Checked and streaming decoders must agree.

## 3. Exact partition coverage

Let m be the number of active blocks and c[0..p] the cut array. The partitioner fixes c[0]=0 and c[p]=m. Every interior cut is clamped to be at least the preceding cut and is a valid prefix index no larger than m. Hence 0=c[0]<=...<=c[p]=m.

Thread t receives the half-open interval [c[t], c[t+1]). Adjacent intervals meet at one boundary and cannot overlap; their union is [0,m). Thus every block has exactly one owner. Empty intervals are valid when there are fewer blocks than threads. Zero-total-weight inputs use monotone count-based boundaries. Overflow-safe quotient/remainder arithmetic computes each target weight.

E and B pass edge counts and encoded byte lengths, respectively, into this identical partitioner. The nearest-prefix heuristic does not guarantee optimal load balance, particularly with one indivisible dominant block. The contribution is the controlled evaluation of a cost estimate, not a claim of optimal scheduling.

Evidence: 4,000 randomized partition cases plus empty, zero, dominant and near-uint64-limit cases. An illustrative equal-edge fixture with byte weights [768,768,256,256,256,256,256,256] gives maximum assigned bytes 2048 for E and 1536 for B on two threads. This is a mechanism check, not a real-graph performance result.

## 4. Parallel BFS invariant

Assume the frontier at level l contains exactly the vertices at shortest distance l that need expansion. Initially only the source is present at distance zero. Every edge from this frontier reaches a vertex with a path of length l+1. An atomic compare-and-swap changes an undiscovered vertex's distance from the sentinel to l+1. Exactly one thread can succeed, and only that thread appends the vertex to its private next-frontier buffer.

Previously discovered vertices keep their earlier, shorter distance. Every newly reachable vertex is encountered because each current-frontier vertex task or block task is processed exactly once, according to the scheduler. The barrier after expansion completes all discoveries before buffer sizes are read. A prefix sum allocates disjoint output slices. Threads copy private buffers into those slices, then a barrier completes the writes before the frontier is swapped. Induction therefore gives the same shortest distances as serial BFS. Each vertex enters a frontier at most once, which also establishes termination.

All accesses to the shared distance state are atomic. Relaxed ordering is sufficient for claiming the distance value because graph data are immutable and no other payload is published through that atomic. OpenMP barriers publish frontier-buffer writes and protect changes to the shared level/frontier state. The preliminary relaxed read is an optimization; ownership still requires a successful compare-and-swap. Private vectors are touched only by their owning thread during expansion, then read after the barrier. The resized merged frontier uses disjoint output elements.

The same level-synchronous invariant applies to both scheduling granularities. V1 assigns frontier vertices using static scheduling; V2 assigns vertices dynamically with chunk size one. Each vertex's complete adjacency list is processed by its assigned worker, while the atomic discovery and level barriers are unchanged. Their diagnostics check each frontier-vertex task exactly once; E/D/B diagnostics check each active block exactly once.

Evidence: 2,160 repeated fixture comparisons cover V1/V2/E/D/B methods, both graph formats and 1/2/4 threads, including a fixed high-degree source. Full-graph checks compare complete distance arrays for five sources per core dataset. Every timed traversal is checked after the timer. Diagnostic traversals require every scheduled task exactly once. These checks do not replace a review of the synchronization argument.

## 5. Measurement invariants

Correctness is a prerequisite, not a performance metric. Every timed configuration processes the same normalized graph and source as its reference. E and B share block order, decoder, frontier operations and partitioner. One-thread and four-thread speedups compare the same method and representation. Serial queue-based S references remain separately labeled.

The traversal timer encloses the complete OpenMP region, canonical frontier ordering, selected vertex or block task assignment, decoding, atomic updates, merging and barriers. Weighted block prefix sums and active-block construction are included where used. It excludes file I/O, encoding, validation, state initialization and final result extraction/checking. Growth of active/frontier buffers that occurs during traversal remains in the timer. Diagnostic counters and worker clocks run separately and are never mixed into headline runtime samples.

Memory reporting separates logical graph bytes, allocated vector capacity/object sizes, source-label provenance, algorithm workspace and whole-process peak RSS. Whole-process RSS includes both graph formats and reference arrays; it does not measure isolated-format resident memory. No hardware-bandwidth inference follows from representation size alone.

## Primary attribution

The independent block-decoding idea follows J. Shun, L. Dhulipala and G. E. Blelloch, *Smaller and Faster: Parallel Processing of Compressed Graphs with Ligra+*, DCC 2015, doi:10.1109/DCC.2015.8. The codec, OpenMP BFS, partitioner, tests and experiment harness here are independently authored. Weighted scheduling is established; this study evaluates byte weighting and overhead for this implementation.
