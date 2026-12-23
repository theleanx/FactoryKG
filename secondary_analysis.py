"""Matched pair marker comparison and equal-coverage descriptive comparison."""
import csv,gzip,json
from pathlib import Path
from evaluate_v2 import wilson
R=Path(__file__).parent/'results'
def load(name):
    return list(csv.DictReader(gzip.open(R/(name+'_predictions.csv.gz'),'rt')))
def run():
    a,b=load('primary'),load('markers')
    key=lambda r:(r['case'],r['asof'],r['target_time'],r['actual'])
    p={key(r):r for r in a};q={key(r):r for r in b};common=p.keys()&q.keys()
    metrics={}
    for m in ('graph','rolling_graph','leaky_graph','suffix','markov','logistic'):
        metrics[m]={'marker_free_correct':sum(p[k][m]==p[k]['actual'] for k in common),'markers_correct':sum(q[k][m]==q[k]['actual'] for k in common)}
    equal={}
    for n in [41,96,252,423]:
        equal[str(n)]={}
        for m in ('graph','suffix','logistic','rolling_graph','rolling_suffix'):
            x=sorted(a,key=lambda r:(-float(r[m+'_score']),r['case'],r['asof']))[:n]
            k=sum(r[m]==r['actual'] for r in x);equal[str(n)][m]={'correct':k,'accuracy':k/n,'wilson95':wilson(k,n)}
    out={'common_query_pairs':len(common),'marker_free_only':len(p)-len(common),'markers_only':len(q)-len(common),'common_metrics':metrics,'same_coverage_descriptive':equal,'tie_break':'score descending, then case ID and UTC timestamp; equal score ties arbitrary; not an operating policy'}
    (R/'secondary_analysis.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':run()
