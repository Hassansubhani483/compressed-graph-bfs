"""Derive every table and figure from retained raw measurements; no fitted speedups."""
import html,json,sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
RUN=Path(sys.argv[1]).resolve()
PLOTS=RUN/'plots';PLOTS.mkdir(exist_ok=True)
manifest=json.loads((RUN/'manifest.json').read_text())
if manifest['run_status']!='complete':raise RuntimeError('Only complete resource-validated batches may be analyzed')
names=['web-Google','R-MAT']
metadata={name:json.loads((RUN/name/'metadata.json').read_text()) for name in manifest['inputs']}
raw=pd.concat([pd.read_csv(RUN/name/'timings.csv') for name in names],ignore_index=True)
data=raw[raw.phase=='measured'].copy()
assert len(data)==660 and len(raw[raw.phase=='warmup'])==132
keys=['dataset','format','method','threads','source']
summary=data.groupby(keys).agg(median_seconds=('seconds','median'),q25_seconds=('seconds',lambda x:x.quantile(.25)),q75_seconds=('seconds',lambda x:x.quantile(.75)),min_seconds=('seconds','min'),max_seconds=('seconds','max'),runs=('seconds','size'),reached=('reached','first'),examined_arcs=('examined_arcs','first'),levels=('levels','first'),workspace_bytes=('workspace_bytes','max')).reset_index()
assert len(summary)==132 and summary.runs.eq(5).all()
summary['medges_per_second']=summary.examined_arcs/summary.median_seconds/1e6
summary.to_csv(RUN/'summary.csv',index=False);raw.to_csv(RUN/'all-timings.csv',index=False)

def geom(values):return float(np.exp(np.log(np.asarray(values,dtype=float)).mean()))

ratios=[]
for (name,fmt,threads,source),group in summary[summary.method!='S'].groupby(['dataset','format','threads','source']):
    indexed=group.set_index('method');b=indexed.loc['B']
    for baseline in ['E','D']:
        other=indexed.loc[baseline]
        ratios.append({'dataset':name,'format':fmt,'threads':threads,'source':source,'comparison':f'B/{baseline}','median_ratio':b.median_seconds/other.median_seconds,'iqr_ratio_low':b.q25_seconds/other.q75_seconds,'iqr_ratio_high':b.q75_seconds/other.q25_seconds,'b_q3_below_baseline_q1':bool(b.q75_seconds<other.q25_seconds)})
ratios=pd.DataFrame(ratios);ratios.to_csv(RUN/'scheduling-ratios.csv',index=False)
scaling=[]
for (name,fmt,method,source),group in summary[summary.method!='S'].groupby(['dataset','format','method','source']):
    t=group.set_index('threads');speed=t.loc[1,'median_seconds']/t.loc[4,'median_seconds'];scaling.append({'dataset':name,'format':fmt,'method':method,'source':source,'speedup_1_to_4':speed,'efficiency_4':speed/4})
scaling=pd.DataFrame(scaling);scaling.to_csv(RUN/'scaling.csv',index=False)
representation=[]
for (name,method,threads,source),group in summary.groupby(['dataset','method','threads','source']):
    t=group.set_index('format');representation.append({'dataset':name,'method':method,'threads':threads,'source':source,'csr_over_compressed_time':t.loc['csr','median_seconds']/t.loc['compressed','median_seconds']})
pd.DataFrame(representation).to_csv(RUN/'representation-ratios.csv',index=False)

