#!/usr/bin/env python3
"""Create the semester technical report, six-slide deck, and demo handout."""
import csv
import json
import math
import os
import pathlib
import shutil
import subprocess
import tempfile
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import uno
from com.sun.star.beans import PropertyValue
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUN = ROOT / "results/benchmarks/all-datasets-20261206T103952Z-i5-1145G7"
REPORT_MD = ROOT / "report/Final_Technical_Report.md"
REPORT_PDF = ROOT / "Final_Technical_Report.pdf"
PRESENTATION = ROOT / "Final_Presentation.pptx"
DEMO = ROOT / "DEMO.md"
CHART = ROOT / "plots/final-scheduler-comparison.png"

DATASET_INFO = {
    "web-Google": ("875,713", "8,644,102", "symmetrized web hyperlinks"),
    "R-MAT": ("65,536", "955,627", "synthetic, degree-skewed"),
    "roadNet-CA": ("1,965,206", "5,533,214", "California road network"),
    "com-DBLP": ("317,080", "2,099,732", "computer-science co-authorship"),
    "soc-Epinions1": ("75,879", "811,480", "symmetrized trust network"),
    "uniform": ("65,536", "1,048,475", "synthetic, near-uniform sampling"),
}
METHODS = ["1", "2", "E", "D", "B"]
METHOD_LABELS = {
    "1": "V1 static vertex", "2": "V2 dynamic vertex", "E": "E edge-balanced blocks",
    "D": "D dynamic blocks", "B": "B byte-balanced blocks",
}


def load_run_data():
    manifest = json.loads((RUN / "manifest.json").read_text())
    with (RUN / "summary-five-variants.csv").open() as stream:
        summaries = list(csv.DictReader(stream))
    with (RUN / "vertex-vs-block-ratios.csv").open() as stream:
        ratios = list(csv.DictReader(stream))
    return manifest, summaries, ratios


def scheduler_values(summaries):
    data = {}
    for row in summaries:
        if row["format"] == "compressed" and row["threads"] == "4" and row["method"] in METHODS:
            data.setdefault(row["dataset"], {})[row["method"]] = float(row["source_geomean_median_ms"])
    return data


def make_chart(summaries):
    values = scheduler_values(summaries)
    names = list(DATASET_INFO)
    palette = {"1": "#176B87", "2": "#64A7B2", "E": "#E3A33B", "D": "#B74D4D", "B": "#47875A"}
    fig, ax = plt.subplots(figsize=(8.6, 2.35), dpi=180)
    x = np.arange(len(names))
    width = 0.145
    for idx, method in enumerate(METHODS):
        normalized = [values[n][method] / min(values[n].values()) for n in names]
        ax.bar(x + (idx - 2) * width, normalized, width, label=method, color=palette[method])
    ax.axhline(1.0, color="#253444", linestyle="--", linewidth=0.8)
    ax.set_xticks(x, ["Google", "R-MAT", "Road", "DBLP", "Epinions", "Uniform"])
    ax.set_ylabel("Time / fastest method on that graph")
    ax.set_ylim(0.85, max(max(values[n][m] / min(values[n].values()) for m in METHODS) for n in names) * 1.12)
    ax.grid(axis="y", color="#dce4ea", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(ncol=5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.22), title="Scheduler")
    fig.tight_layout(pad=0.7)
    fig.savefig(CHART, transparent=False, facecolor="white")
    plt.close(fig)


def report_markdown(manifest, summaries, ratios):
    values = scheduler_values(summaries)
    table = ["| Dataset | V1 | V2 | E | D | B | Compression |", "|---|---:|---:|---:|---:|---:|---:|"]
    compression = {}
    for name in DATASET_INFO:
        meta = json.loads((RUN / name / "metadata.json").read_text())
        compression[name] = meta["csr_bytes"] / meta["compressed_bytes"]
        vals = values[name]
        table.append(f"| {name} | {vals['1']:.2f} | {vals['2']:.2f} | {vals['E']:.2f} | {vals['D']:.2f} | {vals['B']:.2f} | {compression[name]:.3f}× |")
    warning_text = "; ".join(manifest["resource_warnings"])
    content = f'''# Compressed Graph Traversal with Degree- and Byte-Aware OpenMP Scheduling

**PDC Semester Project — Technical Report**  
**Platform:** {manifest['cpu']}; GCC 13.3.0; Linux; OpenMP 4.5  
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

{chr(10).join(table)}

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
'''
    REPORT_MD.write_text(content)
    return content


