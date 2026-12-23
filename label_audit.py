"""Exploratory cross-export label audit; NOT a reconstruction of original 4TU ZIP.
The alternate public export has no start times or worker column. The paired
granularity experiment uses identical fine-label eligible pairs and a completion-
based split on that export, independent of the primary processed mirror.
"""
import csv,json,hashlib,re,datetime as dt,statistics
from collections import defaultdict,Counter
from pathlib import Path
from factorykg import DATA,utc,CUTOFF
ALT=DATA.parent/'Production_Event_Log.csv'
ALT_SHA='c9582d2c249596eb3f86c9ef2afbc92024a7d0e1f01d17712e699508211dc8b3'
def coarse(a):return re.sub(r' - (?:Machine [0-9]+[A-Za-z]*|Manual|Q\.C\.|Weighting)$','',a)
def time(r):return dt.datetime.strptime(r['timestamp'],'%d-%m-%y %H:%M')
def run():
    assert hashlib.sha256(ALT.read_bytes()).hexdigest()==ALT_SHA
    raw=list(csv.DictReader(ALT.open()));proc=list(csv.DictReader(DATA.open()))
    idx=defaultdict(list);p=defaultdict(set)
    for r in proc:
        if r['Activity'] not in ('Start','End'):
            idx[(r['case:concept:name'],utc(r['time:timestamp']).replace(tzinfo=None)-dt.timedelta(hours=5))].append(r['Activity'])
    match=Counter();unmatched=ambiguous=0
    for r in raw:
        candidates=set(idx.get((r['case_id'].replace(' ',''),time(r)),[]))
        if len(candidates)==1:match[(r['activity'],next(iter(candidates)))]+=1
        elif candidates:ambiguous+=1
        else:unmatched+=1
        p[r['case_id']].add((time(r),r['activity']))
    agreeing=sum(n for (fine,co),n in match.items() if coarse(fine)==co)
    groups={}
    for c,x in p.items():
        g=defaultdict(set)
        for t,a in x:g[t].add(a)
        groups[c]=[(t,next(iter(a)) if len(a)==1 else None) for t,a in sorted(g.items())]
    split=dt.datetime(2012,2,29,19,0) # nominal UTC minus 5h, same cutoff calendar instant under inferred offset.
    train={c for c,b in groups.items() if b[-1][0]<split}
    test={c for c,b in groups.items() if b[0][0]>=split}
    def pairs(cs):
        for c in sorted(cs):
            b=groups[c]
            for i in range(len(b)-1):
                if b[i][1] and b[i+1][1]:yield c,b[i][0],b[i][1],b[i-1][1] if i else None,b[i+1][1]
    tr=list(pairs(train));te=list(pairs(test));results={};records=[]
    for mode,transform in [('fine',lambda a:a),('coarse',coarse)]:
        def tf(x):return transform(x) if x is not None else None
        glob=Counter();first=defaultdict(Counter);second=defaultdict(Counter)
        for c,t,a,p,y in tr:
            a,p,y=tf(a),tf(p),tf(y);glob[y]+=1;first[a][y]+=1;second[(p,a)][y]+=1
        rr=[]
        for c,t,a,p,y in te:
            a,p,y=tf(a),tf(p),tf(y);cs=[glob,first[a],second[(p,a)]]
            def winner(l):return sorted(l,key=lambda k:(-l[k],k))[0]
            base=first[a] if sum(first[a].values())>=5 else glob
            suffix=second[(p,a)] if p is not None and sum(second[(p,a)].values())>=5 else base
            rr.append({'case':c,'time':t.isoformat(),'actual':y,'global':winner(glob),'markov':winner(base),'suffix':winner(suffix)})
        results[mode]={'labels':len({tf(r['activity']) for r in raw}),'metrics':{m:{'correct':sum(x[m]==x['actual'] for x in rr),'accuracy':sum(x[m]==x['actual'] for x in rr)/len(rr)} for m in ('global','markov','suffix')}}
        if mode=='fine':records=rr
        else:
            for a,b in zip(records,rr):assert a['case']==b['case'] and a['time']==b['time']
    out={'alternate_sha256':ALT_SHA,'rows':len(raw),'cases':len(groups),'label_count':len({r['activity'] for r in raw}),'matched_single_processed_label_rows':sum(match.values()),'ambiguous_rows':ambiguous,'unmatched_rows':unmatched,'normalization_matches':agreeing,'match_rule':'case with spaces removed, alternate wall timestamp = processed UTC minus five hours; empirical offset, not verified original timezone','mapping':[{'fine':x,'processed':y,'rows':n} for (x,y),n in sorted(match.items())],
         'granularity':{'train_cases':len(train),'test_cases':len(test),'crossing_cases':len(groups)-len(train)-len(test),'train_queries':len(tr),'test_queries':len(te),'cutoff_local':split.isoformat(),'models':results}}
    Path('results/label_audit.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k!='mapping'},indent=2))
if __name__=='__main__':run()
