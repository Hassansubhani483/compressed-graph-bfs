# Part B — datasets, memory feasibility and original generators

**Completed November 22, 2026, Asia/Karachi.** Four SNAP datasets were downloaded,
integrity-checked and audited. Original uniform and R-MAT generators and their
tests are working. LiveJournal was deferred for memory headroom. No graph
traversal or compression performance result is claimed at this milestone.

## 1. Memory and storage recheck

The first live recheck found approximately **748 MiB free host RAM**, **3.2 GiB
available guest RAM**, unused guest swap and about **39 GiB free host SSD space**.
The saved 18:56 host snapshot recorded 756.5 MiB free; these readings fluctuate.
AC power was connected. WSL's total memory allocation remains 3.8 GiB.

The later end-to-end preflight recorded approximately 1.91 GiB free host RAM.
During the final sequential audits, saved host-free samples ranged from about
1,000 to 1,460 MiB and guest-available samples from 3,237 to 3,318 MiB. All saved
guest swap-use samples were zero. Host and guest RAM are shared resources and
must not be added together. WSL's large nominal virtual-disk capacity is not
physical free SSD space.

The auditor reserves a packed 8-byte entry per input record, one seen byte per
permitted vertex ID, and an 8-byte degree slot per actual ID-space vertex. It
sorts pairs in place and processes one graph at a time. Its conservative
preflight bound is `8*record_limit + 9*vertex_limit + 8 MiB`. Each run must fit
the 192 MiB configured audit budget; the Python driver also requires this bound
plus 288 MiB of host headroom, and plus 512 MiB of guest available memory.
These are admission checks, not an OS-enforced RSS limit.

The largest observed auditor peak RSS was **64.48 MiB**, for roadNet-CA.
RSS is measured with Linux `getrusage(RUSAGE_SELF)`. These small inspection
requirements do not establish the peak memory of the future CSR/compression
implementation. Input buffers, sorting, simultaneous representations and
algorithm workspaces must be budgeted again in Part F/G.

## 2. Downloaded datasets and verified sizes

All four selected archives total **44,830,544 bytes (44.83 MB)**. The largest
single download was 21,168,784 bytes. No download exceeded 500 MB. The script
issues HTTP HEAD before a new transfer, refuses sizes above **500,000,000 bytes**,
checks the transferred length, verifies gzip integrity through EOF, and records
SHA-256 for both archive and expanded text. It streams through 1 MiB buffers.