def report_pdf(content, summaries):
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=21, leading=25, textColor=colors.HexColor("#133B55"), alignment=TA_LEFT, spaceAfter=8))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=13.2, leading=16, textColor=colors.HexColor("#176B87"), spaceBefore=5, spaceAfter=7, keepWithNext=True))
    styles.add(ParagraphStyle(name="Subsection", parent=styles["Heading3"], fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=colors.HexColor("#24485B"), spaceBefore=4, spaceAfter=5, keepWithNext=True))
    styles.add(ParagraphStyle(name="BodySmall", parent=styles["BodyText"], fontName="Helvetica", fontSize=9.35, leading=12.3, spaceAfter=6.5, alignment=TA_LEFT, textColor=colors.HexColor("#263943")))
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontName="Helvetica", fontSize=8.2, leading=10.1, spaceAfter=3, textColor=colors.HexColor("#526B78")))
    styles.add(ParagraphStyle(name="Callout", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=9.0, leading=11.8, textColor=colors.HexColor("#783F16"), backColor=colors.HexColor("#FFF2D9"), borderColor=colors.HexColor("#E5AE54"), borderWidth=0.6, borderPadding=8, spaceBefore=5, spaceAfter=8))
    doc = SimpleDocTemplate(str(REPORT_PDF), pagesize=letter, rightMargin=.68*inch, leftMargin=.68*inch, topMargin=.62*inch, bottomMargin=.62*inch, title="Compressed Graph Traversal with Degree- and Byte-Aware OpenMP Scheduling", author="PDC Semester Project")
    story = []
    body = styles["BodySmall"]
    story += [Paragraph("Compressed Graph Traversal with Degree- and Byte-Aware OpenMP Scheduling", styles["ReportTitle"]),
              Paragraph("PDC Semester Project · Technical Report · 6 December 2026", styles["Small"]), Spacer(1, 7),
              Paragraph("Abstract", styles["Section"]),
              Paragraph("Graph traversal performs little arithmetic per edge and can be limited by irregular memory traffic. This project implements a sorted CSR baseline, a streaming delta/variable-byte adjacency codec, and level-synchronous C++17/OpenMP BFS. Five policies are compared: static and dynamic per-vertex work (V1/V2), edge-balanced blocks (E), dynamic blocks (D), and encoded-byte-balanced blocks (B). The all-dataset run completed 1,980 measured traversals across six graphs. Byte-aware scheduling did not consistently beat other policies. Swap-in activity occurred during three graph runs, so runtime comparisons are exploratory.", body),
              Paragraph("1. Problem and selected paper", styles["Section"]),
              Paragraph("BFS repeatedly follows neighbor IDs and updates vertex state at irregular memory locations. Each edge requires little arithmetic, so memory capacity, cache behavior, synchronization and load imbalance can dominate. Compression can reduce adjacency storage and traffic, but decoding consumes instructions. This project asks how compression interacts with scheduling grain and whether encoded byte count estimates task cost.", body),
              Paragraph("The selected paper is Shun, Dhulipala and Blelloch’s <i>Smaller and Faster: Parallel Processing of Compressed Graphs with Ligra+</i> [1]. Ligra+ delta-encodes sorted adjacency lists and decodes neighbors during traversal; independently decodable chunks expose work within high-degree lists. Its reported aggregate gains on a 40-core system are context, not directly comparable measurements. This project independently implements its codec and BFS and copies no Ligra source.", body),
              PageBreak()]

    story += [Paragraph("2. Methodology and graph representation", styles["Section"]),
              Paragraph("Input edge lists are normalized into sorted, deduplicated symmetric CSR. SNAP labels are compacted in ascending order; web-Google and Epinions are union-symmetrized. Synthetic inputs retain declared isolates. A non-loop undirected edge contributes two adjacency entries and a retained loop one. Serial CSR queue BFS is the reference, with serial compressed BFS isolating decoding cost.", body),
              Paragraph("Each sorted adjacency list encodes a signed ZigZag first difference from its source, followed by positive gaps. Seven payload bits and a continuation bit form each variable byte. Lists use independent blocks of at most 256 neighbors; each block restarts from the source and can be decoded independently. A streaming decoder applies BFS operations as values are recovered. Compressed-size accounting includes payload, offsets, degrees and restart metadata.", body),
              Paragraph("The six evaluated graphs", styles["Subsection"])]
    data = [["Graph", "Vertices", "Adjacency entries", "Input"]]
    for name, (v, a, role) in DATASET_INFO.items():
        short_role = role.replace("symmetrized ", "sym. ").replace("synthetic, ", "synthetic ")
        data.append([name, v, a, short_role])
    table = Table(data, colWidths=[1.17*inch, .92*inch, 1.15*inch, 2.75*inch], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#176B87")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 8.0), ("LEADING", (0,0), (-1,-1), 9.6),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#EEF4F6")]),
        ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#C7D4DA")),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"), ("LEFTPADDING", (0,0), (-1,-1), 4),
        ("RIGHTPADDING", (0,0), (-1,-1), 4), ("TOPPADDING", (0,0), (-1,-1), 3),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
    ]))
    story += [table, Spacer(1, 5),
              Paragraph("CSR payload is 8(V+1)+4A bytes. The reported compression ratio is CSR bytes divided by complete compressed representation bytes; metadata is included.", styles["Small"]),
              PageBreak()]

    story += [Paragraph("3. Parallel implementation and correctness", styles["Section"]),
              Paragraph("BFS expands one frontier level at a time. Compare-and-swap claims each first discovery; the winning thread appends to its private next-frontier vector. Barriers separate expansion, prefix-sum placement and frontier swap. This preserves shortest distances and avoids non-atomic writes to shared distances.", body),
              Paragraph("Scheduling variants", styles["Subsection"])]
    sched = [
        ["Variant", "Work unit and assignment"],
        ["V1", "Static OpenMP scheduling over frontier vertices; one worker processes a vertex’s full adjacency list."],
        ["V2", "Dynamic OpenMP scheduling, chunk one, over frontier vertices."],
        ["E", "Contiguous block ranges partitioned by neighbor count."],
        ["D", "OpenMP dynamic block scheduling, chunk one."],
        ["B", "Contiguous block ranges partitioned by encoded byte length."],
    ]
    st = Table(sched, colWidths=[.78*inch, 5.21*inch], repeatRows=1)
    st.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#176B87")), ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,-1), 8.5),
        ("LEADING", (0,0), (-1,-1), 10.3), ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#EEF4F6")]),
        ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#C7D4DA")), ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("LEFTPADDING", (0,0), (-1,-1), 5), ("RIGHTPADDING", (0,0), (-1,-1), 5),
        ("TOPPADDING", (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
    ]))
    story += [st, Spacer(1, 5),
              Paragraph("E and B share canonical block order and the same prefix partitioner, changing only the weight. D is the dynamic block baseline. CSR and compressed runs use matched graph semantics.", body),
              Paragraph("Correctness and test evidence", styles["Subsection"]),
              Paragraph("• Codec tests cover complete round trips, signed first deltas, 1–5 byte widths, malformed streams, block boundaries and restarts.<br/>• V1/V2 diagnostics require every vertex task once; E/D/B diagnostics require every block once.<br/>• Release and ASan/UBSan Debug CTest suites pass 10/10 tests.<br/>• Randomized fixtures cover 2,160 repeated BFS comparisons across schedulers, formats and 1/2/4 threads, including a high-degree source.<br/>• The six full graph runs add 960 distance comparisons (160 per graph); every timed result is checked against serial CSR.", body),
              PageBreak()]

    values = scheduler_values(summaries)
    story += [Paragraph("4. Experimental design and results", styles["Section"]),
              Paragraph("For each graph, the matrix uses three fixed sources; CSR and compressed formats; serial S; V1/V2/E/D/B at one and four threads; one warm-up; and five measured repetitions per configuration. Per graph this is 330 timed runs, 66 warm-ups and 60 separate diagnostics. The full run totals 1,980 timed runs, 396 warm-ups, 360 diagnostics and 960 correctness comparisons.", body),
              Paragraph("Compressed BFS at four threads", styles["Subsection"]),
              Paragraph("Times are geometric means of the three source-specific medians, in milliseconds; lower is faster.", styles["Small"])]
    res = [["Graph", "V1", "V2", "E", "D", "B", "Ratio"]]
    for name in DATASET_INFO:
        meta = json.loads((RUN / name / "metadata.json").read_text())
        row = [name] + [f"{values[name][m]:.2f}" for m in METHODS] + [f"{meta['csr_bytes']/meta['compressed_bytes']:.2f}×"]
        res.append(row)
    rt = Table(res, colWidths=[1.02*inch, .58*inch, .58*inch, .58*inch, .58*inch, .58*inch, .75*inch], repeatRows=1)
    rt.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#176B87")), ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,-1), 8.0),
        ("LEADING", (0,0), (-1,-1), 9.6), ("ALIGN", (1,1), (-1,-1), "RIGHT"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#EEF4F6")]),
        ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#C7D4DA")), ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("LEFTPADDING", (0,0), (-1,-1), 3), ("RIGHTPADDING", (0,0), (-1,-1), 3),
        ("TOPPADDING", (0,0), (-1,-1), 3), ("BOTTOMPADDING", (0,0), (-1,-1), 3),
    ]))
    story += [rt, Spacer(1, 5),
              Paragraph("Compression ranged from 1.218× on roadNet-CA to 1.922× on R-MAT, including metadata. The chart normalizes each graph to its fastest observed scheduler.", styles["Small"]),
              Image(str(CHART), width=6.45*inch, height=1.9*inch),
              PageBreak()]

    story += [Paragraph("5. Interpretation, limitations and conclusion", styles["Section"]),
              Paragraph("V1 had the lowest aggregate time on five graphs; E was lowest on R-MAT. D was slowest in the six-graph table. Byte-aware B did not consistently win. Its encoded bytes balance part of decoding work, but bytes do not capture vertex-state access, atomic contention, frontier shape, task construction and barriers. R-MAT source-level ratios vary broadly, so small aggregate differences should not be treated as stable performance advantages.", body),
              Paragraph("Resource and scope limitations", styles["Subsection"]),
              Paragraph("The runner detected swap-in counter changes during web-Google, roadNet-CA and com-DBLP; AC telemetry was unavailable at run start. It retained the data and marked the batch complete with resource warnings. These runtimes are exploratory and should be rerun under stable, no-swap conditions on the intended presentation laptop before strong claims are made. The study uses one i5-1145G7 host and three timing sources per graph. PageRank, parallel encoding, other codecs, block-size sweeps and eight-thread BFS scaling were not implemented.", styles["Callout"]),
              Paragraph("Conclusion", styles["Subsection"]),
              Paragraph("The deliverable is an independent compressed BFS implementation and a controlled comparison of per-vertex and per-block scheduling. Compression reduced logical storage on all six graphs. The observed fastest scheduler varied by graph; byte-aware scheduling did not provide a universal speedup. The raw timing rows, correctness records, diagnostics, input hashes and resource samples are included so the results can be reproduced and interpreted with their limits.", body),
              Paragraph("Demonstration", styles["Subsection"]),
              Paragraph("Run `bash RUN_PROJECT.sh --test-only`, then a small live matrix: `build/release/graph_bench --input data/synthetic/rmat-s16-ef8-seed42.txt --name demo-rmat --output results/demo-rmat --mode core --smoke`. The output timing CSV uses method IDs 1 (V1), 2 (V2), E, D and B; choose `phase=measured` to omit warm-ups. Full instructions are in `DEMO.md`.", body),
              PageBreak()]

    story += [Paragraph("References and attribution", styles["Section"]),
              Paragraph("[1] J. Shun, L. Dhulipala, and G. E. Blelloch, “Smaller and Faster: Parallel Processing of Compressed Graphs with Ligra+,” <i>Data Compression Conference</i>, pp. 403–412, 2015, doi:10.1109/DCC.2015.8.", body),
              Paragraph("[2] J. Shun and G. E. Blelloch, “Ligra: A Lightweight Graph Processing Framework for Shared Memory,” <i>PPoPP</i>, pp. 135–146, 2013, doi:10.1145/2442516.2442530.", body),
              Paragraph("[3] J. Leskovec and A. Krevl, “SNAP Datasets: Stanford Large Network Dataset Collection,” 2014. Dataset-specific references and source pages are listed in `REFERENCES.md`.", body),
              Paragraph("[4] D. Chakrabarti, Y. Zhan, and C. Faloutsos, “R-MAT: A Recursive Model for Graph Mining,” <i>SIAM International Conference on Data Mining</i>, pp. 442–446, 2004, doi:10.1137/1.9781611972740.43.", body),
              Paragraph("[5] OpenMP Architecture Review Board, “OpenMP API Specifications,” openmp.org.", body),
              Paragraph("Attribution: no Ligra implementation code was copied. OpenAI Codex assisted with implementation, test design, execution, data analysis and document preparation; details are disclosed in `ATTRIBUTION.md`. The selected paper's compression and chunk-decoding ideas are cited; no novelty claim is made for established weighted scheduling.", body)]

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#C7D4DA"))
        canvas.line(.58*inch, .42*inch, 7.92*inch, .42*inch)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#526B78"))
        canvas.drawString(.58*inch, .27*inch, "PDC Semester Project · Compressed Graph BFS")
        canvas.drawRightString(7.92*inch, .27*inch, f"{document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def demo_file():
    DEMO.write_text("""# Live demonstration instructions\n\nRun these commands from the extracted `Byte_Aware_BFS_Complete` folder in Ubuntu 24.04:\n\n```bash\nbash RUN_PROJECT.sh --test-only\nmkdir -p results/demo-rmat\nbuild/release/graph_bench --input data/synthetic/rmat-s16-ef8-seed42.txt --name demo-rmat --output results/demo-rmat --mode core --smoke\n```\n\nThe smoke run exercises serial references and all five schedulers on CSR and compressed representations at one and four threads. It uses one source and one measured repetition per configuration, checks distances against serial CSR, and writes `results/demo-rmat/timings.csv`. If that output directory already has `metadata.json`, choose a new `--name` and output directory; the benchmark refuses to overwrite completed output.\n\nFilter the CSV to `phase=measured`. The `method` values are `1` (V1 static per-vertex), `2` (V2 dynamic per-vertex, chunk one), `E` (edge-balanced blocks), `D` (dynamic blocks, chunk one), and `B` (byte-balanced blocks). `S` is the serial reference. Filter `format` and `threads` to compare like-for-like runs.\n\nThis is a demonstration run, not the full performance experiment. The complete all-dataset raw timing tables and machine/resource caveats are under `results/benchmarks/all-datasets-20261206T103952Z-i5-1145G7/`.\n""")


def uno_prop(name, value):
    prop = PropertyValue()
    prop.Name = name
    prop.Value = value
    return prop


def uno_rgb(hex_color):
    return int(hex_color.lstrip("#"), 16)


def make_slides(values, ratios):
    profile = tempfile.mkdtemp(prefix="pdc-impress-profile-")
    profile_url = uno.systemPathToFileUrl(profile)
    command = [
        "libreoffice", "--headless", f"-env:UserInstallation={profile_url}",
        "--accept=socket,host=localhost,port=2017;urp;StarOffice.ServiceManager",
        "--norestore", "--nofirststartwizard",
    ]
    server = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        local_ctx = uno.getComponentContext()
        resolver = local_ctx.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local_ctx)
        ctx = None
        for _ in range(60):
            try:
                ctx = resolver.resolve("uno:socket,host=localhost,port=2017;urp;StarOffice.ComponentContext")
                break
            except Exception:
                time.sleep(0.5)
        if ctx is None:
            raise RuntimeError("Could not connect to LibreOffice Impress")
        desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        doc = desktop.loadComponentFromURL("private:factory/simpress", "_blank", 0, ())
        pages = doc.getDrawPages()
        first = pages.getByIndex(0)
        width = first.Width
        height = first.Height
        while pages.getCount() > 1:
            pages.remove(pages.getByIndex(pages.getCount() - 1))

        def blank_page(index):
            page = first if index == 0 else pages.insertNewByIndex(index)
            for i in range(page.getCount() - 1, -1, -1):
                page.remove(page.getByIndex(i))
            return page

        def rect(page, x, y, w, h, fill, line=None):
            shape = doc.createInstance("com.sun.star.drawing.RectangleShape")
            position = uno.createUnoStruct("com.sun.star.awt.Point")
            position.X, position.Y = x, y
            size = uno.createUnoStruct("com.sun.star.awt.Size")
            size.Width, size.Height = w, h
            shape.Position = position
            shape.Size = size
            shape.FillColor = uno_rgb(fill)
            shape.LineColor = uno_rgb(line or fill)
            page.add(shape)
            return shape

        def text(page, x, y, w, h, content, size=16, color="#173247", bold=False, font="Liberation Sans"):
            shape = doc.createInstance("com.sun.star.drawing.TextShape")
            position = uno.createUnoStruct("com.sun.star.awt.Point")
            position.X, position.Y = x, y
            shape_size = uno.createUnoStruct("com.sun.star.awt.Size")
            shape_size.Width, shape_size.Height = w, h
            shape.Position = position
            shape.Size = shape_size
            shape.TextWordWrap = True
            shape.FillStyle = uno.Enum("com.sun.star.drawing.FillStyle", "NONE")
            shape.LineStyle = uno.Enum("com.sun.star.drawing.LineStyle", "NONE")
            page.add(shape)
            shape.setString(content)
            cursor = shape.createTextCursor()
            cursor.gotoStart(False)
            cursor.gotoEnd(True)
            cursor.setPropertyValue("CharHeight", float(size))
            cursor.setPropertyValue("CharColor", uno_rgb(color))
            cursor.setPropertyValue("CharWeight", 150.0 if bold else 100.0)
            return shape

        def image(page, path, x, y, w, h):
            shape = doc.createInstance("com.sun.star.drawing.GraphicObjectShape")
            position = uno.createUnoStruct("com.sun.star.awt.Point")
            position.X, position.Y = x, y
            shape_size = uno.createUnoStruct("com.sun.star.awt.Size")
            shape_size.Width, shape_size.Height = w, h
            shape.Position = position
            shape.Size = shape_size
            page.add(shape)
            shape.GraphicURL = uno.systemPathToFileUrl(str(path))
            return shape

        def header(page, title, kicker, n):
            rect(page, 0, 0, width, 1850, "#123B55")
            text(page, 950, 250, width - 1900, 760, title, 22, "#FFFFFF", True)
            text(page, 970, 1170, width - 1940, 350, kicker.upper(), 8, "#91D8D0", True)
            text(page, 850, height - 950, width - 2600, 400,
                 "PDC Semester Project · C++17 / OpenMP · 6 December 2026", 8, "#587080")
            text(page, width - 1750, height - 950, 1200, 400, f"{n} / 6", 8, "#587080")

        # Slide 1: title and core finding.
        p = blank_page(0)
        rect(p, 0, 0, width, height, "#F3F7F8")
        rect(p, 0, 0, width, height // 3, "#123B55")
        text(p, 1550, 1700, width - 3100, 900, "COMPRESSED GRAPH\nTRAVERSAL", 30, "#FFFFFF", True)
        text(p, 1600, 5750, width - 3200, 1250,
             "Degree- and byte-aware OpenMP scheduling for Breadth-First Search", 21, "#173247", True)
        text(p, 1600, 7900, width - 3200, 1000,
             "Independent CSR and variable-byte codec implementation · Five scheduling policies · Six graphs", 13, "#3B5A6A")
        rect(p, 1600, 9350, width - 3200, 1850, "#E2F0EF")
        text(p, 1900, 9600, width - 3800, 1350,
             "Observed result: static per-vertex scheduling led on five graphs; edge-balanced blocks led on R-MAT. Swap activity affected three datasets, so the timing comparisons are exploratory.", 12, "#173247", True)
        text(p, 1600, height - 950, width - 3200, 400,
             "PDC Semester Project · Technical report and viva presentation", 8, "#587080")

        # Slide 2: problem and paper context.
        p = blank_page(1); header(p, "Why compress a graph?", "Memory traffic and decoding cost", 2)
        cards = [
            (1100, 2500, "BFS is irregular", "Each edge triggers a neighbor load and a scattered vertex-state access; arithmetic per edge is low."),
            (10000, 2500, "Compression reduces bytes", "Sorted neighbors become a first delta plus positive gaps encoded as variable bytes."),
            (18900, 2500, "Decoding costs work", "Smaller storage helps only when lower memory traffic outweighs decode and scheduling overhead."),
        ]
        for x, y, title, desc in cards:
            rect(p, x, y, 7900, 3650, "#EAF1F4")
            text(p, x+350, y+300, 7200, 1000, title, 15, "#176B87", True)
            text(p, x+350, y+1650, 7200, 1600, desc, 11, "#173247")
        text(p, 1500, 6900, width-3000, 1550,
             "Research basis: Ligra+ (Shun, Dhulipala & Blelloch, DCC 2015) established compressed graph traversal and parallel chunk decoding. This project independently evaluates scheduling grain and byte weights.", 11, "#3B5A6A")

        # Slide 3: implementation and scheduler definitions.
        p = blank_page(2); header(p, "What we implemented", "One BFS, two representations, five policies", 3)
        text(p, 1200, 2150, width-2400, 700,
             "Codec: ZigZag first difference → positive neighbor gaps → 7-bit variable bytes → independent blocks of 256.", 13, "#173247", True)
        rows = [
            ("V1", "Static per-vertex", "one worker owns a full frontier vertex"),
            ("V2", "Dynamic per-vertex", "dynamic chunk 1 over frontier vertices"),
            ("E", "Edge-balanced blocks", "contiguous ranges weighted by edge count"),
            ("D", "Dynamic blocks", "dynamic chunk 1 over active blocks"),
            ("B", "Byte-balanced blocks", "contiguous ranges weighted by encoded bytes"),
        ]
        y = 3250
        for label, name, explanation in rows:
            rect(p, 1200, y, 2400, 1030, "#176B87")
            text(p, 1370, y+220, 2000, 550, label, 18, "#FFFFFF", True)
            text(p, 3900, y+100, 5200, 760, name, 13, "#173247", True)
            text(p, 9000, y+100, 15500, 800, explanation, 11, "#3B5A6A")
            y += 1200
        text(p, 1300, 9650, width-2600, 900,
             "Parallel BFS uses level barriers, atomic compare-and-swap for first discovery, thread-local frontiers, and prefix-sum merging.", 12, "#173247")

        # Slide 4: validation and experiment.
        p = blank_page(3); header(p, "How we checked it", "Correctness before performance", 4)
        text(p, 1200, 2150, 12600, 800, "Correctness evidence", 16, "#176B87", True)
        text(p, 1400, 3050, 12600, 4000,
             "• Release and sanitizer CTest: 10/10 each\n• 2,160 randomized BFS comparisons\n• 960 full-graph distance comparisons\n• Codec round trips on all six graphs\n• Exactly-once vertex/block task checks\n• Timed results checked against serial CSR", 12, "#173247")
        rect(p, 15000, 2350, 11100, 5500, "#EAF1F4")
        text(p, 15400, 2700, 10000, 650, "Benchmark matrix", 15, "#176B87", True)
        text(p, 15400, 3550, 10000, 3650,
             "6 graphs · 2 formats\nSerial + five schedulers\n1 and 4 threads\n3 fixed sources\n1 warm-up + 5 repeats\n\n1,980 measured BFS runs", 12, "#173247")
        text(p, 1300, 8850, width-2600, 1050,
             "Hardware: i5-1145G7, 4 physical cores / 8 threads, GCC 13.3.0. The proposal’s i5-8350U was not the host available for this run.", 11, "#3B5A6A")

        # Slide 5: evidence chart.
        p = blank_page(4); header(p, "Measured scheduler times", "Compressed BFS · four threads · ms", 5)
        image(p, CHART, 900, 2250, width-1800, 6100)
        text(p, 1300, 8750, width-2600, 1250,
             "Values are geometric means of three source-specific medians. V1 was lowest on five graphs; E was lowest on R-MAT. D was slowest in all six aggregates. Swap-in counters changed during web-Google, roadNet-CA and com-DBLP, so treat the timing differences as exploratory.", 11, "#3B5A6A")

        # Slide 6: takeaways, limits, demo, attribution.
        p = blank_page(5); header(p, "Conclusion and live demo", "Results, limitations, reproducibility", 6)
        text(p, 1250, 2200, width-2500, 1050,
             "Compression reduced logical graph storage by 1.218×–1.922×, including metadata. No single scheduler won every graph. Encoded bytes balance decoding volume, but do not capture atomics, locality, frontier preparation, or barriers.", 13, "#173247", True)
        rect(p, 1250, 3900, width-2500, 2800, "#FFF2D9")
        text(p, 1600, 4250, width-3200, 2100,
             "Limits: one laptop; three sources per graph; swap activity on three graphs; AC telemetry unavailable at run start. Rerun under stable no-swap conditions before making strong performance claims. PageRank and block-size sweeps are outside scope.", 12, "#6D461A")
        text(p, 1300, 7350, width-2600, 650, "Demo commands (Ubuntu 24.04)", 14, "#176B87", True)
        text(p, 1500, 8100, width-3000, 1900,
             "bash RUN_PROJECT.sh --test-only\nmkdir -p results/demo-rmat\nbuild/release/graph_bench --input data/synthetic/rmat-s16-ef8-seed42.txt \\\n  --name demo-rmat --output results/demo-rmat --mode core --smoke", 10, "#173247", False, "Liberation Mono")
        text(p, 1300, 10600, width-2600, 650,
             "Paper: Shun et al., DCC 2015 · AI assistance disclosed in ATTRIBUTION.md · No Ligra source copied.", 8, "#587080")

        options = (
            uno_prop("FilterName", "Impress MS PowerPoint 2007 XML"),
            uno_prop("Overwrite", True),
        )
        doc.storeAsURL(uno.systemPathToFileUrl(str(PRESENTATION)), options)
        doc.close(True)
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()


def main():
    manifest, summaries, ratios = load_run_data()
    make_chart(summaries)
    content = report_markdown(manifest, summaries, ratios)
    report_pdf(content, summaries)
    demo_file()
    make_slides(scheduler_values(summaries), ratios)
    print(f"Created {REPORT_MD}, {REPORT_PDF}, {PRESENTATION}, {DEMO}")


if __name__ == "__main__":
    main()
