"""Independent small-graph checks for Part B's auditor and generators."""
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import networkx as nx

audit_exe, generator_exe = map(str, map(Path, sys.argv[1:3]))
checks = 0

def command(executable, args=(), text=None, valid=True):
    global checks
    p = subprocess.run([executable, *map(str, args)], input=text, text=True, capture_output=True)
    if valid:
        assert p.returncode == 0, (p.args, p.stdout, p.stderr)
    else:
        assert p.returncode != 0 and p.stderr.startswith(Path(executable).name + ':'), (p.args, p.stderr)
    checks += 1
    return p

def check_graph(edges, n):
    text = f'# graphlab_vertices {n}\n' + ''.join(f'{u}\t{v}\n' for u, v in edges)
    result = json.loads(command(audit_exe, ['--max-records', max(1, len(edges)), '--max-vertices', max(1, n)], text).stdout)
    graph = nx.Graph()
    graph.add_nodes_from(range(n))
    graph.add_edges_from(edges)
    # Adjacency length counts a loop once; nx.degree counts it twice.
    arcs = sum(len(graph.adj[v]) for v in graph)
    present = len({v for edge in edges for v in edge})
    assert result['raw_records'] == len(edges)
    assert result['present_vertices'] == present
    assert result['csr_vertices'] == n
    assert result['unique_undirected_pairs'] == graph.number_of_edges()
    assert result['symmetric_arcs'] == arcs
    assert result['csr_payload_bytes'] == 8 * (n + 1) + 4 * arcs
    assert result['unique_self_loops'] == nx.number_of_selfloops(graph)
    assert result['isolated_csr_vertices'] == nx.number_of_isolates(graph)
    assert result['max_adjacency_degree'] == max((len(graph.adj[v]) for v in graph), default=0)

check_graph([], 0)
check_graph([], 7)
check_graph([(0, 0), (0, 0)], 1)
check_graph([(2, 5), (5, 2), (2, 5), (5, 5), (0, 5)], 8)
rng = random.Random(1776)
check_graph([(rng.randrange(53), rng.randrange(53)) for _ in range(400)], 60)
for text in ('-1 0\n', '1\n', '0 1 2\n', '4294967296 0\n', '1 x\n', '# graphlab_vertices 1\n0 1\n'):
    command(audit_exe, ['--max-records', 10, '--max-vertices', 8], text, valid=False)
command(audit_exe, ['--max-records', 1], '0 1\n1 2\n', valid=False)
command(audit_exe, ['--budget-mib', 0], '', valid=False)
command(audit_exe, ['--vertices', 3], '# graphlab_vertices 4\n', valid=False)

with tempfile.TemporaryDirectory(prefix='dataset-tests-') as folder:
    folder = Path(folder)
    for model in ('uniform', 'rmat'):
        paths = [folder / f'{model}-{i}.txt' for i in range(3)]
        for i, path in enumerate(paths):
            command(generator_exe, ['--model', model, '--scale', 5, '--edge-factor', 4,
                                    '--seed', 42 if i < 2 else 43, '--output', path])
        assert paths[0].read_bytes() == paths[1].read_bytes(), 'same seed must reproduce exact bytes'
        assert paths[0].read_bytes() != paths[2].read_bytes(), 'different seed must change graph'
        edges = [tuple(map(int, line.split())) for line in paths[0].read_text().splitlines() if not line.startswith('#')]
        assert len(edges) == 128 and all(0 <= u < 32 and 0 <= v < 32 for u, v in edges)
        check_graph(edges, 32)
        command(generator_exe, ['--output', paths[0]], valid=False)
    for index, (a, b, c, edge) in enumerate(((1,0,0,(0,0)), (0,1,0,(0,7)), (0,0,1,(7,0)), (0,0,0,(7,7)))):
        target = folder / f'quadrant-{index}.txt'
        command(generator_exe, ['--model','rmat','--scale',3,'--edge-factor',1,
                                '--a',a,'--b',b,'--c',c,'--output',target])
        edges = [tuple(map(int, row.split())) for row in target.read_text().splitlines() if not row.startswith('#')]
        assert edges == [edge] * 8
    for args in (['--scale',23], ['--scale','-1'], ['--a','nan'], ['--a',.9,'--b',.9],
                 ['--model','bad'], ['--max-output-mib',0]):
        command(generator_exe, [*args, '--output',folder/'invalid.txt'], valid=False)
        assert not (folder/'invalid.txt').exists()
    target = folder/'scale22-empty.txt'
    command(generator_exe, ['--scale',22,'--edge-factor',0,'--output',target])
    assert '# graphlab_vertices 4194304\n' in target.read_text()
print(f'Part B dataset tools: PASS ({checks} subprocess checks; independent NetworkX checks)')
