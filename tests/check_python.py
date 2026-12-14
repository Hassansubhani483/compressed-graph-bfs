"""Check the requested Python tools without treating smoke tests as benchmarks."""
from pathlib import Path
import importlib.metadata
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import scipy.linalg

root = Path(__file__).resolve().parents[1]
out = root / "results" / "environment"
out.mkdir(parents=True, exist_ok=True)
print(f"Python executable: {sys.executable}")
assert sys.prefix != sys.base_prefix, "Run this check in the project venv"
for name in ("numpy", "pandas", "matplotlib", "scipy", "networkx"):
    print(f"{name}=={importlib.metadata.version(name)}")
values = np.array([1.0, 2.0, 3.0])
assert np.isclose(values.mean(), 2.0)
assert pd.DataFrame({"value": values})["value"].sum() == 6.0
solution = scipy.linalg.solve(np.array([[2., 0.], [0., 4.]]), np.array([6., 8.]))
assert np.allclose(solution, [3., 2.])
# NetworkX is reserved for correctness checks, never benchmark traversal.
assert dict(nx.single_source_shortest_path_length(nx.path_graph(4), 0)) == {0: 0, 1: 1, 2: 2, 3: 3}
fig, ax = plt.subplots(figsize=(4, 3))
ax.plot([0, 1, 2], values)
ax.set(title="Environment smoke test (not benchmark data)", xlabel="Test index", ylabel="Test value")
fig.tight_layout()
fig.savefig(out / "python-smoke.png", dpi=100)
plt.close(fig)
print("Python environment smoke test: PASS")
