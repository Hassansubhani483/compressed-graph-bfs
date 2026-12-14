# Part A — environment setup and verification

**Status: completed on November 22, 2026 (Asia/Karachi).** This milestone
establishes the environment only. No adjacency codec, graph algorithm,
compression ratio, traversal timing or scaling result has been produced.

## 1. Detected machine and execution environment

| Item | Observed value | Evidence |
|---|---|---|
| Laptop | Dell Latitude 7490 | Windows CIM snapshot |
| Host OS | Windows 11 Pro, 64-bit, build 26200.9974 | CIM and `wsl --version` |
| CPU | Intel Core i5-8350U, nominal 1.70 GHz | Host CIM and `lscpu` |
| Topology | 1 socket, 4 physical cores, 2 threads/core, 8 logical CPUs | `lscpu` |
| L3 cache | 6 MiB | `lscpu` |
| Host OS-visible RAM | 8,462,258,176 bytes, approximately 7.88 GiB (8 GB class) | Windows CIM |
| Host free physical RAM at 18:45 | 859,488 KiB, approximately 0.82 GiB | Windows CIM; point-in-time reading |
| WSL | 2.7.13.0; Ubuntu-24.04 is running as version 2 | WSL status/list |
| Guest OS | Ubuntu 24.04.4 LTS, x86_64 | `/etc/os-release` |
| Guest kernel | 6.18.33.2-microsoft-standard-WSL2 | `uname -a` |
| Guest RAM at verification | 3.8 GiB total; 3.3 GiB available | `free -h` |
| Guest swap | 1.0 GiB total, 0 B used | `free -h` |
| Host C: storage at 18:45 | 237.49 GiB total; 38.99 GiB free | Windows volume query |
| Linux project filesystem | ext4 on `/dev/sdd` | `findmnt -T` |
| AVX2 | Present | `grep -m1 -o avx2 /proc/cpuinfo` |

Raw output from the requested commands is saved in
`results/environment/linux-environment.txt`. Windows readings, WSL versions,
distribution status and power policy are in `windows-environment.json`.
Memory and free-space readings are snapshots, not guaranteed future budgets.

The initial Windows processor query returned false for firmware-virtualization
and second-level-address-translation flags. Those flags did not establish a
WSL failure: `HypervisorPresent=True`, the WSL distribution list reports version
2, the guest booted successfully, and guest `lscpu` identifies the Microsoft
hypervisor and VT-x. No firmware change or WSL reinstall was necessary.

### Required command excerpts

```text
$ lscpu
CPU(s):                  8
Model name:              Intel(R) Core(TM) i5-8350U CPU @ 1.70GHz
Thread(s) per core:       2
Core(s) per socket:       4
Socket(s):               1

$ free -h
               total        used        free      shared  buff/cache   available
Mem:           3.8Gi       514Mi       2.7Gi       4.1Mi       771Mi       3.3Gi
Swap:          1.0Gi          0B       1.0Gi

$ df -h
Filesystem      Size  Used Avail Use% Mounted on
/dev/sdd       1007G  3.8G  952G   1% /
C:\             238G  199G   39G  84% /mnt/c

$ grep -m1 -o avx2 /proc/cpuinfo
avx2
```

**Storage interpretation:** the 952 GiB shown free inside the WSL virtual
filesystem is not physical SSD capacity. At the host snapshot only about
39 GiB is free on C:. Use the host's free-space limit for downloads, extraction,
virtual-disk growth and results. The project uses Linux ext4 for source/build
work, following Microsoft's guidance [1].

## 2. Installed dependencies

The required system packages were installed or already present:
`build-essential`, `g++`, `cmake`, `make`, `git`, `python3`, `python3-pip`,
`python3-venv`, `linux-tools-common`, `linux-tools-generic`, `valgrind`, `gdb`
and `htop`. The missing packages and required package updates downloaded
**26.6 MB** according to APT and added approximately **110 MB** of package
storage. The exact transaction is preserved in `apt-install.log`.

