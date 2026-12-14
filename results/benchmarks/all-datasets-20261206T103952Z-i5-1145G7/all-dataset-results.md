# All-dataset BFS timing results

Status: `complete_with_resource_warnings`. Hardware: 11th Gen Intel(R) Core(TM) i5-1145G7 @ 2.60GHz; compiler: g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0.
Resource warnings: web-Google: swap-in/out counters changed during measurement; roadNet-CA: swap-in/out counters changed during measurement; com-DBLP: swap-in/out counters changed during measurement.

Completed 1980 measured runs, 396 warm-ups, 360 diagnostic traversals, and 960 full distance comparisons across the six included graphs.
Every measured result is checked against the serial CSR distance vector. Each matrix has three sources and five repeats per format/scheduler/thread configuration.

## Compressed BFS at four threads

Times are geometric means of the three source-specific medians, in milliseconds.
Lower is faster; each graph has its own source set.

| Dataset | V1 static vertex | V2 dynamic vertex | E edge blocks | D dynamic blocks | B byte blocks | Compression ratio |
|---|---:|---:|---:|---:|---:|---:|
| web-Google | 256.601141 | 287.234741 | 297.538862 | 320.454965 | 292.443891 | 1.258× |
| R-MAT | 15.908115 | 15.429437 | 15.263638 | 17.396845 | 15.587946 | 1.922× |
| roadNet-CA | 331.797699 | 513.654854 | 504.485557 | 657.654989 | 499.096985 | 1.218× |
| com-DBLP | 104.731879 | 106.412781 | 117.325650 | 126.628098 | 114.521568 | 1.291× |
| soc-Epinions1 | 18.923650 | 21.681597 | 21.713211 | 24.950105 | 23.381994 | 1.763× |
| uniform | 21.715980 | 24.769003 | 25.854374 | 27.054141 | 26.536968 | 1.617× |

## V1/V2 versus block schedulers

Ratios below one favor the V1/V2 scheduler named on the left; ratios above one favor the block method.

| Dataset | Comparison | Geometric mean ratio | Source ratio range |
|---|---|---:|---:|
| web-Google | V1/E | 0.86241 | 0.85873–0.86777 |
| web-Google | V1/D | 0.80074 | 0.77439–0.83264 |
| web-Google | V1/B | 0.87744 | 0.83527–0.90677 |
| web-Google | V2/E | 0.96537 | 0.95108–0.97599 |
| web-Google | V2/D | 0.89633 | 0.87402–0.93648 |
| web-Google | V2/B | 0.98219 | 0.94273–1.00315 |
| R-MAT | V1/E | 1.04222 | 0.79250–1.39486 |
| R-MAT | V1/D | 0.91443 | 0.72949–1.03257 |
| R-MAT | V1/B | 1.02054 | 0.91300–1.19271 |
| R-MAT | V2/E | 1.01086 | 0.84788–1.21009 |
| R-MAT | V2/D | 0.88691 | 0.71713–1.10472 |
| R-MAT | V2/B | 0.98983 | 0.89753–1.04428 |
| roadNet-CA | V1/E | 0.65770 | 0.64601–0.66865 |
| roadNet-CA | V1/D | 0.50452 | 0.50013–0.50932 |
| roadNet-CA | V1/B | 0.66480 | 0.65999–0.66920 |
| roadNet-CA | V2/E | 1.01818 | 1.00230–1.03468 |
| roadNet-CA | V2/D | 0.78104 | 0.77527–0.79200 |
| roadNet-CA | V2/B | 1.02917 | 1.01865–1.04506 |
| com-DBLP | V1/E | 0.89266 | 0.83845–0.94080 |
| com-DBLP | V1/D | 0.82708 | 0.80885–0.85620 |
| com-DBLP | V1/B | 0.91452 | 0.87781–0.98283 |
| com-DBLP | V2/E | 0.90699 | 0.85505–0.96101 |
| com-DBLP | V2/D | 0.84036 | 0.82622–0.86214 |
| com-DBLP | V2/B | 0.92919 | 0.89518–0.98965 |
| soc-Epinions1 | V1/E | 0.87153 | 0.65768–1.01738 |
| soc-Epinions1 | V1/D | 0.75846 | 0.70119–0.88291 |
| soc-Epinions1 | V1/B | 0.80933 | 0.69693–0.87359 |
| soc-Epinions1 | V2/E | 0.99854 | 0.90082–1.13917 |
| soc-Epinions1 | V2/D | 0.86900 | 0.68764–0.98860 |
| soc-Epinions1 | V2/B | 0.92728 | 0.85389–0.97816 |
| uniform | V1/E | 0.83993 | 0.71547–0.97046 |
| uniform | V1/D | 0.80269 | 0.76782–0.87635 |
| uniform | V1/B | 0.81833 | 0.70999–0.90147 |
| uniform | V2/E | 0.95802 | 0.85580–1.03920 |
| uniform | V2/D | 0.91553 | 0.78223–1.04824 |
| uniform | V2/B | 0.93338 | 0.84925–1.09770 |

## Evidence files

- `summary-five-variants.csv`: mean, sample standard deviation, minimum, maximum, and source-median summaries for all formats, methods, and thread counts.
- `vertex-vs-block-ratios.csv`: per-dataset four-thread compressed comparisons.
- `<dataset>/timings.csv`: every warm-up and measured row with source, configuration, elapsed time, reached vertices, and result hash.
- `<dataset>/correctness.csv`, `diagnostics.csv`, `metadata.json`: distance checks, workload diagnostics, and graph/storage metadata.
- `<dataset>-resources.csv` and `manifest.json`: resource samples, input/source hashes, and run conditions.
