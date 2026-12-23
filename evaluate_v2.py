"""FactoryKG v0.2: actual forecasting leakage, marker/ablation/selective experiments.
Primary cohort marker-free; original marker-retained cohort retained as sensitivity.
No model/tier chosen from test results. All comparisons exclude the queried case.
"""
from factorykg import *
from sensitivity import features
import csv, json, gzip, math, random, statistics, sqlite3, platform
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
import sklearn
from collections import Counter,defaultdict
OUT=Path(__file__).parent/'results'
METHODS=['global','markov','suffix','graph','logistic','rolling_graph','leaky_graph','rolling_suffix','leaky_suffix']
THRESHOLDS=[.5,.6,.7,.8,.9]
ORDERS={'default':['joint','resource','suffix','activity','global'],'suffix_first':['joint','suffix','resource','activity','global'],'no_joint':['resource','suffix','activity','global'],'no_resource':['suffix','activity','global'],'activity_only':['activity','global']}
def metric(rs,m):
    ys={x['actual'] for x in rs};n=len(rs)
    return {'n':n,'correct':sum(x[m]==x['actual'] for x in rs),
      'accuracy':sum(x[m]==x['actual'] for x in rs)/n,'top3':sum(x[m+'_top3'] for x in rs)/n,
      'macro_f1':statistics.mean([2*sum(x[m]==l and x['actual']==l for x in rs)/(sum(x[m]==l for x in rs)+sum(x['actual']==l for x in rs)) for l in ys])}
def wilson(k,n):
    if not n:return None
    z=1.959963984540054;p=k/n;d=1+z*z/n
    c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [c-h,c+h]
def bootstrap(rs, m, compare=None, threshold=None, reps=2000):
    groups=defaultdict(list)
    for r in rs:groups[r['case']].append(r)
    ids=sorted(groups); stats=[]
    for key in ids:
        x=groups[key]
        if threshold is not None:x=[r for r in x if r[m+'_score']>=threshold]
        stats.append((sum(int(r[m]==r['actual'])-(int(r[compare]==r['actual']) if compare else 0) for r in x),len(x)))
    rng=random.Random(2718);v=[]
    for _ in range(reps):
        a=rng.choices(stats,k=len(stats));n=sum(s[1] for s in a)
        if n:v.append(sum(s[0] for s in a)/n)
    v.sort()
    return [v[int(.025*len(v))],v[min(len(v)-1,int(.975*len(v)))]] if v else None
def select(rs,m):
    result=[]
    for t in THRESHOLDS:
        a=[r for r in rs if r[m+'_score']>=t];n=len(a);k=sum(r[m]==r['actual'] for r in a)
        result.append(dict(threshold=t,n=n,correct=k,coverage=n/len(rs),accuracy=k/n if n else None,wilson95=wilson(k,n),case_bootstrap95=bootstrap(rs,m,threshold=t)))
    return result
def write_csv(path, rows):
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    path.with_suffix(path.suffix+'.gz').write_bytes(gzip.compress(path.read_bytes(),mtime=0))
def sql_raw(markerless):
    # Re-express all context tiers in SQL from raw columns, no graph transitions.
    db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
    db.execute('create table events(c text,t text,a text,r text)')
    with DATA.open(newline='',encoding='utf-8-sig') as f:
        db.executemany('insert into events values(?,?,?,?)',[(r['case:concept:name'],utc(r['time:timestamp']).isoformat(),r['Activity'],r['Resource']) for r in csv.DictReader(f) if not markerless or r['Activity'] not in ('Start','End')])
    db.executescript('''create table buckets as select c,t,case when count(distinct a)=1 then min(a) end a,case when count(distinct r)=1 then min(r) end r from events group by c,t;
    create table transitions as select * from (select c,t,a,r,lag(a) over(partition by c order by t) p,lead(t) over(partition by c order by t) nt,lead(a) over(partition by c order by t) na from buckets) where a is not null and na is not null;
    create index ix on transitions(a,nt,c);''')
    return db
def sql_evidence(db,b,p,cases,asof,bounded,minimum=5):
    args=[b.case];cond='c<>?'
    if cases is not None:cond+=' and c in ('+','.join('?'*len(cases))+')';args+=sorted(cases)
    if bounded:cond+=' and nt<=?';args.append(asof.isoformat())
    for tier,add,extra in [('joint',' and a=? and p=? and r=?',[b.activity,p.activity if p else None,b.resource]),('resource',' and a=? and r=?',[b.activity,b.resource]),('suffix',' and a=? and p=?',[b.activity,p.activity if p else None]),('activity',' and a=?',[b.activity]),('global','',[])]:
        rows=db.execute('select c,t,nt,na from transitions where '+cond+add,args+extra).fetchall()
        if len(rows)>=minimum or tier=='global':return tier,rows