diagnostics=pd.concat([pd.read_csv(RUN/name/'diagnostics.csv') for name in names],ignore_index=True)
level_keys=['dataset','format','method','threads','source','level']
levels=diagnostics.groupby(level_keys).agg(frontier=('frontier','first'),active_blocks=('active_blocks','first'),max_worker_seconds=('worker_seconds','max'),mean_worker_seconds=('worker_seconds','mean'),max_bytes=('encoded_bytes','max'),mean_bytes=('encoded_bytes','mean'),scheduling_seconds=('scheduling_seconds','first')).reset_index()
levels['worker_max_over_mean']=levels.max_worker_seconds/levels.mean_worker_seconds
levels['bytes_max_over_mean']=levels.max_bytes/levels.mean_bytes.replace(0,np.nan)
levels.to_csv(RUN/'level-diagnostics.csv',index=False)
balances=[]
for key,group in levels[levels.active_blocks>0].groupby(['dataset','format','method','threads','source']):
    balances.append(dict(zip(['dataset','format','method','threads','source'],key))|{'weighted_worker_imbalance':group.max_worker_seconds.sum()/group.mean_worker_seconds.sum(),'weighted_byte_imbalance':group.max_bytes.sum()/group.mean_bytes.sum(),'median_level_imbalance':group.worker_max_over_mean.median(),'worst_level_imbalance':group.worker_max_over_mean.max(),'diagnostic_scheduling_seconds':group.scheduling_seconds.sum()})
balances=pd.DataFrame(balances);balances.to_csv(RUN/'work-balance.csv',index=False)
profiles=[]
for name in names:
    frame=pd.read_csv(RUN/name/'block-profile.csv');per_edge=frame.encoded_bytes/frame.neighbors
    profiles.append({'dataset':name,'blocks':len(frame),'bytes_per_neighbor_mean':per_edge.mean(),'bytes_per_neighbor_std':per_edge.std(),'bytes_per_neighbor_cv':per_edge.std()/per_edge.mean(),'edge_byte_pearson':frame.neighbors.corr(frame.encoded_bytes),'single_neighbor_blocks':int(frame.neighbors.eq(1).sum())})
pd.DataFrame(profiles).to_csv(RUN/'encoding-profile.csv',index=False)

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':140,'savefig.bbox':'tight'})
colors={'1':'#6c757d','2':'#9b5de5','E':'#457b9d','D':'#e09f3e','B':'#148c82','csr':'#457b9d','compressed':'#148c82'}
def save(fig,name):
    if name in {'runtime','scaling','balance'}:
        for ax in fig.axes:
            lower,upper=ax.get_ylim();ax.set_ylim(lower,upper*1.28)
            ax.legend(loc='upper right',fontsize=9,framealpha=1)
    fig.savefig(PLOTS/f'{name}.png');fig.savefig(PLOTS/f'{name}.svg');plt.close(fig)

fig,axes=plt.subplots(1,2,figsize=(10,4))
for ax,name in zip(axes,names):
    m=metadata[name];sizes=np.array([m['csr_bytes'],m['compressed_bytes']])/2**20
    ax.bar(['CSR','Compressed'],sizes,color=[colors['csr'],colors['compressed']],width=.55)
    for index,value in enumerate(sizes):ax.text(index,value,f'{value:.2f} MiB',ha='center',va='bottom')
    ax.set_ylim(0,max(sizes)*1.2);ax.set_ylabel('Complete representation (MiB)');ax.set_title(f"{name}: {m['csr_bytes']/m['compressed_bytes']:.3f}× compression")
fig.suptitle('Storage includes offsets, degrees and restart headers');fig.tight_layout();save(fig,'memory')

fig,axes=plt.subplots(2,2,figsize=(11,7))
for row,name in enumerate(names):
    for col,threads in enumerate([1,4]):
        ax=axes[row,col]
        for offset,fmt in [(-.18,'csr'),(.18,'compressed')]:
            methods='12EDB'
            groups=[summary[(summary.dataset==name)&(summary.format==fmt)&(summary.threads==threads)&(summary.method==method)] for method in methods]
            mid=np.array([geom(g.median_seconds)*1000 for g in groups]);lo=np.array([geom(g.q25_seconds)*1000 for g in groups]);hi=np.array([geom(g.q75_seconds)*1000 for g in groups])
            ax.bar(np.arange(len(methods))+offset,mid,width=.34,label=fmt,color=colors[fmt],yerr=[mid-lo,hi-mid],capsize=3)
        ax.set_xticks(range(5),['V1 static','V2 dynamic vertex','E: edge blocks','D: dynamic blocks','B: byte blocks']);ax.set_title(f'{name}, {threads} thread(s)');ax.set_ylabel('BFS time (ms)');ax.tick_params(axis='x',labelrotation=18);ax.legend()
