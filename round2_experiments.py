"""Round-two reviewer checks and genuine original-archive / logistic replay experiments.
Raw inputs are checksum-pinned and not redistributed. Original timestamps are naive:
a UTC tag is used only as a sortable surrogate for the source clock, not a timezone assertion.
"""
from factorykg import *
from evaluate_v2 import metric, bootstrap, select, write_csv, fit_logistic, OUT
from sensitivity import features
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from collections import Counter
import zipfile, io, gzip, hashlib, json, csv, platform, sklearn
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).parent
ARCHIVE_SHA='b3a43f457393bc9dd0c616db189d01aa55e823f202cc8ce0cd537572840644cf'
CSV_SHA='ef2477450926aa650e83a038cc81578a048a31ee22dfb858b5eab2a7883a21e6'
def load_original(path=ROOT/'data/4tu_data.zip'):
    raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        b=z.read('Production_Data.csv')
    assert hashlib.sha256(b).hexdigest()==CSV_SHA
    fmt='%Y/%m/%d %H:%M:%S.%f'
    for i,r in enumerate(csv.DictReader(io.StringIO(b.decode('ascii'))),2):
        s=datetime.strptime(r['Start Timestamp'],fmt).replace(tzinfo=timezone.utc)
        t=datetime.strptime(r['Complete Timestamp'],fmt).replace(tzinfo=timezone.utc)
        assert s<=t
        fields=[i,r['Case ID'],r['Activity'],r['Resource'],r['Start Timestamp'],r['Complete Timestamp']]
        digest=hashlib.sha256(json.dumps(fields,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        yield Event(f'E:{i}',fields[1],fields[2],fields[3],s,t,i,digest)
def fit_predict(rows,b,p):
    # Vocabulary fitted exclusively to permitted rows; never fit on test queries.
    if not rows: return [],0
    labels=[t.target.activity for t in rows]
    if len(set(labels))==1:return [labels[0]],1.
    v=DictVectorizer()
    X=v.fit_transform([features(t.source,t.previous) for t in rows])
    clf=LogisticRegression(C=1,max_iter=1000,random_state=0)
    clf.fit(X,labels)
    a=clf.predict_proba(v.transform([features(b,p)]))[0]
    return [str(clf.classes_[i]) for i in sorted(range(len(a)),key=lambda i:(-a[i],clf.classes_[i]))],float(max(a))
def fitted(rows):
    v=DictVectorizer(); labels=[t.target.activity for t in rows]
    if not rows:return lambda b,p:([],0.)
    if len(set(labels))==1:return lambda b,p:([labels[0]],1.)
    clf=LogisticRegression(C=1,max_iter=1000,random_state=0)
    clf.fit(v.fit_transform([features(t.source,t.previous) for t in rows]),labels)
    def predict(b,p):
        a=clf.predict_proba(v.transform([features(b,p)]))[0]
        return [str(clf.classes_[i]) for i in sorted(range(len(a)),key=lambda i:(-a[i],clf.classes_[i]))],float(max(a))
    return predict
def case_exp(case):
    g=G; qs=list(g.queries({case})); allowed=list(g.transitions)
    fixed=FIXED; fix=FIX; leaky={}; rolling_cache={}
    rs=[]
    for b,p,t in qs:
        other=[x for x in allowed if x.source.case!=b.case]
        prior=[x for x in other if x.target.time<=b.time]
        if b.case not in leaky:leaky[b.case]=fitted(other)
        key=(b.case,len(prior))
        # Per case, queries are ascending; identical count means identical prefix.
        if key not in rolling_cache:
            rolling_cache.clear()
            rolling_cache[key]=fitted(prior)
        r={'case':b.case,'asof':b.time.isoformat(),'current':b.activity,'previous':p.activity if p else None,'resource':b.resource,'actual':t.activity,'target_time':t.time.isoformat(),'rolling_training_n':len(prior),'leaky_training_n':len(other),'leaky_future_training_n':len(other)-len(prior),'fixed_training_n':len(fixed)}
        for k,rank_score in [('logistic',fix(b,p)),('rolling_logistic',rolling_cache[key](b,p)),('leaky_logistic',leaky[b.case](b,p))]:
            a,score=rank_score;r[k]=a[0] if a else '';r[k+'_top3']=t.activity in a[:3];r[k+'_score']=score
        for k,m,cases,bounded in [('global','global',g.train,True),('markov','markov',g.train,True),('suffix','suffix',g.train,True),('graph','graph',g.train,True),('rolling_graph','graph',set(g.cases),True),('leaky_graph','graph',set(g.cases),False),('rolling_suffix','suffix',set(g.cases),True),('leaky_suffix','suffix',set(g.cases),False)]:
            f=g.forecast(b,p,cases,m,bounded=bounded); a=f['ranking'];r[k]=a[0] if a else '';r[k+'_top3']=t.activity in a[:3];r[k+'_score']=f['confidence']
            if k in ['graph','rolling_graph','leaky_graph']:
                r[k+'_support']=f['support'];r[k+'_future']=sum(x.target.time>b.time for x in f['evidence'])
        rs.append(r)
    return rs

def exp(g,name):
    global G,FIXED,FIX
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing as mp
    G=g; FIXED=[t for t in g.transitions if t.source.case in g.train]; FIX=fitted(FIXED)
    rs=[]
    with ProcessPoolExecutor(max_workers=8,mp_context=mp.get_context("fork")) as ex:
        for i,part in enumerate(ex.map(case_exp,sorted(g.test)),1):
            rs.extend(part)
            if i%10==0:print(name,"completed cases",i,"queries",len(rs),flush=True)
    methods=['global','markov','suffix','graph','rolling_graph','leaky_graph','rolling_suffix','leaky_suffix','logistic','rolling_logistic','leaky_logistic']
    counts=lambda a,b:sum(r[a]!=r[b] for r in rs)
    result={'summary':summary(g),'query_count':len(rs),'contributing_cases':len({r['case'] for r in rs}),
        'metrics':{m:metric(rs,m) for m in methods},
        'paired95':{a+'_minus_'+b:bootstrap(rs,a,b) for a,b in [('leaky_logistic','rolling_logistic'),('rolling_logistic','logistic'),('leaky_graph','rolling_graph'),('rolling_graph','graph')]},
        'changes':{a+'_vs_'+b:counts(a,b) for a,b in [('leaky_logistic','rolling_logistic'),('rolling_logistic','logistic'),('leaky_graph','rolling_graph')]},
        'training_audit':{'leaky_future_training_occurrences':sum(r['leaky_future_training_n'] for r in rs),'queries_with_future_training':sum(r['leaky_future_training_n']>0 for r in rs),'future_selected_graph_paths':sum(r['leaky_graph_future'] for r in rs),'rolling_future_selected_paths':sum(r['rolling_graph_future'] for r in rs)},
        'selective':{m:select(rs,m) for m in ['logistic','rolling_logistic','leaky_logistic','graph','rolling_graph','suffix','rolling_suffix']}}
    write_csv(OUT/(name+'_round2_predictions.csv'),rs)
    print(name,len(rs),{m:round(result['metrics'][m]['accuracy']*100,2) for m in methods},flush=True)
    return result
def marker_audit():
    g=FactoryGraph(load());mix=[b for bs in g.cases.values() for b in bs if b.activity is None]
    return {'mixed_total':len(mix),'contains_end':sum(any(e.activity=='End' for e in b.events) for b in mix),'contains_start':sum(any(e.activity=='Start' for e in b.events) for b in mix),'contains_both':sum({'Start','End'}<={e.activity for e in b.events} for b in mix),'contains_neither':sum(not any(e.activity in ('Start','End') for e in b.events) for b in mix),'mixed_final':sum(bs[-1].activity is None for bs in g.cases.values())}
def original_example():
    g=FactoryGraph(load())
    b,p,t=next((b,p,t) for b,p,t in g.queries(g.test) if b.case=='Case109' and b.time.isoformat()=='2012-03-05T06:15:00+00:00')
    f=g.claims(b,p,g.train)
    assert f['support']==45 and f['distribution']['Turning & Milling']==17
    result={'case':b.case,'asof':b.time.isoformat(),'actual':t.activity,'forecast':f}
    (OUT/'original_example_full_distribution.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    return {'case':b.case,'asof':b.time.isoformat(),'actual':t.activity,'support':f['support'],'winner_count':17,'distribution':f['distribution'],'mode':'fixed_training_markers_retained'}
def run():
    m=marker_audit();ex=original_example()
    print('markers',m,'example',ex,flush=True)
    original=FactoryGraph(load_original()); processed=FactoryGraph(physical_events(load()))
    result={'schema':'v0.3','archive_sha256':ARCHIVE_SHA,'original_csv_sha256':CSV_SHA,'clock':'Original uses source-local naive clock with UTC tag only as sortable surrogate; cutoff 2012-03-01 source clock. No timezone asserted.',
      'marker_audit':m,'original_example':ex,'python':platform.python_version(),'sklearn':sklearn.__version__,
      'processed':exp(processed,'processed'),'original_4tu':exp(original,'original_4tu')}
    (OUT/'round2_summary.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':run()