| Dataset | Archive bytes | Expanded text bytes | Source |
|---|---:|---:|---|
| roadNet-CA | 17,892,860 | 87,787,225 | [SNAP roadNet-CA](https://snap.stanford.edu/data/roadNet-CA.html) |
| web-Google | 21,168,784 | 75,380,115 | [SNAP web-Google](https://snap.stanford.edu/data/web-Google.html) |
| soc-Epinions1 | 1,630,437 | 5,663,083 | [SNAP Epinions](https://snap.stanford.edu/data/soc-Epinions1.html) |
| com-DBLP | 4,138,463 | 13,931,442 | [SNAP DBLP](https://snap.stanford.edu/data/com-DBLP.html) |

The expanded SNAP text totals 182,761,865 bytes. Files are in the WSL repository's
`data/raw/`; the two generated files are in `data/synthetic/`. Download/generated
data are ignored by Git and excluded from the exported source ZIP. Metadata,
hashes, CSVs, JSONs, test logs and the figure are tracked.

### Published counts and normalized adjacency counts

`E_source` follows SNAP's convention: undirected edges for roadNet-CA/DBLP,
directed edges for web-Google/Epinions. `A` is the number of stored adjacency
entries after de-duplication and symmetrization, which is the relevant count
for CSR storage. Present-vertex counts and the corresponding source edge
counts matched all four official dataset pages.

| Dataset | Present vertices | E_source | Input records | Unique undirected pairs | A |
|---|---:|---:|---:|---:|---:|
| roadNet-CA | 1,965,206 | 2,766,607 | 5,533,214 | 2,766,607 | 5,533,214 |
| web-Google | 875,713 | 5,105,039 | 5,105,039 | 4,322,051 | 8,644,102 |
| soc-Epinions1 | 75,879 | 508,837 | 508,837 | 405,740 | 811,480 |
| com-DBLP | 317,080 | 1,049,866 | 1,049,866 | 1,049,866 | 2,099,732 |

roadNet-CA already contains reverse records, despite confusing wording in its
text header. Its actual record count is twice the undirected count on the
landing page. For web-Google and Epinions, reciprocal edges collapse during
union symmetrization, so simply doubling the published E overestimates A.
None of the four downloaded files contained self-loops.

### Why LiveJournal was deferred

The [SNAP LiveJournal page](https://snap.stanford.edu/data/soc-LiveJournal1.html)
lists 4,847,571 vertices and 68,993,773 directed edges. HTTP HEAD reported an
archive of **259,619,239 bytes**; no body was downloaded. This is below the
approval threshold, but the memory decision is separate from download size.

Using the published counts and compact IDs, the original directed CSR formula
is 314,755,668 bytes. A simple symmetrization upper estimate is 590,730,760 bytes;
the actual de-duplicated symmetric size is **unverified**. An explicit symmetric
pair buffer alone can require 1,103,900,368 bytes. That buffer plus the CSR upper
estimate and one 8-byte-per-vertex cursor array totals about **1.73 GB** before
additional parsing/allocation overhead, compressed data and algorithm state.
Even a single packed raw-pair array requires 551,950,184 bytes. These estimates
leave insufficient comfortable host headroom under the observed fluctuating
memory availability. The four downloaded graphs and configurable synthetic
inputs are the smaller alternative. No large-scale scaling claim is warranted.

## 3. CSR accounting and vertex-label policy

The planned baseline uses `uint64_t` row offsets and `uint32_t` destinations:

```text
CSR array payload = 8 * (V + 1) + 4 * A bytes
```

These are exact **calculated array payloads from audited graph counts**. The
Part F CSR loader has not yet been implemented. This figure excludes C++ object
headers, spare capacity, allocator metadata, ID mapping, input buffers,
algorithm state and any simultaneous compressed representation. Measured audit
RSS is a separate quantity.

For SNAP, the planned loader will compact present IDs in ascending original-ID
order. This preserves relative label order and avoids treating label gaps as
new graph vertices; it is not the optional degree/BFS reordering experiment.
Synthetic graphs retain all explicitly declared vertices, including isolates.

| Dataset | Largest ID + 1 | Unused ID slots | Compact CSR bytes | Compact CSR MiB | Raw-ID CSR MiB | Audit peak RSS MiB |
|---|---:|---:|---:|---:|---:|---:|
| roadNet-CA | 1,971,281 | 6,075 | 37,854,512 | 36.101 | 36.147 | 64.480 |
| web-Google | 916,428 | 40,715 | 41,582,120 | 39.656 | 39.966 | 53.254 |
| soc-Epinions1 | 75,888 | 9 | 3,852,960 | 3.674 | 3.675 | 18.602 |
| com-DBLP | 425,957 | 108,877 | 10,935,576 | 10.429 | 11.260 | 18.602 |

Here 1 MiB = 1,048,576 bytes. The inspector internally uses original IDs to
count degrees, and emits both footprint formulas. In the inventory CSV,
`planned_csr_payload_bytes` selects the policy above; `csr_payload_bytes`
denotes the inspector's original-ID/declared-universe formula. The compact
SNAP footprint does not include a retained map back to original IDs.

The normalization rule keeps each undirected pair once, then stores two
adjacencies for a non-loop pair and one for a self-loop: `A = 2U - L`, where U
is unique undirected pairs and L unique loops. A retained loop therefore has
adjacency-list length one, unlike the graph-theoretic convention that counts
it twice in degree. The future loader must follow this same rule.

## 4. Original synthetic generators

`src/generate_graph.cpp` supports `--model uniform|rmat`, `--scale`,
`--edge-factor`, `--seed`, `--output`, and R-MAT probabilities `--a --b --c`.
It declares `N = 2^scale` vertices and emits `N * edge_factor` edge proposals.
The requested scale range 16..22 is supported; smaller scales enable testing.
Memory is constant with respect to graph size because output is streamed.
The default conservative output bound is 256 MiB, with host and guest disk
space checks. Existing output/partial files are not silently overwritten.

- **Uniform:** independent uniform endpoint proposals with replacement. For a
  power-of-two vertex count, masking the PRNG output is unbiased. This is not
  presented as an exact fixed-edge-count simple G(n,m) graph after deduplication.
- **R-MAT:** fixed quadrant probabilities `(0.57, 0.19, 0.19, 0.05)` by default,
  recursively selecting one bit of each endpoint per level. The model is
  attributed to Chakrabarti, Zhan and Faloutsos [25]. This implementation omits
  recursive probability noise and emits a fixed number of proposals rather
  than retrying until a requested number of unique edges exists. Later union
  symmetrization is shared with the SNAP processing policy. No Graph500
  compliance or exact power-law fit is claimed.

The PRNG is `std::mt19937_64`; conversion to a uniform binary fraction is
explicitly defined in the code. Repeated seeds produced byte-identical files
in the tested toolchain. Invalid probabilities, out-of-range scales and
oversized output requests are rejected before output creation.

Actual generated inputs use scale 16, edge factor 8, seed 42:

| Metric | Uniform | R-MAT |
|---|---:|---:|
| Declared vertices | 65,536 | 65,536 |
| Present vertices | 65,536 | 40,303 |
| Proposal records | 524,288 | 524,288 |
| Unique undirected pairs | 524,240 | 477,860 |
| Unique self-loops | 5 | 93 |
| Symmetric adjacency entries | 1,048,475 | 955,627 |
| Actual isolated vertices | 0 | 25,233 |
| Maximum adjacency-list length | 36 | 6,242 |
| Adjacency-degree coefficient of variation | 0.250099 | 5.27115 |
| CSR payload bytes (all declared vertices) | 4,718,196 | 4,346,804 |
| Text file bytes | 6,113,727 | 5,424,467 |

The R-MAT sample has substantially greater observed degree skew, which supplies
a useful controlled input for the planned degree-aware scheduling study. This
observation is not a statistical verification of a power-law distribution.
The scale-22 interface boundary was checked with zero proposals; no large-scale
generation/traversal performance result is being reported.

## 5. Verification and reproduction

The one-command offline reproduction ran successfully:

```powershell
wsl.exe -d Ubuntu-24.04 --cd /opt/codex-ligra-lab-20261122/project -- bash scripts/run_part_b.sh --offline
```

For a fresh checkout with Part A dependencies installed, omit `--offline`.
The script rechecks RAM, builds/tests the tools, fetches or hash-verifies the
four small datasets, audits one graph at a time, generates missing synthetic
files, and recreates the inventory CSV/JSON and PNG/SVG figure. Source-package
exports do not contain the raw/generated graph files.

Selected verification output:

```text
Part B dataset tools: PASS (35 subprocess checks; independent NetworkX checks)
Release CTest: 100% passed
ASan/UBSan CTest: 100% passed
Download policy: PASS
All four cached archive/text SHA-256 checks passed
All four SNAP present-vertex and source-edge counts matched
Inventory formula checks: PASS
Part B end-to-end: PASS
```

The 35 checks per build cover empty graphs, declared isolates, sparse IDs,
loops, reverse/duplicate records, random small graphs, malformed/negative/
oversized input, conflicting vertex declarations, record/memory limits,
deterministic seeds, all four extreme R-MAT quadrants, scale boundaries and
overwrite/output-size safeguards. NetworkX is used only for the small fixtures.
Downloader tests mock network responses: an over-500-MB HEAD response causes
refusal **before GET**; oversize/truncated bodies and corrupted cached files
are rejected. Actual downloaded archives also passed gzip CRC verification.

The normalized summary adds calculated compact-ID policy fields after the
end-to-end run; their formulas were checked against all six audited records.
The updated figure was regenerated and visually inspected. No traversal timing,
speedup, compression ratio or race-freedom claim follows from these checks.

Key evidence is in `results/datasets/`: `download-plan.json`, `downloads.json`,
`memory-snapshots.json`, per-graph `*.audit.json`, `dataset-summary.csv`,
`synthetic-files.json`, release/debug test logs and `end-to-end.txt`.

![Graph size and degree skew](../plots/part-b-dataset-profile.png)

## 6. Citation/licensing findings and next step

The [SNAP citation page](https://snap.stanford.edu/citing.html) supplies the
collection reference by Jure Leskovec and Andrej Krevl (June 2014). Each dataset
landing page also lists its source paper. `REFERENCES.md` now contains the
collection, dataset-specific papers/pages and the R-MAT paper in IEEE-style
entries [20]–[30]. The code uses no SNAP library implementation.

**Explicit dataset license: not stated in the inspected landing pages or
downloaded text headers.** A blanket BSD, MIT or Creative Commons license for
these datasets could not be verified. This uncertainty is recorded rather
than assigning an unsupported license. Dataset files remain local and are
excluded from the exported code/results package. Their original URLs, hashes
and citations are preserved for reproducible acquisition.

The next milestone is **Part C: read the Ligra+ and original Ligra papers and
write the verified explanation**. CSR implementation, codec tests, BFS,
PageRank and performance experiments remain for their planned later steps.