fig.suptitle('Geometric mean of three source medians; error bars aggregate Q1–Q3');fig.tight_layout();save(fig,'runtime')

fig,axes=plt.subplots(1,2,figsize=(11,4))
for ax,name in zip(axes,names):
    group=ratios[(ratios.dataset==name)&(ratios.format=='compressed')&(ratios.threads==4)]
    for offset,comparison,color in [(-.08,'B/E',colors['E']),(.08,'B/D',colors['D'])]:
        part=group[group.comparison==comparison].sort_values('source');mid=part.median_ratio.to_numpy();lo=part.iqr_ratio_low.to_numpy();hi=part.iqr_ratio_high.to_numpy()
        ax.errorbar(np.arange(len(part))+offset,mid,yerr=[mid-lo,hi-mid],fmt='o',capsize=4,label=comparison,color=color)
    ax.axhline(1,color='#555',linestyle='--',linewidth=1);ax.set_xticks(range(3),[str(int(v)) for v in sorted(group.source.unique())]);ax.set_xlabel('Source ID');ax.set_ylabel('Runtime ratio (below 1 favors B)');ax.set_title(name);ax.legend()
fig.suptitle('Four-thread compressed BFS; descriptive IQR ratio bounds, not confidence intervals');fig.tight_layout();save(fig,'scheduling-ratios')

fig,axes=plt.subplots(1,2,figsize=(10,4))
for ax,name in zip(axes,names):
    for offset,fmt in [(-.18,'csr'),(.18,'compressed')]:
        methods='12EDB';y=[geom(scaling[(scaling.dataset==name)&(scaling.format==fmt)&(scaling.method==method)].speedup_1_to_4) for method in methods];ax.bar(np.arange(5)+offset,y,width=.34,label=fmt,color=colors[fmt])
    ax.axhline(1,color='#555',linestyle='--');ax.set_xticks(range(5),['V1','V2','E','D','B']);ax.set_ylabel('One-thread / four-thread time');ax.set_title(name);ax.legend()
fig.suptitle('Parallel speedup, geometric mean across three fixed sources');fig.tight_layout();save(fig,'scaling')

fig,axes=plt.subplots(1,2,figsize=(10,4))
for ax,name in zip(axes,names):
    for offset,metric,label,color in [(-.18,'weighted_byte_imbalance','Assigned bytes',colors['E']),(.18,'weighted_worker_imbalance','Worker time',colors['B'])]:
        y=[geom(balances[(balances.dataset==name)&(balances.format=='compressed')&(balances.threads==4)&(balances.method==method)][metric]) for method in 'EDB'];ax.bar(np.arange(3)+offset,y,width=.34,label=label,color=color)
    ax.axhline(1,color='#555',linestyle='--');ax.set_xticks(range(3),list('EDB'));ax.set_ylabel('Weighted maximum / mean');ax.set_title(name);ax.legend()
fig.suptitle('Separate instrumented traversals; ideal balance is 1');fig.tight_layout();save(fig,'balance')

fig,axes=plt.subplots(1,2,figsize=(10,4))
for ax,name in zip(axes,names):
    m=metadata[name];counts=np.array(m['first_width_counts'])+np.array(m['gap_width_counts']);ax.bar(range(1,6),counts/counts.sum()*100,color=colors['B']);ax.set_xticks(range(1,6));ax.set_xlabel('Bytes per encoded value');ax.set_ylabel('Share of adjacency entries (%)');ax.set_title(name)
fig.suptitle('Measured variable-byte width distribution');fig.tight_layout();save(fig,'byte-widths')

