from pathlib import Path
import json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch
root=Path(__file__).parent; f=root/'figures';s=json.loads((root/'results/summary.json').read_text())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,'axes.labelsize':9,'xtick.labelsize':8,'ytick.labelsize':8})
fig,ax=plt.subplots(figsize=(4.1,3.3));ax.set_xlim(0,10);ax.set_ylim(0,10);ax.axis('off')
def box(x,y,w,h,t,fc='#edf3f5'):
  ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=.04,rounding_size=.12',facecolor=fc,edgecolor='#233d4f',linewidth=1))
  ax.text(x,y,t,ha='center',va='center',fontsize=8)
def arr(a,b):ax.annotate('',xy=b,xytext=a,arrowprops={'arrowstyle':'->','lw':1,'color':'#233d4f'})
box(5,9.05,8.4,1,'CSV: case, activity, resource, timestamps')
box(5,7.45,8.4,1.05,'UTC completion buckets\nsource row + fingerprint')
arr((5,8.55),(5,7.99))
box(1.7,5.65,2.6,.95,'Case / bucket');box(5,5.65,2.7,.95,'Event');box(8.3,5.65,2.6,.95,'Activity / resource')
arr((3.0,5.65),(3.65,5.65));arr((6.35,5.65),(7,5.65));arr((5,6.9),(5,6.15))
box(5,3.95,8.4,1.05,'NEXT_BUCKET paths\nvisible when target completion ≤ as-of')
arr((1.7,5.15),(3.2,4.48));arr((5,5.15),(5,4.48))
box(5,2.3,8.4,1.05,'Context matching + fixed fallback\nranked next activities; support share')
arr((5,3.42),(5,2.83))
box(5,.65,8.4,1.05,'Read-only tool API\nevidence IDs, timestamps, abstention',fc='#e0eee9')
arr((5,1.77),(5,1.18));fig.savefig(f/'architecture.png',dpi=300,bbox_inches='tight',pad_inches=.03);plt.close(fig)
fig,ax=plt.subplots(figsize=(4.0,2.3));n=['Global','Markov','Suffix','Graph','Logistic'];logistic=json.loads((root/'results/sensitivity.json').read_text())['splits'][1]['metrics']['logistic'];a=[100*s['metrics'][m]['accuracy'] for m in ['global','markov','suffix','graph']]+[100*logistic['top1']];top3=[100*s['metrics'][m]['top3'] for m in ['global','markov','suffix','graph']]+[100*logistic['top3']];x=np.arange(len(n));ax.bar(x-.17,a,.34,label='Top-1',color='#28566e');ax.bar(x+.17,top3,.34,label='Top-3',color='#9ab6bd');ax.set_ylim(0,100);ax.set_ylabel('Accuracy (%)');ax.set_xticks(x,n);ax.legend(loc='upper left',frameon=False,ncols=2,fontsize=8);ax.grid(axis='y',alpha=.2);fig.tight_layout();fig.savefig(f/'accuracy.png',dpi=300);plt.close(fig)
fig,ax=plt.subplots(figsize=(4.0,2.3));vals=s['selective'];threshold=[float(i) for i in vals];ax.plot(threshold,[100*z['coverage'] for z in vals.values()],marker='o',color='#28566e',label='Coverage');ax.plot(threshold,[100*z['accuracy'] for z in vals.values()],marker='s',color='#a8542e',label='Accuracy on retained');ax.set_ylim(0,100);ax.set_xlabel('Minimum support share');ax.set_ylabel('Percent');ax.set_xticks(threshold);ax.grid(alpha=.2);ax.legend(frameon=False,fontsize=8);fig.tight_layout();fig.savefig(f/'selective.png',dpi=300);plt.close(fig)
