"""Reproduce held-out forecasting and temporal evidence audit. Requires no external packages."""
import csv,json,random,sqlite3,statistics,time,platform,collections,hashlib
from pathlib import Path
from factorykg import *
RESULTS=Path(__file__).parent/"results"
def baseline_sql(g):
    # Independent relational reconstruction from raw source columns, SQL windowing,
    # not graph edge records. Equal-information comparator for strict activity support.
    con=sqlite3.connect(":memory:")
    con.execute("CREATE TABLE raw(c TEXT,t TEXT,a TEXT)")
    with DATA.open(newline="",encoding="utf-8-sig") as f:
        con.executemany("INSERT INTO raw VALUES(?,?,?)",((r["case:concept:name"],utc(r["time:timestamp"]).isoformat(),r["Activity"]) for r in csv.DictReader(f)))
    con.executescript("""CREATE TABLE buckets AS SELECT c,t,CASE WHEN count(DISTINCT a)=1 THEN min(a) END a FROM raw GROUP BY c,t;
       CREATE TABLE transitions AS SELECT * FROM (SELECT c,t,a,lead(t) OVER(PARTITION BY c ORDER BY t) nt,
          lead(a) OVER(PARTITION BY c ORDER BY t) na FROM buckets) WHERE a IS NOT NULL AND na IS NOT NULL;
       CREATE INDEX ix ON transitions(a,nt,c);""")
    return con
def boot(records,a,b,reps=2000):
    groups=collections.defaultdict(list)
    for r in records: groups[r["case"]].append(r)
    cs=sorted(groups);rng=random.Random(2718);d=[]
    for j in range(reps):
        sample=rng.choices(cs,k=len(cs))
        n=sum(len(groups[c]) for c in sample)
        d.append(sum(int(x[a]==x["actual"])-int(x[b]==x["actual"]) for c in sample for x in groups[c])/n)
    d.sort()
    return [d[int(.025*reps)],d[int(.975*reps)-1]]
def run():
    g=FactoryGraph(load()); s=summary(g)
    con=baseline_sql(g); rs=[]; all_cases=set(g.cases); timing=[]; audit_timing=[]
    strict_future=loose_future=strict_count=loose_count=sql_mismatch=loose_queries=0
    evidence_count=0; invalid_proofs=0
    for b,p,target in g.queries(g.test):
        r={"case":b.case,"asof":b.time.isoformat(),"activity":b.activity,"resource":b.resource or "",
           "actual":target.activity,"target_time":target.time.isoformat()}
        for method in ["global","markov","suffix","graph"]:
            t0=time.perf_counter_ns()
            result=g.forecast(b,p,g.train,method)
            if method=="graph": timing.append((time.perf_counter_ns()-t0)/1e6); graph=result
            r[method]=result["ranking"][0] if result["ranking"] else ""
            r[method+"_top3"]=target.activity in result["ranking"][:3]
        r.update(tier=graph["tier"],support=graph["support"],confidence=graph["confidence"],
          evidence=";".join(t.target.id for t in graph["evidence"]))
        for t in graph["evidence"]:
            evidence_count+=1
            invalid_proofs+=int(t.target.time>b.time or t.source.case==b.case or t.target.activity!=r["graph"] or t.source.case not in g.train)
        t0=time.perf_counter_ns()
        strict=g.evidence(b,all_cases,b.time)
        audit_timing.append((time.perf_counter_ns()-t0)/1e6)
        loose=g.evidence(b,all_cases,b.time,bounded=False)
        oracle=con.execute("SELECT c,t,nt FROM transitions WHERE a=? AND c<>? AND nt<=?",(b.activity,b.case,b.time.isoformat())).fetchall()
        sql_mismatch+=int(set(oracle)!={t.key for t in strict})
        sf=sum(t.target.time>b.time for t in strict); lf=sum(t.target.time>b.time for t in loose)
        strict_future+=sf;loose_future+=lf;strict_count+=len(strict);loose_count+=len(loose);loose_queries+=int(lf>0)
        r.update(strict_candidates=len(strict),unbounded_candidates=len(loose),unbounded_future=lf,sql_match=set(oracle)=={t.key for t in strict})
        rs.append(r)
    n=len(rs)
    metrics={m:{"correct":sum(x[m]==x["actual"] for x in rs),"accuracy":sum(x[m]==x["actual"] for x in rs)/n,
      "top3":sum(x[m+"_top3"] for x in rs)/n} for m in ["global","markov","suffix","graph"]}
    for m in metrics:
        labels=set(r["actual"] for r in rs);f=[]
        for l in labels:
            tp=sum(r[m]==l and r["actual"]==l for r in rs); fp=sum(r[m]==l and r["actual"]!=l for r in rs);fn=sum(r[m]!=l and r["actual"]==l for r in rs)
            f.append(2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
        metrics[m]["macro_f1"]=statistics.mean(f)
    coverage={}
    for c in [.5,.6,.7,.8,.9]:
        sub=[r for r in rs if r["confidence"]>=c]
        coverage[str(c)]={"n":len(sub),"coverage":len(sub)/n,"accuracy":sum(r["graph"]==r["actual"] for r in sub)/len(sub) if sub else None}
    s.update({"queries":n,"test_cases_with_queries":len({r['case'] for r in rs}),"test_possible_adjacent_pairs":sum(len(g.cases[c])-1 for c in g.test),
      "metrics":metrics,"graph_minus_suffix_case_bootstrap_95ci":boot(rs,"graph","suffix"),"graph_minus_markov_case_bootstrap_95ci":boot(rs,"graph","markov"),
      "selective":coverage,"tiers":dict(collections.Counter(r["tier"] for r in rs)),"audit":{"strict_candidates":strict_count,"unbounded_candidates":loose_count,
      "strict_future":strict_future,"unbounded_future":loose_future,"queries_with_future":loose_queries,"sql_set_mismatches":sql_mismatch,
      "forecast_winning_evidence_occurrences":evidence_count,"invalid_forecast_proof_occurrences":invalid_proofs},
      "timing_ms":{"forecast_median":statistics.median(timing),"forecast_p95":sorted(timing)[int(.95*n)-1],"activity_lookup_median":statistics.median(audit_timing),
      "activity_lookup_p95":sorted(audit_timing)[int(.95*n)-1]},"python":platform.python_version(),"platform":platform.platform(),"data_sha256":SHA256})
    RESULTS.mkdir(exist_ok=True)
    with (RESULTS/"predictions.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
    (RESULTS/"summary.json").write_text(json.dumps(s,indent=2)+"\n")
    print(json.dumps(s,indent=2))
if __name__=="__main__": run()