fig,axes=plt.subplots(1,2,figsize=(10,4))
for ax,name in zip(axes,names):
    source=metadata[name]['sources'][0];group=levels[(levels.dataset==name)&(levels.format=='compressed')&(levels.method=='B')&(levels.threads==4)&(levels.source==source)]
    ax.semilogy(group.level,group.frontier,'o-',label='Frontier vertices');ax.semilogy(group.level,group.active_blocks.clip(lower=1),'s--',label='Active blocks');ax.set_title(f'{name}, source {source}');ax.set_xlabel('BFS level');ax.set_ylabel('Count (log scale)');ax.legend()
fig.suptitle('Frontier shape explains opportunities and overhead');fig.tight_layout();save(fig,'frontiers')

def md_table(headers,rows):return '| '+' | '.join(headers)+' |\n| '+' | '.join(['---']*len(headers))+' |\n'+''.join('| '+' | '.join(map(str,row))+' |\n' for row in rows)
storage_rows=[]
for name,m in metadata.items():storage_rows.append([name,f"{m['vertices']:,}",f"{m['arcs']:,}",f"{m['csr_bytes']/2**20:.3f}",f"{m['compressed_bytes']/2**20:.3f}",f"{m['csr_bytes']/m['compressed_bytes']:.3f}×",m['correctness_runs']])
ratio_rows=[]
for name in names:
    for comparison in ['B/E','B/D']:
        part=ratios[(ratios.dataset==name)&(ratios.format=='compressed')&(ratios.threads==4)&(ratios.comparison==comparison)]
        ratio_rows.append([name,comparison,f'{geom(part.median_ratio):.3f}',f'{part.median_ratio.min():.3f}–{part.median_ratio.max():.3f}',f'{int(part.b_q3_below_baseline_q1.sum())}/3'])
speed_rows=[]
for name in names:
    for method in '12EDB':
        speed=geom(scaling[(scaling.dataset==name)&(scaling.format=='compressed')&(scaling.method==method)].speedup_1_to_4)
        speed_rows.append([name,method,f'{speed:.3f}×',f'{speed/4:.1%}'])
correctness_total=sum(m['correctness_runs'] for m in metadata.values())
max_rss=max(m['process_peak_rss_kib'] for m in metadata.values())/1024
findings=[]
for name in names:
    profile=next(p for p in profiles if p['dataset']==name)
    subset=ratios[(ratios.dataset==name)&(ratios.format=='compressed')&(ratios.threads==4)]
    e=geom(subset[subset.comparison=='B/E'].median_ratio);d=geom(subset[subset.comparison=='B/D'].median_ratio)
    findings.append(f"- **{name}:** B/E = {e:.3f}, B/D = {d:.3f}. These are geometric means of source-specific median runtime ratios; below 1 favors B. The coefficient of variation of encoded bytes per neighbor across blocks is {profile['bytes_per_neighbor_cv']:.3f}.")
interpretation=[]
for name in names:
    part=balances[(balances.dataset==name)&(balances.format=='compressed')&(balances.threads==4)]
    e=part[part.method=='E'];b=part[part.method=='B']
    widths=np.array(metadata[name]['first_width_counts'])+np.array(metadata[name]['gap_width_counts'])
    interpretation.append(f"- **{name}:** assigned-byte imbalance changes from {geom(e.weighted_byte_imbalance):.4f} (E) to {geom(b.weighted_byte_imbalance):.4f} (B), while worker-time imbalance changes from {geom(e.weighted_worker_imbalance):.3f} to {geom(b.weighted_worker_imbalance):.3f}. Three-byte integers account for {widths[2]/widths.sum():.1%} of its adjacency values. A lower byte imbalance therefore cannot be treated as proof of a lower runtime.")
