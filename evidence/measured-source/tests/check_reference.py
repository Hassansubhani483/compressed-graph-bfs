import json, random, subprocess, sys, tempfile
from pathlib import Path
import networkx as nx

binary=sys.argv[1]
cases=0
with tempfile.TemporaryDirectory() as directory:
    path=Path(directory)/'graph.txt'
    rng=random.Random(20261203)
    for trial in range(60):
        n=rng.randrange(1,180)
        records=[(rng.randrange(n),rng.randrange(n)) for _ in range(rng.randrange(0,n*5))]
        declared=trial%2==0
        labels=list(range(n)) if declared else sorted({x for e in records for x in e})
        if not labels: continue
        path.write_text((f'# graphlab_vertices {n}\n' if declared else '')+''.join(f'{u}\t{v}\n' for u,v in records))
        g=nx.Graph();g.add_nodes_from(labels);g.add_edges_from(records)
        for source in rng.sample(range(len(labels)),min(3,len(labels))):
            result=json.loads(subprocess.check_output([binary,str(path),str(source)],text=True))
            lengths=nx.single_source_shortest_path_length(g,labels[source])
            assert result['original_ids']==labels
            assert result['distances']==[lengths.get(v,-1) for v in labels]
            arcs=sum(1 if u==v else 2 for u,v in g.edges())
            assert result['arcs']==arcs
            assert result['csr_bytes']==8*(len(labels)+1)+4*arcs
            cases+=1
    for bad in ['-1 2\n','0 1 2\n','# graphlab_vertices 2\n0 2\n','4294967296 1\n','# graphlab_vertices 2\n# graphlab_vertices 3\n']:
        path.write_text(bad)
        assert subprocess.run([binary,str(path),'0'],capture_output=True).returncode!=0
print(f'PASS: {cases} independent NetworkX BFS/normalization checks and 5 malformed-input cases')