def fit_logistic(g,qs):
    train=list(g.queries(g.train));clf=make_pipeline(DictVectorizer(),LogisticRegression(C=1,max_iter=1000,random_state=0))
    clf.fit([features(b,p) for b,p,t in train],[t.activity for b,p,t in train])
    pred=clf.predict_proba([features(b,p) for b,p,t in qs]);labels=clf.classes_
    return [(list(labels[sorted(range(len(labels)),key=lambda i:(-row[i],labels[i]))]),float(max(row))) for row in pred]
def experiment(g, name, markerless, qs=None, detailed=True):
    qs=list(g.queries(g.test)) if qs is None else qs
    allcases=set(g.cases); db=sql_raw(markerless) if detailed else None
    lp=fit_logistic(g,qs)
    rs=[]; audits=Counter(); ablations=defaultdict(list); example=None; failed=None
    for (b,p,t),(lr,ls) in zip(qs,lp):
        r={'case':b.case,'asof':b.time.isoformat(),'current':b.activity,'previous':p.activity if p else None,'resource':b.resource,'actual':t.activity,'target_time':t.time.isoformat()}
        for key,m,cases,bounded in [('global','global',g.train,True),('markov','markov',g.train,True),('suffix','suffix',g.train,True),('graph','graph',g.train,True),('rolling_graph','graph',allcases,True),('leaky_graph','graph',allcases,False),('rolling_suffix','suffix',allcases,True),('leaky_suffix','suffix',allcases,False)]:
            f=g.forecast(b,p,cases,m,bounded=bounded)
            ranking=f['ranking'];r[key]=ranking[0] if ranking else '';r[key+'_top3']=t.activity in ranking[:3];r[key+'_score']=f['confidence']
            if key in ('graph','rolling_graph','leaky_graph'):
                r[key+'_tier']=f['tier'];r[key+'_support']=f['support'];r[key+'_distribution']=json.dumps(f['distribution'],sort_keys=True,ensure_ascii=False)
                r[key+'_future']=sum(x.target.time>b.time for x in f['evidence'])
                r[key+'_future_winning']=sum(x.target.time>b.time and x.target.activity==r[key] for x in f['evidence'])
                if detailed:
                    # Full selected-tier path set, distribution and tier, independently reconstructed from CSV via SQL.
                    tier,rows=sql_evidence(db,b,p,g.train if key=='graph' else None,b.time,bounded)
                    a={(x['c'],x['t'],x['nt'],x['na']) for x in rows}
                    z={(*x.key,x.target.activity) for x in f['evidence']}
                    audits[key+'_sql_mismatch']+=int(tier!=f['tier'] or a!=z or dict(Counter(x['na'] for x in rows))!=f['distribution'])
                    audits[key+'_evidence_occurrences']+=f['support'];audits[key+'_future_occurrences']+=r[key+'_future'];audits[key+'_future_winning']+=r[key+'_future_winning'];audits[key+'_queries_with_future']+=int(r[key+'_future']>0)
                    if key=='rolling_graph':
                        if b.case=='Case109' and b.time.isoformat()=='2012-03-05T06:15:00+00:00':
                            example={'query':dict(r),'forecast':g.claims(b,p,allcases)}
                        if failed is None and r[key]!=t.activity and f['confidence']>=.8 and f['support']>=5 and len(f['distribution'])>1:
                            failed={'query':dict(r),'forecast':g.claims(b,p,allcases)}
        r['logistic']=lr[0];r['logistic_top3']=t.activity in lr[:3];r['logistic_score']=ls
        if detailed:
            row=db.execute('select nt,na from transitions where c=? and t=?',(b.case,b.time.isoformat())).fetchone()
            audits['target_sql_mismatch']+=int(row is None or (row['nt'],row['na'])!=(r['target_time'],r['actual']))
            # Isolate future-only vs historically available in selected tiers and decision flips.
            audits['changed_winner']+=int(r['rolling_graph']!=r['leaky_graph'])
            audits['leak_corrects']+=int(r['rolling_graph']!=t.activity and r['leaky_graph']==t.activity)
            audits['leak_breaks']+=int(r['rolling_graph']==t.activity and r['leaky_graph']!=t.activity)
            for ordername,order in ORDERS.items():
                for threshold in (1,3,5,10,20):
                    f=g.forecast(b,p,allcases,bounded=True,min_support=threshold,order=order)
                    ablations[(ordername,threshold)].append((int(bool(f['ranking']) and f['ranking'][0]==t.activity),f['tier'],f['support']))
        rs.append(r)
    metrics={m:metric(rs,m) for m in METHODS}
    result={'summary':summary(g),'query_count':len(rs),'test_cases_with_queries':len({r['case'] for r in rs}),'metrics':metrics,
        'paired95':{'leaky_minus_rolling_graph':bootstrap(rs,'leaky_graph','rolling_graph'),'rolling_minus_fixed_graph':bootstrap(rs,'rolling_graph','graph'),'fixed_graph_minus_suffix':bootstrap(rs,'graph','suffix'),'rolling_graph_minus_rolling_suffix':bootstrap(rs,'rolling_graph','rolling_suffix'),'leaky_minus_rolling_suffix':bootstrap(rs,'leaky_suffix','rolling_suffix')},
        'selective':{m:select(rs,m) for m in ('graph','suffix','logistic','rolling_graph','rolling_suffix')}}
    if detailed:
        result['audit']=dict(audits)
        result['ablation']=[dict(order=k[0],minimum=k[1],correct=sum(x[0] for x in v),accuracy=sum(x[0] for x in v)/len(v),tiers=dict(Counter(x[1] for x in v)),median_support=statistics.median(x[2] for x in v)) for k,v in ablations.items()]
        write_csv(OUT/(name+'_predictions.csv'),rs)
        if example: (OUT/(name+'_example_original.json')).write_text(json.dumps(example,indent=2,ensure_ascii=False)+'\n')
        if failed: (OUT/(name+'_failed_example.json')).write_text(json.dumps(failed,indent=2,ensure_ascii=False)+'\n')
        # successful example with full alternatives; prefer a matched strong example.
        for (b,p,t),r in zip(qs,rs):
            if r['rolling_graph']==t.activity and .6<=r['rolling_graph_score']<1 and r['rolling_graph_support']>=5:
                (OUT/(name+'_success_example.json')).write_text(json.dumps({'query':r,'forecast':g.claims(b,p,allcases)},indent=2,ensure_ascii=False)+'\n');break
        db.close()
    return result