| Tool | Measured version |
|---|---|
| g++ compiler executable | 13.3.0 |
| CMake | 3.28.3 |
| GNU Make | 4.3 |
| Git | 2.43.0 |
| Python | 3.12.3 |
| venv pip | 24.0 |
| Valgrind | 3.22.0 |
| GDB | 15.1 |
| htop | 3.3.0 |
| Direct perf executable | 6.8.12 |

The `g++` metapackage version differs from the actual compiler executable;
the compiler version above is from `g++ --version` and CMake identification.

The virtual environment is `project/.venv`. The requested packages imported
and passed functional checks:

| Python package | Installed version |
|---|---|
| NumPy | 2.5.5 |
| pandas | 3.1.1 |
| Matplotlib | 3.11.2 |
| SciPy | 1.18.1 |
| NetworkX | 3.7 |

The full 14-wheel dependency set is locked by version and SHA-256 hash.
Measured wheel sizes total **90,253,688 bytes (90.25 MB)**; the largest wheel
is approximately **35.34 MB**. pip's initial resolution also transferred wheels
before the locked installation; 90.25 MB describes one wheel set, not total
session network traffic. No individual download exceeded 500 MB. Exact URLs,
hashes and sizes are stored in `python-wheels.json`.

## 3. Project layout, builds and Git

The working repository is `/opt/codex-ligra-lab-20261122/project` inside
Ubuntu-24.04. It contains all requested directories:

```text
project/{src,include,data,scripts,results,plots,tests,report}
```

`CMakeLists.txt` requires C++17 and OpenMP. Release compilation uses
`-O3 -march=native -fopenmp`. Debug compilation uses
`-O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fopenmp`.
The debug executable was confirmed to link `libasan`, `libubsan` and `libgomp`.
The actual compile commands and linked libraries are included in
`results/environment/verification.txt`.

The Git repository uses branch `main`. Its ignore rules exclude dataset
contents, build products, the venv, Python caches and perf binary recordings.
Small evidence logs and future CSVs/figures are tracked. Only `.gitkeep` is
retained in the empty dataset directory. The first checkpoint includes this
report and the verified Part A source and evidence. `ATTRIBUTION.md` records
the local commit identity and AI assistance; no global Git identity was changed.

The Windows `outputs/project` tree and ZIP are exported source/evidence copies;
the active Git repository and venv remain inside WSL. The ZIP excludes the
venv, build products and `.git` history.

## 4. Verification outcomes

Verification command from PowerShell:

```powershell
wsl.exe -d Ubuntu-24.04 --cd /opt/codex-ligra-lab-20261122/project -- bash scripts/verify_part_a.sh
```

Selected output:

```text
_OPENMP=201511
omp_get_max_threads()=8
omp_get_num_procs()=8
omp_get_num_places()=4
observed_threads=8
reduction_sum=5000050000
OpenMP smoke test: PASS

Release: 100% tests passed, 0 tests failed out of 4
Debug:   100% tests passed, 0 tests failed out of 4
No broken requirements found.
Python environment smoke test: PASS
Valgrind: ERROR SUMMARY: 0 errors from 0 contexts
Part A required build/Python/OpenMP checks: PASS
```

Each build's four tests requested 1, 2, 4 and 8 threads. They verified the
observed team size, participation of every thread and an exact integer
reduction. The direct hello-world compilation explicitly used `g++ -fopenmp`.
CMake detected the compiler's advertised OpenMP level as 4.5. The debug tests
ran with ASan and UBSan configured to stop on detected errors.

Python checks covered imports, NumPy arithmetic, a pandas operation, a SciPy
linear solve, a four-vertex NetworkX shortest-path check, and headless Matplotlib
PNG output. The PNG in `results/environment/` is explicitly a synthetic smoke
test image, not a graph benchmark plot.

Valgrind's one-thread release run reported zero definitely, indirectly or
possibly lost bytes, and **424 bytes still reachable** at exit. Still-reachable
memory is reported here rather than claiming that every allocation was freed.
ASan/UBSan and this smoke test do not prove absence of data races or correctness
of graph algorithms that have not yet been implemented.

