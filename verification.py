"""Independently reconstruct selected-tier distributions and target labels from raw CSV.
Does not call graph.forecast; reads the saved per-query result rows."""
import csv, json, gzip
from pathlib import Path
from collections import Counter
from factorykg import *
from evaluate_v2 import sql_raw,sql_evidence
ROOT=Path(__file__).parent
def verify():
    results={}
    for name,markerless in [('primary',True),('markers',False)]:
        g=FactoryGraph(physical_events(load()) if markerless else load())
        db=sql_raw(markerless)
        queries={(b.case,b.time.isoformat()):(b,p,t) for b,p,t in g.queries(g.test)}
        src=ROOT/'results'/f'{name}_predictions.csv.gz'
        rs=list(csv.DictReader(gzip.open(src,'rt',encoding='utf8')))
        assert len(rs)==len(queries) and len({(r['case'],r['asof']) for r in rs})==len(queries)
        checked=Counter()
        for r in rs:
            b,p,t=queries[(r['case'],r['asof'])]
            row=db.execute('select nt,na from transitions where c=? and t=?',(r['case'],r['asof'])).fetchone()
            assert row and (row['nt'],row['na'])==(r['target_time'],r['actual'])
            checked['targets']+=1
            for key,cs,bounded in [('graph',g.train,True),('rolling_graph',None,True),('leaky_graph',None,False)]:
                tier,paths=sql_evidence(db,b,p,cs,b.time,bounded)
                counts=Counter(x['na'] for x in paths)
                ranked=sorted(counts,key=lambda k:(-counts[k],k))
                assert tier==r[key+'_tier'] and len(paths)==int(r[key+'_support'])
                assert dict(counts)==json.loads(r[key+'_distribution'])
                assert (ranked[0] if ranked else '')==r[key]
                assert sum(utc(x['nt'])>b.time for x in paths)==int(r[key+'_future'])
                checked[key+'_queries']+=1;checked[key+'_paths']+=len(paths)
        db.close();results[name]=dict(checked)
    (ROOT/'results'/'revision_verification.json').write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps(results,indent=2))
if __name__=='__main__':verify()
