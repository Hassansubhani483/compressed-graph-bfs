# References and verification status

This bibliography begins with Part A. Software versions are measured in
`results/environment/linux-environment.txt` and `python-freeze.txt`. URLs below
identify the official projects; listing a project does not imply that its
source code was copied or that its documentation was read in full.

## Verified setup source

[1] Microsoft, "Working across Windows and Linux file systems," Microsoft Learn.
[Online]. Available: https://learn.microsoft.com/en-us/windows/wsl/filesystems.
Accessed: Nov. 22, 2026. The filesystem guidance was read during setup.

## Installed tools and libraries

[2] Canonical, "Ubuntu 24.04 LTS," operating system.
[Online]. Available: https://ubuntu.com/. Installed guest: Ubuntu 24.04.4 LTS.

[3] Free Software Foundation, "GNU Compiler Collection," compiler and libgomp
OpenMP runtime. [Online]. Available: https://gcc.gnu.org/. Compiler: 13.3.0.

[4] OpenMP Architecture Review Board, "OpenMP API," programming interface.
[Online]. Available: https://www.openmp.org/.

[5] Kitware, "CMake," build-system generator.
[Online]. Available: https://cmake.org/. Installed: 3.28.3.

[6] Free Software Foundation, "GNU Make," build utility.
[Online]. Available: https://www.gnu.org/software/make/. Installed: 4.3.

[7] Git Project, "Git," version-control system.
[Online]. Available: https://git-scm.com/. Installed: 2.43.0.

[8] Python Software Foundation, "Python," interpreter, standard library and venv.
[Online]. Available: https://www.python.org/. Installed: 3.12.3.

[9] Python Packaging Authority, "pip," package installer.
[Online]. Available: https://pip.pypa.io/. Venv installer: 24.0.

[10] Linux perf developers, "perf," Linux performance-analysis tools.
[Online]. Available: https://perf.wiki.kernel.org/. Tested executable: perf 6.8.12,
packaged by Ubuntu as linux-tools-6.8.0-151; WSL kernel version differs.

[11] Valgrind Developers, "Valgrind," memory-analysis tools.
[Online]. Available: https://valgrind.org/. Installed: 3.22.0.

[12] Free Software Foundation, "GDB: The GNU Project Debugger."
[Online]. Available: https://www.gnu.org/software/gdb/. Installed: 15.1.

[13] htop Developers, "htop," process viewer.
[Online]. Available: https://htop.dev/. Installed: 3.3.0.

[14] NumPy Developers, "NumPy," scientific-computing library.
[Online]. Available: https://numpy.org/.

[15] pandas Developers, "pandas," data-analysis library.
[Online]. Available: https://pandas.pydata.org/.

[16] Matplotlib Developers, "Matplotlib," plotting library.
[Online]. Available: https://matplotlib.org/.

[17] SciPy Developers, "SciPy," scientific-computing library.
[Online]. Available: https://scipy.org/.

[18] NetworkX Developers, "NetworkX," graph-analysis library.
[Online]. Available: https://networkx.org/. Used for correctness checks only.

[19] OpenAI, "Codex," AI-assisted software-development tool, used Nov. 22, 2026.
[Online]. Available: https://openai.com/codex/. Contributions are disclosed in
`ATTRIBUTION.md`.

Transitive Python dependencies are listed with versions and wheel SHA-256
hashes in `requirements.lock.txt`; package identities and download URLs are
recorded in `results/environment/python-wheels.json`. These include ContourPy,
cycler, fontTools, kiwisolver, packaging, Pillow, pyparsing, python-dateutil,
and tzdata. No third-party package source is redistributed in the snapshot.

## Ligra research sources queued for Part C (not yet verified or read)

- User-provided: J. Shun, L. Dhulipala, and G. E. Blelloch, "Smaller and Faster:
  Parallel Processing of Compressed Graphs with Ligra+," IEEE DCC, 2015.
  Exact bibliographic metadata, paper text and reported numbers await verification.
- The original Ligra paper, PPoPP 2013, named in the user request. Exact title,
  author list, DOI and pages will be verified from the paper in Part C.
