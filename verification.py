"""Independent query-target and evidence identity consistency check from SQL + raw CSV."""
import csv,json,hashlib,sqlite3
from pathlib import Path
from factorykg import DATA,utc,CUTOFF
from evaluate import baseline_sql
con=baseline_sql(None)
with DATA.open(newline='',encoding='utf-8-sig') as f:
    source={i:r for i,r in enumerate(csv.DictReader(f),2)}
spans={}
for r in source.values():
    c=r['case:concept:name']; s=utc(r['start_timestamp']);e=utc(r['time:timestamp'])
    old=spans.get(c,(s,e));spans[c]=(min(s,old[0]),max(e,old[1]))
rs=list(csv.DictReader(open('results/predictions.csv')))
target_mismatches=evidence_mismatches=proofs=0
for r in rs:
    actual=con.execute('SELECT nt, na FROM transitions WHERE c=? AND t=?',(r['case'],r['asof'])).fetchone()
    target_mismatches+=int(actual!=(r['target_time'],r['actual']))
    for evidence in filter(None,r['evidence'].split(';')):
        _,c,t=evidence.split(':',2);proofs+=1
        rows=con.execute('SELECT a FROM buckets WHERE c=? AND t=?',(c,t)).fetchall()
        evidence_mismatches+=int(rows!=[(r['graph'],)] or c==r['case'] or utc(t)>utc(r['asof']) or spans[c][1]>=CUTOFF)
result={'heldout_rows':len(rs),'target_mismatches':target_mismatches,'evidence_occurrences':proofs,'evidence_mismatches':evidence_mismatches}
Path('results/verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(result)
assert not target_mismatches and not evidence_mismatches
