# Attribution and originality record

## Part A — November 22, 2026

- The user specified the project scope, algorithmic plan, equipment, scheduling
  contribution and evaluation requirements in the attached task statement.
- OpenAI Codex assisted with environment inspection, package installation,
  original CMake and smoke-test code, setup/verification scripts, documentation,
  diagnosis of setup failures, and command execution. This assistance must be
  disclosed in the semester report according to the institution's rules.
- No Ligra or Ligra+ implementation has been copied, cloned or adapted in this
  milestone. The official repository has not been consulted for implementation.
- The intended later research baseline is the Ligra/Ligra+ work named by the
  user. Its algorithms and encoding ideas will receive specific citations when
  the papers are read in Part C; no novelty claim is made for those ideas.
- `src/openmp_hello.cpp` is original environment-test code. It uses standard
  OpenMP parallel, single, for and reduction constructs. It is not an adjacency
  compression implementation or a traversal benchmark.
- `tests/check_python.py` uses a four-vertex NetworkX path solely to confirm that
  the correctness-checking dependency works. NetworkX is not benchmark code.
- Microsoft WSL documentation informed the Linux-filesystem project location.
- Third-party compilers, runtime libraries, utilities and Python packages remain
  under their own licenses. Their identities, versions, artifact URLs and hashes
  are preserved in `REFERENCES.md`, `requirements.lock.txt` and
  `results/environment/`.
- No user Git identity was configured. The initial commit uses the explicit,
  repository-local AI-assistance identity `OpenAI Codex <codex@localhost>`.

At the end of Part A, no datasets had been downloaded. The Part B record below documents the later downloads and citation findings.

## Part B — November 22, 2026

- Downloaded roadNet-CA, web-Google, soc-Epinions1 and com-DBLP directly from SNAP.
  The official pages and compressed-file HTTP metadata were checked before
  transfer. Collection and dataset-specific sources are listed in REFERENCES.md.
- `dataset_audit.cpp`, `generate_graph.cpp`, the download/audit/plot scripts and
  their tests were newly authored with OpenAI Codex assistance. No repository
  implementation was cloned, copied or adapted. The Ligra repository remains
  unconsulted for implementation.
- The R-MAT recursion is attributed to Chakrabarti, Zhan and Faloutsos [25].
  Section 3.1 of the authors' paper was consulted for the model. The implementation
  uses fixed quadrant probabilities, omits recursive probability noise, emits a
  fixed number of proposals with replacement, and uses union symmetrization in
  the audit. These choices are documented; this is not an exact reproduction of
  the paper's generator or a claim to invent R-MAT.
- The uniform generator uses independently sampled endpoints. Both generators
  use the C++ standard library's `std::mt19937_64`; no PRNG implementation was copied.
- NetworkX is used only for independent correctness checks of small fixtures.
  It is not used to load or process the SNAP datasets or to generate benchmark
  inputs. Python's gzip/hashlib/urllib handle streaming I/O and integrity checks.
- The Part B figure is produced from the recorded inventory with Matplotlib;
  it contains no fabricated timings or compression results.
- Explicit dataset license text was not found on the inspected dataset pages
  or file headers. The report records this limitation. Raw data are excluded
  from Git and the distributed source snapshot; no blanket BSD/CC license is
  asserted for SNAP datasets.


## Implementation and evaluation — December 3, 2026

- The CSR loader, reference BFS, ZigZag/variable-byte codec, independent restart layout, persistent-team OpenMP BFS, E/D/B schedulers, tests, benchmark harness, analysis and reports were independently authored with OpenAI Codex assistance. No Ligra implementation was copied.
- Sorted difference encoding, decoding during traversal and independent high-degree chunks follow the Ligra+ paper. The seven-bit variable-byte layout, ZigZag first delta and restart representation here differ from the paper. Byte-weighted assignment is an application of established weighted scheduling; global algorithmic novelty is not claimed.
- NetworkX supplies an independent small-graph oracle. Matplotlib, pandas and NumPy derive figures and tables from retained measurements. GCC/libgomp implement C++17/OpenMP; ASan/UBSan and Valgrind support validation. perf supplies explicitly scoped auxiliary counters. clang-format 18 formats source code only.
- Screenshots capture the local evidence report and actual test logs. They are supporting illustrations; raw CSVs, hashes and logs are primary evidence. No screenshot, result or speedup was fabricated.
- The source snapshot before formatting is retained under evidence/measured-source/. Formatting preserved the benchmark executable .text section byte-for-byte, as recorded in results/implementation/format-equivalence.log.
- The failed low-memory preflight and failed initial perf acknowledgment attempt are retained and labeled. Only the complete resource-validated core batch and successful auxiliary retry support reported measurements.
- Codex assistance includes implementation, test design, execution, analysis, documentation and presentation preparation. This disclosure does not substitute for the group's responsibility to understand and defend the work.


## Complete offline bundle — December 6, 2026

- OpenAI Codex assisted with source-archive portability, offline setup, dependency hashing and packaging verification. The graph algorithm and the original performance measurements were unchanged.
- All six dataset files are included with their original recorded hashes and attribution. The four downloaded SNAP gzip archives are retained as provenance. Synthetic graphs retain their fixed generation parameters.
- Bundled Python wheels come from the previously recorded Python Package Index URLs. Their version, size and SHA-256 are checked against the locked manifest. Third-party license notices remain inside each wheel.
- Release and sanitizer builds were rebuilt and tested in a separate directory without a Git checkout. The test results and offline dataset/analysis checks are retained under results/bundle-verification in the complete bundle.
