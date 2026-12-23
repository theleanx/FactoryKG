"""Chronological split sensitivity and equal-feature multinomial logistic baseline."""
import json,collections
from pathlib import Path
from factorykg import *
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
import sklearn
def features(b,p):
    return {"activity":b.activity,"resource":b.resource or "(multiple)","previous":p.activity if p and p.activity else "(none)",
            "activity_resource":str((b.activity,b.resource)),
            "activity_previous":str((b.activity,p.activity if p else None)),
            "joint":str((b.activity,b.resource,p.activity if p else None))}
def run():
    g=FactoryGraph(load()); out=[]
    for day in ["2012-02-22","2012-03-01","2012-03-08"]:
        cutoff=utc(day+"T00:00:00+00:00")
        train={c for c,(s,e) in g.spans.items() if e<cutoff};test={c for c,(s,e) in g.spans.items() if s>=cutoff}
        qs=list(g.queries(test)); tq=list(g.queries(train))
        clf=make_pipeline(DictVectorizer(),LogisticRegression(C=1,max_iter=1000,random_state=0))
        clf.fit([features(b,p) for b,p,t in tq],[t.activity for b,p,t in tq])
        prob=clf.predict_proba([features(b,p) for b,p,t in qs]); labels=clf.classes_
        actual=[t.activity for b,p,t in qs]
        ranks=[[labels[i] for i in sorted(range(len(labels)),key=lambda i:(-row[i],labels[i]))] for row in prob]
        metrics={"logistic":{"top1":sum(y==r[0] for y,r in zip(actual,ranks))/len(qs),"top3":sum(y in r[:3] for y,r in zip(actual,ranks))/len(qs)}}
        for m in ["global","markov","suffix","graph"]:
            r=[g.forecast(b,p,train,m)["ranking"] for b,p,t in qs]
            metrics[m]={"top1":sum(bool(x) and y==x[0] for y,x in zip(actual,r))/len(qs),"top3":sum(y in x[:3] for y,x in zip(actual,r))/len(qs)}
        out.append({"cutoff":day,"train_cases":len(train),"test_cases":len(test),"crossing_cases":len(g.cases)-len(train)-len(test),"training_queries":len(tq),"queries":len(qs),"metrics":metrics})
    result={"sklearn":sklearn.__version__,"settings":"C=1; max_iter=1000; categorical activity/resource/previous and pair/joint interactions; no test tuning","splits":out}
    Path("results/sensitivity.json").write_text(json.dumps(result,indent=2)+"\n");print(json.dumps(result,indent=2))
if __name__=="__main__":run()