### Perf status

`linux-perf` has no package candidate in this Ubuntu installation. Ubuntu's
`linux-tools-*` packages provide perf. `/usr/bin/perf` is a kernel-selecting
launcher and reports that a tool for this exact Microsoft WSL kernel is missing.

The installed binary `/usr/lib/linux-tools-6.8.0-151/perf` was tested directly.
Both probes exited with code 0:

```bash
/usr/lib/linux-tools-6.8.0-151/perf stat -e task-clock -- sleep 0.1
/usr/lib/linux-tools-6.8.0-151/perf stat \
  -e cycles:u,instructions:u,cache-references:u,cache-misses:u -- sleep 0.1
```

All named events returned numeric counts. The complete output is in
`results/environment/perf.txt`. These commands establish event accessibility
only; their counts say nothing about graph traversal or sustainable memory
bandwidth. The tool version differs from the guest kernel version. Recheck
events on the eventual benchmark executable and report WSL virtualization and
counter limitations in the evaluation. Kernel `perf_event_paranoid` remains 2.

## 5. Constraints and resolved setup problems

- **Power update:** at 18:45 Windows reported battery status 1, 50% charge.
  The user subsequently reported charging. At 18:47 the reread reported status
  2 (AC connected) and 48% charge; `power-recheck.json` preserves that reading.
  The active Windows plan remains Balanced. Setup does not require performance
  mode, but benchmark power policy must be recorded and held consistent.
- **Guest power/temperature controls:** no CPU-frequency governor file or
  thermal-zone sensors were exposed in the WSL guest. No governor was changed,
  and thermal throttling was not measured. The nominal 1.70 GHz CPU label is
  not a measurement of actual clock speed under load.
- **Memory:** WSL's 3.8 GiB allocation and host RAM are shared resources, not
  additive memory pools. The host had only about 0.82 GiB free at the saved
  snapshot. Recheck both host and guest before graph loading, reduce background
  application load, and estimate peak memory including input edges, sorting,
  symmetrization, CSR, compressed data and algorithm workspaces. Do not size
  graphs only by final compressed storage. Build parallelism is limited to 2.
- **CPU scope:** 1/2/4-thread measurements can explore the four physical cores;
  8 threads additionally use SMT. Eight hardware threads are not eight physical
  cores. OpenMP tests used `OMP_PROC_BIND=true`, `OMP_PLACES=cores` and
  `OMP_DYNAMIC=false`; the runtime reported four core places.
- **Command quoting:** an initial PowerShell-to-Bash inline copy command lost
  its destination variable and failed with permission errors. No project files
  were written at the erroneous root destination. The command was replaced by
  a Bash script file, and deployment to the intended ext4 directory succeeded.
- **Venv reuse:** the first Python bootstrap tried to copy an interpreter over
  an existing interpreter symlink and failed with `SameFileError`. The script
  now explicitly creates/reuses symlinks; the retried installation, pip check
  and all Python functional checks passed.
- **Perf launcher:** the exact-kernel wrapper mismatch was resolved for this
  project by selecting and testing the installed binary directly, without
  changing system symlinks or performance-monitoring security policy.

No WSL memory limit, system power plan, firmware setting or global Git setting
was changed. No graph dataset was downloaded in Part A.

## 6. Next milestone

Proceed to **Part B: dataset planning and acquisition**, beginning with current
host/guest memory checks and verified SNAP metadata. Compute memory budgets
before downloading/loading each graph. Start with the requested laptop-scale
graphs and defer LiveJournal unless a full peak-memory estimate fits comfortably.
Ask before any download over 500 MB. Part B will also add the original uniform
and R-MAT generators and dataset-specific licenses/citations. Paper explanations,
graph algorithms, measured results and the proposal/defense deliverables belong
to subsequent milestones.

## Reference

[1] Microsoft, "Working across Windows and Linux file systems," Microsoft Learn.
[Online]. Available: https://learn.microsoft.com/en-us/windows/wsl/filesystems.
Accessed: Nov. 22, 2026.