def run():
    all_events=list(load()); full=FactoryGraph(all_events);g=FactoryGraph(physical_events(all_events))
    mix=[b for bs in full.cases.values() for b in bs if b.activity is None]
    marker={'start_rows':sum(e.activity=='Start' for e in all_events),'end_rows':sum(e.activity=='End' for e in all_events),'mixed_with_marker':sum(any(e.activity in ('Start','End') for e in b.events) for b in mix),'mixed_without_marker':sum(not any(e.activity in ('Start','End') for e in b.events) for b in mix),
       'final_bucket_mixed_before':sum(bs[-1].activity is None for bs in full.cases.values()),'final_bucket_mixed_after':sum(bs[-1].activity is None for bs in g.cases.values()),'eligible_final_target_before':sum(len(bs)>1 and bool(bs[-1].activity and bs[-2].activity) for bs in full.cases.values()),'eligible_final_target_after':sum(len(bs)>1 and bool(bs[-1].activity and bs[-2].activity) for bs in g.cases.values()),
       'primary_possible_pairs':sum(len(g.cases[c])-1 for c in g.test),'retained_possible_pairs':sum(len(full.cases[c])-1 for c in full.test),'same_partition': g.train==full.train and g.test==full.test}
    result={'schema':'v0.2','input_sha256':SHA256,'marker_audit':marker,'python':platform.python_version(),'sklearn':sklearn.__version__}
    result['primary']=experiment(g,'primary',True)
    result['markers_retained']=experiment(full,'markers',False)
    cross=set(g.cases)-g.train-g.test
    def cohort(cs):
        v=[(g.spans[c][1]-g.spans[c][0]).total_seconds()/86400 for c in cs]
        return {'cases':len(cs),'median_duration_days':statistics.median(v),'mean_duration_days':statistics.mean(v)}
    result['cohorts']={'train':cohort(g.train),'test':cohort(g.test),'crossing':cohort(cross)}
    extra=[q for q in g.queries(g.test|cross) if q[0].time>=CUTOFF]
    result['crossing_included']=experiment(g,'crossing',True,extra,detailed=False)
    result['cutoff_sensitivity']=[]
    for day in ['2012-02-22','2012-03-08']:
        gg=FactoryGraph(physical_events(all_events),utc(day+'T00:00:00+00:00'))
        result['cutoff_sensitivity'].append({'cutoff':day,'train':len(gg.train),'test':len(gg.test),'crossing':len(gg.cases)-len(gg.train)-len(gg.test),'result':experiment(gg,'unused',True,detailed=False)})
    (OUT/'revision_summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ['primary','markers_retained','crossing_included','cutoff_sensitivity']},indent=2))
    for k in ['primary','markers_retained','crossing_included']:print(k,result[k]['query_count'],{m:round(x['accuracy']*100,2) for m,x in result[k]['metrics'].items()},result[k].get('audit'))
if __name__=='__main__':run()
