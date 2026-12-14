#!/usr/bin/env python3
"""Audit one graph at a time and write measured inventories and exact CSR formulas."""
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'results/datasets'
MIB = 1024**2

def sha256(path):
    value = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(MIB), b''):
            value.update(block)
    return value.hexdigest()

def memory_snapshot(label):
    info = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key, value = line.split(':', 1)
        info[key] = int(value.split()[0]) * 1024
    host_free = None
    powershell = Path('/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe')
    if powershell.exists():
        command = 'Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory | ConvertTo-Json -Compress'
        p = subprocess.run([str(powershell), '-NoProfile', '-Command', command],
                           text=True, capture_output=True, check=True, timeout=30)
        host_free = json.loads(p.stdout.lstrip('\ufeff'))['FreePhysicalMemory'] * 1024
    return dict(label=label, at_utc=datetime.now(timezone.utc).isoformat(),
                host_free_bytes=host_free, guest_available_bytes=info['MemAvailable'],
                guest_swap_used_bytes=info['SwapTotal']-info['SwapFree'])

def guard(snapshot, planned_bytes):
    # Preserve at least 256 MiB host headroom plus 32 MiB for the Python driver.
    host = snapshot['host_free_bytes']
    if host is not None and host < planned_bytes + 288*MIB:
        raise RuntimeError('Host RAM headroom is too small for this audit; close applications and rerun.')
    if snapshot['guest_available_bytes'] < planned_bytes + 512*MIB:
        raise RuntimeError('Guest available RAM is too small for this audit.')

def audit(name, path, limit, snapshots):
    max_vertices = 4194304
    planned = 8*limit + 9*max_vertices + 8*MIB
    before = memory_snapshot(name + ':before')
    snapshots.append(before)
    (OUT/'memory-snapshots.json').write_text(json.dumps(snapshots, indent=2)+'\n')
    guard(before, planned)
    with path.open('rb') as handle:
        p = subprocess.run([str(ROOT/'build/release/dataset_audit'), '--max-records', str(limit),
                            '--max-vertices',str(max_vertices),'--budget-mib','192'],
                           stdin=handle, text=True, capture_output=True, check=True)
    result = json.loads(p.stdout)
    (OUT/(name+'.audit.json')).write_text(p.stdout)
    snapshots.append(memory_snapshot(name + ':after'))
    (OUT/'memory-snapshots.json').write_text(json.dumps(snapshots, indent=2)+'\n')
    if result['audit_peak_rss_kib'] * 1024 > 192*MIB:
        raise RuntimeError(f'{name}: observed RSS exceeded the reviewed 192 MiB ceiling')
    print(f"{name}: V_present={result['present_vertices']:,}; V_CSR={result['csr_vertices']:,}; "
          f"arcs={result['symmetric_arcs']:,}; CSR={result['csr_payload_bytes']/MIB:.3f} MiB; "
          f"audit peak RSS={result['audit_peak_rss_kib']/1024:.2f} MiB", flush=True)
    return result

