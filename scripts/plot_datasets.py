#!/usr/bin/env python3
"""Plot measured Part B inventory; these are not traversal performance results."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR', str(ROOT/'.cache/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

records = [r for r in json.loads((ROOT/'results/datasets/dataset-summary.json').read_text()) if r['status'] != 'deferred_memory']
labels = [r['name'].replace('-s16-ef8-seed42', ' (2¹⁶, ef=8)') for r in records]
colors = ['#26758c' if r['status']=='downloaded_verified' else '#c47831' for r in records]
fig, axes = plt.subplots(1,2,figsize=(12,4.8),sharey=True)
y = list(range(len(records)))
memory = [r['planned_csr_payload_bytes']/1024**2 for r in records]
degrees = [r['max_adjacency_degree'] for r in records]
axes[0].barh(y,memory,color=colors,height=.62)
axes[1].barh(y,degrees,color=colors,height=.62)
axes[0].set_yticks(y,labels)
axes[0].invert_yaxis()
axes[0].set(xlabel='Calculated CSR array payload (MiB)', xlim=(0,max(memory)*1.18))
axes[1].set_xscale('log')
axes[1].set(xlabel='Maximum adjacency-list length (log scale)',xlim=(1,max(degrees)*3))
for i,(m,d) in enumerate(zip(memory,degrees)):
    axes[0].text(m+.45,i,f'{m:.2f}',va='center',fontsize=9)
    axes[1].text(d*1.14,i,f'{d:,}',va='center',fontsize=9)
for ax in axes:
    ax.spines[['top','right']].set_visible(False)
    ax.grid(axis='x',alpha=.2)
    ax.set_axisbelow(True)
fig.suptitle('Part B: graph size and degree skew',fontsize=15,x=.52,y=.98)
fig.legend(handles=[Patch(color='#26758c',label='SNAP'),Patch(color='#c47831',label='Original synthetic generators')],
           loc='lower center',ncol=2,bbox_to_anchor=(.53,.065),frameon=False)
fig.text(.04,.025,'CSR = 8(V + 1) + 4A bytes. SNAP: compact IDs; synthetic: all declared vertices. 1 MiB = 2²⁰ bytes.',fontsize=9,color='#444444')
fig.tight_layout(rect=(.03,.13,.99,.94))
(ROOT/'plots').mkdir(exist_ok=True)
for ext in ('png','svg'):
    fig.savefig(ROOT/f'plots/part-b-dataset-profile.{ext}',dpi=180)
plt.close(fig)
print('Saved Part B dataset-profile PNG and SVG.')
