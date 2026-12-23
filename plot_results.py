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
fig,ax=plt.subplots(figsize=(4.2,2.75));ax.set_xlim(0,12);ax.set_ylim(0,8);ax.axis('off')
def box(x,y,w,h,t,fc='#eef3f4'):
 ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=.05,rounding_size=.10',facecolor=fc,edgecolor='#244b62',linewidth=1));ax.text(x,y,t,ha='center',va='center',fontsize=8)
def arr(a,b,label='',pos=None):
 ax.annotate('',xy=b,xytext=a,arrowprops={'arrowstyle':'->','lw':1,'color':'#244b62'})
 if label:ax.text(*(pos or ((a[0]+b[0])/2,(a[1]+b[1])/2)),label,fontsize=6.8,ha='center',va='center',bbox={'fc':'white','ec':'none','pad':.4})
box(6,7.35,4.3,.72,'Production case c')
box(3.1,5.8,3.4,.88,'Bucket u\ncompletion t(u)')
box(8.9,5.8,3.4,.88,'Bucket v\ncompletion t(v)')
arr((4.7,6.96),(3.5,6.25),'HAS_BUCKET',(3.9,6.64));arr((7.3,6.96),(8.5,6.25),'HAS_BUCKET',(8.1,6.64))
arr((4.82,5.8),(7.17,5.8),'NEXT_BUCKET',(6,6.06))
box(3.1,4.05,3.35,.72,'Source event(s)');box(8.9,4.05,3.35,.72,'Target event(s)')
arr((3.1,5.35),(3.1,4.43),'HAS_EVENT',(3.1,4.9));arr((8.9,5.35),(8.9,4.43),'HAS_EVENT',(8.9,4.9))
box(1.6,2.65,2.8,.74,'Activity label');box(4.65,2.65,2.8,.74,'Resource ID');box(8.9,2.65,3.4,.85,'Target row + SHA-256')
arr((2.4,3.67),(1.6,3.03),'ACTIVITY',(1.72,3.47));arr((3.8,3.67),(4.65,3.03),'RESOURCE',(4.62,3.47));arr((8.9,3.67),(8.9,3.08))
box(6,.92,11.2,1.02,'Eligible transition: other case, t(v) ≤ query time\nReturn full next-label distribution + all matching paths','#e2eee9')
arr((3.1,2.25),(4.1,1.45));arr((8.9,2.2),(7.9,1.45))
fig.savefig(F/'architecture.png',dpi=340,bbox_inches='tight',pad_inches=.03);plt.close(fig)
fig,ax=plt.subplots(figsize=(4.1,2.65))
for m,label,color,marker in [('graph','Fixed graph','#1f5a70','o'),('suffix','Fixed suffix','#d68138','s'),('logistic','Fixed logistic','#6368ac','^'),('rolling_graph','Rolling graph','#32846e','D'),('rolling_suffix','Rolling suffix','#a9526b','v')]:
 a=[x for x in s['selective'][m] if x['n']]
 ax.plot([100*x['coverage'] for x in a],[100*x['accuracy'] for x in a],marker=marker,ms=3.3,lw=1.1,label=label,color=color)
ax.set_xlim(0,80);ax.set_ylim(45,105);ax.set_xlabel('Coverage (%)');ax.set_ylabel('Accuracy on retained forecasts (%)');ax.grid(alpha=.2);ax.legend(fontsize=6.6,loc='upper right',ncols=2,frameon=False);fig.tight_layout()
fig.savefig(F/'selective.png',dpi=340);plt.close(fig)