def write_inventory(rows):
    # SNAP lists only present vertices: ascending compaction avoids inventing
    # isolated vertices from label gaps. Synthetic declarations include isolates.
    for row in rows:
        if row['status'] == 'downloaded_verified':
            row['planned_csr_vertices'] = row['present_vertices']
            row['planned_csr_payload_bytes'] = row['compact_present_only_csr_payload_bytes']
            row['planned_csr_layout'] = 'ascending compact IDs'
        elif row['status'] == 'generated_verified':
            row['planned_csr_vertices'] = row['csr_vertices']
            row['planned_csr_payload_bytes'] = row['csr_payload_bytes']
            row['planned_csr_layout'] = 'declared vertex universe including isolates'
    columns = ['name','status','published_vertices','published_edges','source_directed',
               'present_vertices','planned_csr_vertices','planned_csr_payload_bytes','planned_csr_layout',
               'csr_vertices','id_space_vertices','raw_records','unique_undirected_pairs',
               'symmetric_arcs','raw_self_loops','unique_self_loops','canonical_records_collapsed',
               'isolated_csr_vertices','archive_bytes','archive_bytes_basis','text_bytes','csr_payload_bytes',
               'compact_present_only_csr_payload_bytes','max_adjacency_degree','mean_adjacency_degree',
               'adjacency_degree_cv','audit_peak_rss_kib','planned_auditor_bytes','page']
    with (OUT/'dataset-summary.csv').open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    (OUT/'dataset-summary.json').write_text(json.dumps(rows,indent=2)+'\n')

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    registry = json.loads((ROOT/'scripts/datasets.json').read_text())
    downloads = {r['name']:r for r in json.loads((OUT/'downloads.json').read_text())}
    snapshots, rows = [], []
    for dataset in registry:
        if not dataset['download']:
            rows.append(dict(name=dataset['name'],status='deferred_memory',
                             published_vertices=dataset['published_vertices'],published_edges=dataset['published_edges'],
                             source_directed=dataset['directed'],archive_bytes=dataset['compressed_bytes_head'],
                             archive_bytes_basis='HTTP HEAD only; not downloaded',page=dataset['page']))
            continue
        source = downloads[dataset['name']]
        path = ROOT/source['text_path']
        if sha256(path) != source['text_sha256']:
            raise RuntimeError(f'{path}: SHA-256 mismatch')
        stats = audit(dataset['name'], path, dataset['record_limit'], snapshots)
        if stats['present_vertices'] != dataset['published_vertices']:
            raise RuntimeError(f"{dataset['name']}: vertex count disagrees with SNAP; investigate")
        # SNAP directed E counts records; its undirected E counts unique pairs.
        counted_edges = stats['raw_records'] if dataset['directed'] else stats['unique_undirected_pairs']
        if counted_edges != dataset['published_edges']:
            raise RuntimeError(f"{dataset['name']}: edge count disagrees with SNAP; investigate")
        rows.append(dict(name=dataset['name'],status='downloaded_verified',
                         published_vertices=dataset['published_vertices'],published_edges=dataset['published_edges'],
                         source_directed=dataset['directed'],archive_bytes_basis='downloaded and gzip verified',
                         archive_bytes=source['archive_bytes'],text_bytes=source['text_bytes'],
                         page=dataset['page'],**stats))
    synthetic_dir = ROOT/'data/synthetic'
    synthetic_dir.mkdir(parents=True, exist_ok=True)
    synthetic_manifest_path = OUT/'synthetic-files.json'
    known = {r['name']:r for r in json.loads(synthetic_manifest_path.read_text())} if synthetic_manifest_path.exists() else {}
    for model in ('uniform','rmat'):
        name = f'{model}-s16-ef8-seed42'
        path = synthetic_dir/(name+'.txt')
        before = memory_snapshot(name+':before_generation')
        snapshots.append(before)
        guard(before, 8*MIB)
        if path.exists():
            if name not in known or sha256(path) != known[name]['text_sha256']:
                raise RuntimeError('Unrecorded or modified synthetic file: '+str(path))
        else:
            subprocess.run([str(ROOT/'build/release/generate_graph'),'--model',model,'--scale','16',
                            '--edge-factor','8','--seed','42','--output',str(path)], check=True)
        record = dict(name=name,model=model,scale=16,edge_factor=8,seed=42,
                      text_path=str(path.relative_to(ROOT)),text_bytes=path.stat().st_size,text_sha256=sha256(path))
        if model == 'rmat': record['initiator']=[.57,.19,.19,.05]
        known[name] = record
        synthetic_manifest_path.write_text(json.dumps(list(known.values()),indent=2)+'\n')
        stats = audit(name, path, 524288, snapshots)
        rows.append(dict(name=name,status='generated_verified',source_directed=True,
                         text_bytes=path.stat().st_size,**stats))
    write_inventory(rows)
    print('Part B inventories saved; CSR sizes are calculated array payloads, not measured traversal RSS.',flush=True)

if __name__ == '__main__':
    main()
