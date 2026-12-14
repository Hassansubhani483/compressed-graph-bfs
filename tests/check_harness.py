import csv,json,subprocess,sys,tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);graph=root/'fixture.txt';out=root/'run'
    graph.write_text('# graphlab_vertices 600\n'+''.join(f'0 {v}\n' for v in range(1,599)))
    command=[sys.argv[1],'--input',str(graph),'--name','fixture','--output',str(out),'--smoke']
    subprocess.run(command,check=True)
    metadata=json.loads((out/'metadata.json').read_text())
    assert metadata['roundtrip_pass'] and metadata['correctness_runs']==32
    assert metadata['measured_runs']==22 and metadata['warmups']==22 and metadata['diagnostic_runs']==20
    assert metadata['compressed_bytes']==sum(metadata[k] for k in ['compressed_payload_bytes','restart_header_bytes','compressed_vertex_offset_bytes','compressed_degree_bytes','compressed_scalar_bytes'])
    rows=list(csv.DictReader((out/'timings.csv').open()))
    measured=[row for row in rows if row['phase']=='measured']
    assert {row['method'] for row in measured}=={'S','1','2','E','D','B'}
    assert {row['format'] for row in measured}=={'csr','compressed'}
    assert {int(row['threads']) for row in measured}=={1,4}
    assert len({r['distance_hash'] for r in rows})==1
    correctness=list(csv.DictReader((out/'correctness.csv').open()))
    assert {row['method'] for row in correctness}=={'S','1','2','E','D','B'}
    assert {int(row['threads']) for row in correctness}=={1,2,4}
    for row in rows:
        assert int(row['reached'])==599 and int(row['examined_arcs'])==1196
        assert float(row['seconds'])>0
    assert subprocess.run(command,capture_output=True).returncode!=0
print('PASS: benchmark counts, metadata-inclusive memory, timing rows, checksums and overwrite protection')
