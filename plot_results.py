"""Regenerate revised figures from actual executed benchmark outputs."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
ROOT=Path(__file__).parent
R=ROOT/'results'; F=ROOT/'figures';F.mkdir(exist_ok=True)
s=json.loads((R/'revision_summary.json').read_text())['primary']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(figsize=(4.2,3.18));ax.set_xlim(0,12);ax.set_ylim(0,10);ax.axis('off')
def box(x,y,w,h,t,fc='#eef3f4'):
 ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=.04,rounding_size=.10',facecolor=fc,edgecolor='#244b62',linewidth=1));ax.text(x,y,t,ha='center',va='center',fontsize=8)
def arr(a,b):
 ax.annotate('',xy=b,xytext=a,arrowprops={'arrowstyle':'->','lw':1,'color':'#244b62','shrinkA':0,'shrinkB':0})
def label(x,y,t):ax.text(x,y,t,fontsize=6.4,ha='center',va='center')
box(6,9.25,4.5,.72,'Production case c')
box(2.85,7.1,3.4,.95,'Bucket u\ncompletion t(u)')
box(9.15,7.1,3.4,.95,'Bucket v\ncompletion t(v)')
arr((4.65,8.86),(2.85,7.59));arr((7.35,8.86),(9.15,7.59))
label(2.3,8.48,'HAS_BUCKET');label(9.7,8.48,'HAS_BUCKET')
arr((4.58,7.1),(7.42,7.1));label(6,7.43,'NEXT_BUCKET')
box(2.85,4.97,3.4,.80,'Source event(s)');box(9.15,4.97,3.4,.80,'Target event(s)')
arr((2.85,6.6),(2.85,5.39));arr((9.15,6.6),(9.15,5.39))
label(4.02,6.02,'HAS_EVENT');label(7.98,6.02,'HAS_EVENT')
box(1.5,2.83,2.65,.85,'Activity\nlabel');box(4.6,2.83,2.65,.85,'Resource\nID');box(9.15,2.83,3.4,1.0,'Raw row locator\n+ SHA-256')
arr((2.2,4.54),(1.5,3.28));arr((3.5,4.54),(4.6,3.28));arr((9.15,4.54),(9.15,3.36))
label(.95,3.95,'ACTIVITY');label(5.25,3.95,'RESOURCE')
box(6,.82,11.3,1.13,'Other case; target completion ≤ query time\nReturn all matched paths and label distribution','#e2eee9')
arr((2.85,2.34),(4.1,1.41));arr((9.15,2.28),(7.9,1.41))
fig.savefig(F/'architecture.png',dpi=340,bbox_inches='tight',pad_inches=.03);plt.close(fig)
fig,ax=plt.subplots(figsize=(4.1,2.65))
for m,label,color,marker in [('graph','Fixed graph','#1f5a70','o'),('suffix','Fixed suffix','#d68138','s'),('logistic','Fixed logistic','#6368ac','^'),('rolling_graph','Rolling graph','#32846e','D'),('rolling_suffix','Rolling suffix','#a9526b','v')]:
 a=[x for x in s['selective'][m] if x['n']>=20]
 ax.plot([100*x['coverage'] for x in a],[100*x['accuracy'] for x in a],marker=marker,ms=3.3,lw=1.1,label=label,color=color)
ax.set_xlim(0,80);ax.set_ylim(45,95);ax.set_xlabel('Coverage (%)');ax.set_ylabel('Accuracy on retained forecasts (%)');ax.grid(alpha=.2);ax.legend(fontsize=6.6,loc='upper right',ncols=2,frameon=False);fig.tight_layout()
fig.savefig(F/'selective.png',dpi=340);plt.close(fig)