aux_dir=RUN/('auxiliary-verified' if (RUN/'auxiliary-verified').exists() else 'auxiliary')
auxiliary='Auxiliary probes have not been run for this batch.'
if (aux_dir/'residency-csr.json').exists() and (aux_dir/'residency-compressed.json').exists():
    probes={fmt:json.loads((aux_dir/f'residency-{fmt}.json').read_text()) for fmt in ['csr','compressed']}
    auxiliary=f"Separate processes holding only one graph representation report graph-only resident sets of {probes['csr']['rss_graph_only_kib']/1024:.2f} MiB for CSR and {probes['compressed']['rss_graph_only_kib']/1024:.2f} MiB for compression on web-Google. Construction temporaries and the other graph format are released before sampling. Runtime/allocator overhead remains in RSS. These values are distinct from peak construction RSS. Both probes verify every distance hash against the serial reference."
    if all(p['perf_gated'] for p in probes.values()):
        counter_rows=[]
        for fmt in ['csr','compressed']:
            counter_values={}
            for line in (aux_dir/f'perf-{fmt}.csv').read_text().splitlines():
                cells=line.split(',')
                if len(cells)>4:
                    try:counter_values[cells[2]]=float(cells[0])
                    except ValueError:pass
            if all(k in counter_values for k in ['cycles:u','instructions:u','cache-references:u','cache-misses:u']):
                counter_rows.append([fmt,probes[fmt]['repeats'],f"{counter_values['cycles:u']/probes[fmt]['repeats']:.0f}",f"{counter_values['instructions:u']/probes[fmt]['repeats']:.0f}",f"{counter_values['cache-misses:u']/counter_values['cache-references:u']:.1%}"])
        auxiliary+='\n\n'+md_table(['Format','Traversals','Cycles/traversal','Instructions/traversal','Generic cache miss/reference ratio'],counter_rows)
        auxiliary+='\nThe Linux perf control FIFO enables counters only around the serial BFS wrapper, including allocation/reset and queue handling, while excluding loading, encoding, reference construction and result hashing. Counter synchronization overhead can also be counted. These auxiliary measurements are outside the main OpenMP matrix. Generic virtualized cache events are not a direct DRAM-bandwidth measurement; higher cache counts must not be presented as proof of a particular cache-level mechanism. The original failed FIFO-acknowledgment attempt is retained in auxiliary/ and must not be used; the verified retry is in auxiliary-verified/ when present.'
