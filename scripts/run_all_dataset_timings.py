"""Run the full five-scheduler matrix on every bundled graph and retain resource evidence."""
import csv
import datetime
import hashlib
import json
import os
import pathlib
import platform
import subprocess
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATASETS = [
    ("web-Google", "data/raw/web-Google.txt"),
    ("R-MAT", "data/synthetic/rmat-s16-ef8-seed42.txt"),
    ("roadNet-CA", "data/raw/roadNet-CA.txt"),
    ("com-DBLP", "data/raw/com-dblp.ungraph.txt"),
    ("soc-Epinions1", "data/raw/soc-Epinions1.txt"),
    ("uniform", "data/synthetic/uniform-s16-ef8-seed42.txt"),
]
ENV = os.environ.copy()
ENV.update({
    "OMP_DYNAMIC": "false",
    "OMP_PROC_BIND": "true",
    "OMP_PLACES": "cores",
    "OMP_NUM_THREADS": "4",
})


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot():
    mem = {}
    for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        if key in {"MemAvailable", "SwapTotal", "SwapFree"}:
            mem[key] = int(value.split()[0])
    vm = {}
    for line in pathlib.Path("/proc/vmstat").read_text().splitlines():
        key, value = line.split()
        if key in {"pswpin", "pswpout"}:
            vm[key] = int(value)
    supplies = list(pathlib.Path("/sys/class/power_supply").glob("*/online"))
    return {
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "available_kib": mem["MemAvailable"],
        "swap_used_kib": mem["SwapTotal"] - mem["SwapFree"],
        **vm,
        "ac_online": any(p.read_text().strip() == "1" for p in supplies),
        "load1": os.getloadavg()[0],
    }


def main():
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "results" / "benchmarks" / f"all-datasets-{stamp}-i5-1145G7"
    out.mkdir(parents=True, exist_ok=False)
    manifest = {
        "started_utc": stamp,
        "run_status": "in_progress",
        "platform": platform.platform(),
        "cpu": subprocess.check_output(
            "lscpu | sed -n 's/^Model name:[[:space:]]*//p'", shell=True, text=True
        ).strip(),
        "compiler": subprocess.check_output(["g++", "--version"], text=True).splitlines()[0],
        "source_revision": (ROOT / "SOURCE_REVISION.txt").read_text().strip(),
        "environment": {key: ENV[key] for key in
                        ["OMP_DYNAMIC", "OMP_PROC_BIND", "OMP_PLACES", "OMP_NUM_THREADS"]},
        "matrix": "6 graphs x 2 formats x (serial + 5 schedulers at 1/4 threads) x 3 sources x 5 repeats",
        "scheduler_map": {
            "S": "serial reference", "1": "V1 static per-vertex", "2": "V2 dynamic per-vertex, chunk 1",
            "E": "edge-balanced blocks", "D": "dynamic blocks, chunk 1", "B": "byte-balanced blocks",
        },
        "resource_policy": "Record AC and swap telemetry; do not abort on swap counter changes. Any swap activity is flagged and results are exploratory.",
        "power_telemetry": "unavailable/offline" if not snapshot()["ac_online"] else "AC online",
        "inputs": {},
        "resource_warnings": [],
    }
    manifest_path = out / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    (out / "lscpu.txt").write_text(subprocess.check_output(["lscpu"], text=True))
    (out / "compiler.txt").write_text(subprocess.check_output(["g++", "--version"], text=True))
    manifest["source_sha256"] = {
        str(path.relative_to(ROOT)): sha256(path)
        for folder in ["src", "include", "tests", "scripts"]
        for path in (ROOT / folder).glob("*") if path.is_file()
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    for name, relative in DATASETS:
        input_path = ROOT / relative
        if not input_path.is_file():
            raise FileNotFoundError(f"Missing cached dataset {input_path}; no downloads attempted")
        before = snapshot()
        entry = {
            "file": relative,
            "sha256": sha256(input_path),
            "bytes": input_path.stat().st_size,
            "before": before,
        }
        manifest["inputs"][name] = entry
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        samples = []
        stop_monitor = threading.Event()

        def monitor():
            while not stop_monitor.is_set():
                samples.append(snapshot())
                stop_monitor.wait(1)

        monitor_thread = threading.Thread(target=monitor, daemon=True)
        monitor_thread.start()
        log_path = out / f"{name}.log"
        command = [
            str(ROOT / "build" / "release" / "graph_bench"),
            "--input", relative, "--name", name,
            "--output", str(out / name), "--mode", "core",
        ]
        print(f"=== START {name} ===", flush=True)
        started = time.monotonic()
        try:
            with log_path.open("w") as log:
                process = subprocess.Popen(
                    command, cwd=ROOT, env=ENV, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, bufsize=1,
                )
                for line in process.stdout:
                    log.write(line)
                    log.flush()
                    print(line, end="", flush=True)
                code = process.wait()
            if code:
                raise RuntimeError(f"{name} graph_bench exited {code}; see {log_path}")
        finally:
            stop_monitor.set()
            monitor_thread.join()
            samples.append(snapshot())
            if samples:
                with (out / f"{name}-resources.csv").open("w", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(samples[0]))
                    writer.writeheader()
                    writer.writerows(samples)
        after = snapshot()
        metadata = json.loads((out / name / "metadata.json").read_text())
        entry.update({
            "after": after,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "vertices": metadata["vertices"],
            "arcs": metadata["arcs"],
            "compression_ratio": metadata["csr_bytes"] / metadata["compressed_bytes"],
            "measured_runs": metadata["measured_runs"],
            "warmups": metadata["warmups"],
            "diagnostic_runs": metadata["diagnostic_runs"],
            "correctness_runs": metadata["correctness_runs"],
            "roundtrip_pass": metadata["roundtrip_pass"],
        })
        swap_changed = any(
            sample["pswpin"] != before["pswpin"] or sample["pswpout"] != before["pswpout"]
            for sample in samples
        )
        if swap_changed:
            warning = f"{name}: swap-in/out counters changed during measurement"
            manifest["resource_warnings"].append(warning)
            print(f"RESOURCE WARNING: {warning}", flush=True)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        print(f"=== FINISHED {name}: {metadata['measured_runs']} measured runs in {entry['elapsed_seconds']}s ===", flush=True)

    manifest["run_status"] = "complete_with_resource_warnings" if manifest["resource_warnings"] else "complete"
    manifest["completed_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"RUN_DIR={out.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    main()
