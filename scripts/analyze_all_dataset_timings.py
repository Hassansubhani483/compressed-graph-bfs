"""Summarize a completed all-dataset five-scheduler run without discarding raw samples."""
import csv
import json
import math
import pathlib
import statistics
import sys


def geometric_mean(values):
    return math.exp(sum(math.log(value) for value in values) / len(values))


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 scripts/analyze_all_dataset_timings.py RUN_DIRECTORY")
    run = pathlib.Path(sys.argv[1]).resolve()
    manifest = json.loads((run / "manifest.json").read_text())
    datasets = list(manifest["inputs"])
    methods = ["1", "2", "E", "D", "B"]
    summary = []
    comparisons = []
    for dataset in datasets:
        with (run / dataset / "timings.csv").open() as stream:
            rows = [row for row in csv.DictReader(stream) if row["phase"] == "measured"]
        if len(rows) != 330:
            raise RuntimeError(f"{dataset}: expected 330 measured rows, found {len(rows)}")
        buckets = {}
        for row in rows:
            key = (row["format"], row["method"], int(row["threads"]), int(row["source"]))
            buckets.setdefault(key, []).append(float(row["seconds"]) * 1000)
        source_medians = {key: statistics.median(values) for key, values in buckets.items()}
        for graph_format in ["csr", "compressed"]:
            configurations = [("S", 1)] + [(method, threads) for threads in [1, 4] for method in methods]
            for method, threads in configurations:
                per_source = [
                    value for key, value in source_medians.items()
                    if key[:3] == (graph_format, method, threads)
                ]
                samples = [
                    value for key, values in buckets.items()
                    if key[:3] == (graph_format, method, threads)
                    for value in values
                ]
                summary.append({
                    "dataset": dataset,
                    "format": graph_format,
                    "method": method,
                    "threads": threads,
                    "source_geomean_median_ms": f"{geometric_mean(per_source):.6f}",
                    "source_median_min_ms": f"{min(per_source):.6f}",
                    "source_median_max_ms": f"{max(per_source):.6f}",
                    "mean_all_samples_ms": f"{statistics.mean(samples):.6f}",
                    "sample_sd_all_samples_ms": f"{statistics.stdev(samples):.6f}",
                    "min_ms": f"{min(samples):.6f}",
                    "max_ms": f"{max(samples):.6f}",
                    "samples": len(samples),
                })
        sources = sorted({key[3] for key in source_medians if key[:3] == ("compressed", "1", 4)})
        for vertex_method in ["1", "2"]:
            for block_method in ["E", "D", "B"]:
                ratios = [
                    source_medians[("compressed", vertex_method, 4, source)] /
                    source_medians[("compressed", block_method, 4, source)]
                    for source in sources
                ]
                comparisons.append({
                    "dataset": dataset,
                    "comparison": f"V{vertex_method}/{block_method}",
                    "geomean_source_median_ratio": f"{geometric_mean(ratios):.5f}",
                    "source_ratio_min": f"{min(ratios):.5f}",
                    "source_ratio_max": f"{max(ratios):.5f}",
                    "below_1_favors": f"V{vertex_method}",
                })

    for filename, rows in [
        ("summary-five-variants.csv", summary),
        ("vertex-vs-block-ratios.csv", comparisons),
    ]:
        with (run / filename).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    total = {key: sum(item[key] for item in manifest["inputs"].values())
             for key in ["measured_runs", "warmups", "diagnostic_runs", "correctness_runs"]}
    warning = "; ".join(manifest.get("resource_warnings", [])) or "none recorded"
    lines = [
        "# All-dataset BFS timing results", "",
        f"Status: `{manifest['run_status']}`. Hardware: {manifest['cpu']}; compiler: {manifest['compiler']}.",
        f"Resource warnings: {warning}.", "",
        f"Completed {total['measured_runs']} measured runs, {total['warmups']} warm-ups, "
        f"{total['diagnostic_runs']} diagnostic traversals, and {total['correctness_runs']} "
        "full distance comparisons across the six included graphs.",
        "Every measured result is checked against the serial CSR distance vector. Each matrix "
        "has three sources and five repeats per format/scheduler/thread configuration.", "",
        "## Compressed BFS at four threads", "",
        "Times are geometric means of the three source-specific medians, in milliseconds.",
        "Lower is faster; each graph has its own source set.", "",
        "| Dataset | V1 static vertex | V2 dynamic vertex | E edge blocks | D dynamic blocks | B byte blocks | Compression ratio |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for dataset in datasets:
        values = {(row["format"], row["method"], row["threads"]): row for row in summary
                  if row["dataset"] == dataset}
        meta = json.loads((run / dataset / "metadata.json").read_text())
        times = [values[("compressed", method, 4)]["source_geomean_median_ms"] for method in methods]
        ratio = meta["csr_bytes"] / meta["compressed_bytes"]
        lines.append(f"| {dataset} | " + " | ".join(times) + f" | {ratio:.3f}× |")
    lines += [
        "", "## V1/V2 versus block schedulers", "",
        "Ratios below one favor the V1/V2 scheduler named on the left; ratios above one favor the block method.", "",
        "| Dataset | Comparison | Geometric mean ratio | Source ratio range |",
        "|---|---|---:|---:|",
    ]
    for row in comparisons:
        lines.append(
            f"| {row['dataset']} | {row['comparison']} | {row['geomean_source_median_ratio']} | "
            f"{row['source_ratio_min']}–{row['source_ratio_max']} |"
        )
    lines += [
        "", "## Evidence files", "",
        "- `summary-five-variants.csv`: mean, sample standard deviation, minimum, maximum, and source-median summaries for all formats, methods, and thread counts.",
        "- `vertex-vs-block-ratios.csv`: per-dataset four-thread compressed comparisons.",
        "- `<dataset>/timings.csv`: every warm-up and measured row with source, configuration, elapsed time, reached vertices, and result hash.",
        "- `<dataset>/correctness.csv`, `diagnostics.csv`, `metadata.json`: distance checks, workload diagnostics, and graph/storage metadata.",
        "- `<dataset>-resources.csv` and `manifest.json`: resource samples, input/source hashes, and run conditions.", "",
    ]
    (run / "all-dataset-results.md").write_text("\n".join(lines))
    print(f"Wrote summaries and report for {len(datasets)} graphs to {run}")


if __name__ == "__main__":
    main()