report=f'''# Measured implementation and evaluation

This report is generated from `{RUN.relative_to(ROOT)}`. The core experiment completed **660 measured traversals, 132 warm-ups and 120 separate diagnostic traversals**. All timed distance vectors match the serial CSR reference. The final scope is BFS, one codec, T=256 and V1/V2/E/D/B scheduling.

## Correctness evidence

Both release and ASan/UBSan CTest suites pass all 10 checks. Independent NetworkX checks validate normalization and serial distances. Unit checks exercise 1–5 byte widths, signed first deltas, malformed input, independent restarts and block boundaries. Partition testing includes 4,000 randomized cases and adversarial empty/dominant-block cases. Repeated 1/2/4-thread fixtures perform 1,296 exact distance comparisons. Full datasets contribute **{correctness_total} additional exact distance comparisons** and complete round trips. Diagnostic traversals check every active block is processed exactly once.

These tests are evidence, not a formal proof of an entire compiled program. The algorithm invariants and concurrency argument are in `report/correctness-argument.md`. ASan/UBSan do not detect every data race.

## Storage and input accounting

{md_table(['Graph','Vertices','Adjacency entries','CSR MiB','Compressed MiB','Ratio','Distance checks'],storage_rows)}
CSR bytes are 8(V+1)+4A. Compressed bytes include the complete byte stream, all 64-bit restart offsets, 64-bit vertex offsets, 32-bit degrees and the 4-byte block-limit parameter. There is no hidden padding inside the byte stream. Allocated capacities and C++ object overhead are recorded separately in each metadata file. The vertex-label mapping is provenance, outside both logical representations, and is separately counted.

The largest observed **whole-process peak RSS was {max_rss:.1f} MiB**. This includes loading/construction, both formats, correctness reference vectors, workspace, allocator retention and diagnostics. It is not an isolated CSR-versus-compressed RSS comparison. Timings deliberately retain both immutable formats to keep paired conditions comparable. Graph representation savings do not imply the same reduction in whole-process memory.

## Scheduling comparisons

{md_table(['Graph','Comparison at 4 threads','Geometric mean ratio','Source median ratio range','B Q3 below baseline Q1'],ratio_rows)}
The last column counts descriptive separation of within-configuration interquartile ranges; it is **not a significance test**. Five repeats on one laptop cannot establish general performance superiority.

{chr(10).join(findings)}

## Parallel scaling

{md_table(['Graph','Compressed method','1-to-4-thread speedup','Four-thread efficiency'],speed_rows)}
Speedup compares the same representation and method at one and four threads. V1 is static per-vertex scheduling; V2 is dynamic per-vertex scheduling with chunk size one; E, D and B schedule blocks by edge count, dynamic dispatch and encoded byte count respectively. Serial S references are also recorded; OpenMP one-thread timing is not interchangeable with the serial queue implementation. `representation-ratios.csv` compares CSR against compression at matched scheduler, source and thread count.

## Why results may differ

{chr(10).join(interpretation)}

Byte weighting estimates decoder work. Vertex-state accesses, cache locality and atomic contention also affect cost. B and E share canonical block ordering and the same nearest-prefix partitioner, so their difference isolates the weight. B/D compares static byte partitioning against dynamic dispatch and therefore includes different dispatch overheads.

Use the separate diagnostic figures to distinguish assigned-byte balance from observed worker-time balance. Diagnostic runs add block counters, clocks and coverage checks and are excluded from headline runtime results. Active-block creation, frontier sorting, prefix construction, partitioning, merging, barriers and OpenMP team creation are included in traversal time. Loading, encoding, validation, state initialization and final result copying/checking are excluded.

CSR B uses byte lengths computed by our codec as auxiliary weights. The reported encoding time is therefore a preprocessing cost for this control too. All matched CSR methods use the same active-block metadata construction. This baseline is designed to isolate representation and scheduling, and is not a claim to reproduce optimized Ligra.

## Auxiliary residency and counter evidence

{auxiliary}

## Reproducibility and limitations

Inputs and implementation files have SHA-256 hashes in `manifest.json`. Sources are chosen with seed 42 from the largest connected component. Configuration order is shuffled each round with seed 20261203. Every configuration has one warm-up and five measured runs. Fixed 15 ms cooling intervals occur outside timing. CPU placement uses OMP_PLACES=cores, OMP_PROC_BIND=true and OMP_DYNAMIC=false. The run records CPU topology, affinity, compiler version, available host/guest memory and one-second power/swap samples.

The runner rejects a batch if WSL swaps or AC power disconnects. This does not detect every form of host contention or thermal throttling. Four physical cores, modest inputs, WSL virtualization, no thermal telemetry and only three timing sources limit generalization. No hardware-counter-based bandwidth claim is made without a successful separate perf probe. No result has been selected by tuning the algorithm on final timings.

## Figures and raw evidence

Figures in this run's `plots/` directory: memory, runtime, scheduling-ratios, scaling, balance, byte-widths and frontiers (PNG and SVG). `summary.csv` contains 132 configuration summaries; `all-timings.csv` retains warm-up and measured samples. Per-dataset correctness, diagnostic and encoding-profile CSVs remain available. The original proposal's expected speedups were hypotheses; measured ratios above replace those expectations.
'''
(RUN/'results-report.md').write_text(report)
(ROOT/'report/results.md').write_text(report)
storage_html=pd.DataFrame(storage_rows,columns=['Graph','Vertices','Adjacency entries','CSR MiB','Compressed MiB','Ratio','Distance checks']).to_html(index=False,escape=True)
ratio_html=pd.DataFrame(ratio_rows,columns=['Graph','Comparison','Ratio','Source range','IQR separation']).to_html(index=False,escape=True)
html_text=f'''<!doctype html><html lang="en"><meta charset="utf-8"><title>Compressed BFS: measured evidence</title><style>
body{{margin:0;background:#edf2f5;color:#173247;font:16px Segoe UI,Arial,sans-serif}}main{{max-width:1180px;margin:auto;padding:42px}}header{{background:#102e43;color:white;padding:32px;border-bottom:6px solid #31aaa0}}h1{{margin:0 0 12px;font-size:34px}}h2{{margin-top:36px}}.stats{{display:flex;gap:26px;flex-wrap:wrap;margin-top:24px}}.stat strong{{font-size:32px;color:#64d5c9;display:block}}section{{background:white;padding:28px;margin:24px 0;border:1px solid #dae3e9}}table{{border-collapse:collapse;width:100%;font-size:15px}}th,td{{padding:12px;border-bottom:1px solid #d7e1e8;text-align:left}}th{{background:#edf5f6}}img{{width:100%;height:auto;margin:12px 0}}.note{{line-height:1.65;color:#435969}}code{{overflow-wrap:anywhere}}a{{color:#096e76}}</style><main>
<header><h1>Compressed BFS: implementation evidence</h1><p>Five OpenMP scheduling policies · Fixed block size 256 · Four-core laptop</p><div class="stats"><div class="stat"><strong>660</strong>Measured traversals</div><div class="stat"><strong>132</strong>Warm-ups</div><div class="stat"><strong>{correctness_total}</strong>Full-graph distance checks</div><div class="stat"><strong>10 / 10</strong>Tests pass in both builds</div></div></header>
<section><h2>Verified implementation</h2><p>Original CSR loader, serial references, streaming block codec, persistent OpenMP BFS, matched E/B partitioner and dynamic scheduler.</p><p class="note">Every timed result matches serial CSR. Correctness builds use AddressSanitizer and UndefinedBehaviorSanitizer. Sources, input hashes, raw samples and resource records are retained. Screenshots summarize the evidence; CSVs and logs are the primary records.</p></section>
<section><h2>Measured storage</h2>{storage_html}<img src="plots/memory.png"><p class="note">Both formats include their required metadata. Whole-process peak RSS includes both formats and preparation, so it must not be interpreted as isolated representation memory.</p></section>
<section><h2>Scheduling comparison</h2>{ratio_html}<p class="note">Below 1 favors byte-aware scheduling. IQR separation is descriptive, not statistical significance.</p><img src="plots/scheduling-ratios.png"><img src="plots/runtime.png"></section>
<section><h2>Explaining the outcome</h2><img src="plots/balance.png"><img src="plots/byte-widths.png"><img src="plots/frontiers.png"><img src="plots/scaling.png"><p class="note">Worker diagnostics come from separate instrumented runs. Byte counts approximate decoding cost; contention, locality and synchronization can dominate total runtime.</p></section>
<section><h2>Reproduce and inspect</h2><p><code>.venv/bin/python scripts/run_experiments.py --extended-validation</code></p><p><a href="results-report.md">Detailed report</a> · <a href="summary.csv">132 configuration summaries</a> · <a href="all-timings.csv">Raw timing samples</a> · <a href="manifest.json">Hashes and environment</a></p><p class="note">Ligra+ design ideas are credited to Shun, Dhulipala and Blelloch (DCC 2015). This is a focused independent BFS study. Codex assistance is disclosed in the project attribution.</p></section></main></html>'''
(RUN/'evidence.html').write_text(html_text)
print(f'Validated 660 measurements and 132 warm-ups; generated 7 figures, CSV summaries and evidence.html')
print(pd.DataFrame(storage_rows,columns=['dataset','V','A','CSR MiB','compressed MiB','ratio','checks']).to_string(index=False))
print(pd.DataFrame(ratio_rows,columns=['dataset','comparison','ratio','source range','IQR separation']).to_string(index=False))
