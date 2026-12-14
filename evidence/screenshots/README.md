# Screenshot provenance

These JPEGs are unedited browser captures made on 3 December 2026. They supplement the original CSVs, JSON metadata and text logs; screenshots alone are not correctness proofs.

- `dashboard-overview.jpg`: the generated dashboard for completed run `results/benchmarks/core-20261203-02/`.
- `tests-summary-top.jpg`: the release and ASan/UBSan summaries extracted from the final saved CTest logs.
- `sanitizer-log.jpg`: the expanded, complete sanitizer CTest log as rendered in the evidence page. The viewport shows all ten test outcomes and the final pass summary.
- `test-evidence.html`: inspectable report containing the unchanged text of `results/implementation/tests-final-release.log` and `tests-final-debug.log`. Recreate it with `python3 scripts/render_test_evidence.py`.

The test images show saved logs rendered in a browser, not a live terminal execution. No terminal appearance, output, benchmark values or success indicators were fabricated. Original logs and reproducible commands remain the primary evidence. Seven standalone plots are available in the completed run's `plots/` directory.
