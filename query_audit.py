"""Independent SQL reconstruction of test cohort, query keys and query context.
Does not use graph objects until comparing resulting record sets.
A consistency check on the same CSV/specification, not external ground truth.
"""
import csv,sqlite3,json
from pathlib import Path
from datetime import datetime,timezone
from factorykg import DATA,CUTOFF,FactoryGraph,load,physical_events
ROOT=Path(__file__).parent
def iso(s):return datetime.fromisoformat(s).astimezone(timezone.utc).isoformat()
def audit(markerless):
    db=sqlite3.connect(':memory:')
    db.execute('create table events(c text,a text,r text,s text,t text)')
    with DATA.open(newline='',encoding='utf-8-sig') as f:
        db.executemany('insert into events values(?,?,?,?,?)',[(r['case:concept:name'],r['Activity'],r['Resource'],iso(r['start_timestamp']),iso(r['time:timestamp'])) for r in csv.DictReader(f) if not markerless or r['Activity'] not in ('Start','End')])
    sql_test={r[0] for r in db.execute('select c from events group by c having min(s)>=?',(CUTOFF.isoformat(),))}
    sql_train={r[0] for r in db.execute('select c from events group by c having max(t)<?',(CUTOFF.isoformat(),))}
    db.executescript('''create table buckets as select c,t,case when count(distinct a)=1 then min(a) end a,case when count(distinct r)=1 then min(r) end r from events group by c,t;
    create table pairs as select c,t,a,r,lag(a) over(partition by c order by t) p,lead(t) over(partition by c order by t) nt,lead(a) over(partition by c order by t) na from buckets;''')
    sql={row for row in db.execute('select c,t,a,r,p,nt,na from pairs where a is not null and na is not null') if row[0] in sql_test}
    ev=list(load());g=FactoryGraph(physical_events(ev) if markerless else ev)
    graph={(b.case,b.time.isoformat(),b.activity,b.resource,p.activity if p else None,t.time.isoformat(),t.activity) for b,p,t in g.queries(g.test)}
    return {'sql_test_cases':len(sql_test),'sql_reference_cases':len(sql_train),'sql_query_count':len(sql),'graph_query_count':len(graph),'query_context_missing_from_graph':len(sql-graph),'query_context_missing_from_sql':len(graph-sql),'test_case_set_mismatch':len(sql_test^g.test),'reference_case_set_mismatch':len(sql_train^g.train)}
if __name__=='__main__':
    r={'markers_removed':audit(True),'markers_retained':audit(False)}
    (ROOT/'results/query_audit.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(r,indent=2))
    assert all(v[k]==0 for v in r.values() for k in v if 'missing_from' in k or 'mismatch' in k)