- Official Ligra repository: https://github.com/jshun/ligra (reference only;
  not consulted or cloned in Part A).
No paper performance number was claimed in Part A. The following dataset
references and statistics were checked in Part B.

## Part B datasets and generator model

[20] J. Leskovec and A. Krevl, "SNAP Datasets: Stanford Large Network Dataset
Collection," Jun. 2014. [Online]. Available: https://snap.stanford.edu/data/.
The collection citation is supplied at https://snap.stanford.edu/citing.html.
Accessed: Nov. 22, 2026.

[21] J. Leskovec, K. Lang, A. Dasgupta, and M. Mahoney, "Community Structure in
Large Networks: Natural Cluster Sizes and the Absence of Large Well-Defined
Clusters," Internet Mathematics, vol. 6, no. 1, pp. 29–123, 2009. Cited by the
roadNet-CA, web-Google and LiveJournal dataset pages. [Online]. Available:
https://arxiv.org/abs/0810.1355. Metadata verified from the SNAP source listings.

[22] M. Richardson, R. Agrawal, and P. Domingos, "Trust Management for the
Semantic Web," in Proc. ISWC, 2003. Metadata verified from the Epinions source
listing at https://snap.stanford.edu/data/soc-Epinions1.html.

[23] J. Yang and J. Leskovec, "Defining and Evaluating Network Communities based
on Ground-truth," in Proc. ICDM, 2012. Metadata follows the DBLP source listing
at https://snap.stanford.edu/data/com-DBLP.html. No unverified page numbers or DOI
have been added.

[24] L. Backstrom, D. Huttenlocher, J. Kleinberg, and X. Lan, "Group Formation
in Large Social Networks: Membership, Growth, and Evolution," in Proc. KDD,
2006. Metadata verified from https://snap.stanford.edu/data/soc-LiveJournal1.html.
This dataset was evaluated for feasibility and deferred, not downloaded.

[25] D. Chakrabarti, Y. Zhan, and C. Faloutsos, "R-MAT: A Recursive Model for
Graph Mining," in Proc. 2004 SIAM International Conference on Data Mining,
pp. 442–446, 2004, doi: 10.1137/1.9781611972740.43. [Online]. Available:
https://epubs.siam.org/doi/10.1137/1.9781611972740.43. The authors' text of
Section 3.1 was read at
https://faculty.mccombs.utexas.edu/deepayan.chakrabarti/mywww/papers/siam04.pdf.

[26] Stanford SNAP, "California road network." [Online]. Available:
https://snap.stanford.edu/data/roadNet-CA.html. Accessed: Nov. 22, 2026.

[27] Stanford SNAP, "Google web graph." [Online]. Available:
https://snap.stanford.edu/data/web-Google.html. Accessed: Nov. 22, 2026.

[28] Stanford SNAP, "Epinions social network." [Online]. Available:
https://snap.stanford.edu/data/soc-Epinions1.html. Accessed: Nov. 22, 2026.

[29] Stanford SNAP, "DBLP collaboration network and ground-truth communities."
[Online]. Available: https://snap.stanford.edu/data/com-DBLP.html.
Accessed: Nov. 22, 2026.

[30] Stanford SNAP, "LiveJournal social network." [Online]. Available:
https://snap.stanford.edu/data/soc-LiveJournal1.html. Accessed: Nov. 22, 2026.

Licensing review: the four selected dataset pages, central collection/citation
pages and downloaded text headers were inspected. They identify source/citation
information but did not supply an explicit dataset license. No collection-wide
BSD, MIT or Creative Commons data license was verified. The project records
that uncertainty and exports code/results without dataset files. The SNAP
software-library citation/license is distinct; this project does not use that
library.


## Additional implementation tools, December 3, 2026

[26] LLVM Project, “ClangFormat,” clang-format 18.1.3. https://clang.llvm.org/docs/ClangFormat.html. Used for source formatting only; the optional package transaction is recorded in results/implementation/clang-format-install.log.

[27] Linux perf developers, “perf-stat,” installed perf tool and control-FIFO interface. https://man7.org/linux/man-pages/man1/perf-stat.1.html. The counter scope and virtualization limitations are documented in report/results.md.
