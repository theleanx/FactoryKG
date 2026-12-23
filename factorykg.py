"""FactoryKG: time-bounded production event graph and auditable forecasts.
Standard-library implementation. All timestamps normalized to UTC.
"""
import csv, hashlib, json, re
from collections import defaultdict, Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(__file__).parent / "data" / "Production.csv"
SHA256 = "5eb11fc3a24afc6ae6d3ad4cd7ec96e491e3f53a1a6bd6cd40cb475e32c78c36"
CUTOFF = datetime.fromisoformat("2012-03-01T00:00:00+00:00")
def utc(s):
    d = datetime.fromisoformat(s)
    if d.tzinfo is None:
        raise ValueError("Timestamp must include an offset")
    return d.astimezone(timezone.utc)

@dataclass(frozen=True)
class Event:
    id: str
    case: str
    activity: str
    resource: str
    start: datetime
    end: datetime
    row: int
    sha: str

@dataclass(frozen=True)
class Bucket:
    case: str
    time: datetime
    events: tuple
    @property
    def activity(self):
        a={e.activity for e in self.events}
        return next(iter(a)) if len(a)==1 else None
    @property
    def resource(self):
        r={e.resource for e in self.events}
        return next(iter(r)) if len(r)==1 else None
    @property
    def id(self):
        return f"B:{self.case}:{self.time.isoformat()}"

@dataclass(frozen=True)
class Transition:
    previous: Bucket | None
    source: Bucket
    target: Bucket
    @property
    def key(self):
        return (self.source.case,self.source.time.isoformat(),self.target.time.isoformat())

def load(path=DATA, check=True):
    path=Path(path)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if check and digest != SHA256: raise ValueError("Unexpected dataset SHA256")
    with path.open(newline="",encoding="utf-8-sig") as f:
        for i,r in enumerate(csv.DictReader(f),2):
            start,end=utc(r["start_timestamp"]),utc(r["time:timestamp"])
            if end<start: raise ValueError(f"Negative duration at row {i}")
            # Digest selected source fields only; intentionally exclude case variant and other future-derived columns.
            fields=[i,r["case:concept:name"],r["Activity"],r["Resource"],r["start_timestamp"],r["time:timestamp"]]
            h=hashlib.sha256(json.dumps(fields,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
            yield Event(f"E:{i}",fields[1],fields[2],fields[3],start,end,i,h)

class FactoryGraph:
    def __init__(self, events, cutoff=CUTOFF):
        self.events=tuple(events)
        self.nodes={}; self.edges=[]
        groups=defaultdict(list)
        for e in self.events:
            b=(e.case,e.end)
            groups[b].append(e)
        self.cases=defaultdict(list)
        for (case,t),es in sorted(groups.items()):
            self.cases[case].append(Bucket(case,t,tuple(es)))
        self.by_activity=defaultdict(list); self.transitions=[]
        self.spans={}
        for case,bs in self.cases.items():
            self.spans[case]=(min(e.start for b in bs for e in b.events),bs[-1].time)
            c="C:"+case; self.nodes[c]="case"
            for i,b in enumerate(bs):
                self.nodes[b.id]="completion bucket"
                self.edges.append((c,"HAS_BUCKET",b.id,b.time))
                for e in b.events:
                    self.nodes[e.id]="event"
                    a="A:"+e.activity; r="R:"+e.resource
                    self.nodes[a]="activity"; self.nodes[r]="resource"
                    self.edges.extend([(b.id,"HAS_EVENT",e.id,b.time),(e.id,"ACTIVITY",a,b.time),(e.id,"RESOURCE",r,b.time)])
                if i:
                    self.edges.append((bs[i-1].id,"NEXT_BUCKET",b.id,b.time))
                    if bs[i-1].activity and b.activity:
                        tr=Transition(bs[i-2] if i>=2 else None,bs[i-1],b)
                        self.transitions.append(tr);self.by_activity[tr.source.activity].append(tr)
        self.train={c for c,(s,e) in self.spans.items() if e<cutoff}
        self.test={c for c,(s,e) in self.spans.items() if s>=cutoff}
    def visible(self, t, cases, asof, exclude, bounded=True):
        return (t.source.case in cases and t.source.case!=exclude and
                (not bounded or t.target.time<=asof))
    def evidence(self,b,cases,asof,bounded=True):
        return [t for t in self.by_activity[b.activity] if self.visible(t,cases,asof,b.case,bounded)]
    def prefix(self,case,asof):
        return [b for b in self.cases[case] if b.time<=asof]
    def forecast(self,b,prev,cases,method="graph",asof=None,bounded=True,min_support=5,order=None):
        asof=asof or b.time
        if b.time>asof or not b.activity: return {"ranking":[],"support":0,"tier":"ambiguous","evidence":[],"confidence":0,"distribution":{}}
        global_t=[t for t in self.transitions if self.visible(t,cases,asof,b.case,bounded)]
        same=self.evidence(b,cases,asof,bounded)
        suffix=[t for t in same if prev and prev.activity and t.previous and t.previous.activity==prev.activity]
        resource=[t for t in same if b.resource and t.source.resource==b.resource]
        joint=[t for t in suffix if b.resource and t.source.resource==b.resource]
        tiers={"global":[("global",global_t)],"markov":[("activity",same),("global",global_t)],
               "suffix":[("suffix",suffix),("activity",same),("global",global_t)],
               "graph":[("joint",joint),("resource",resource),("suffix",suffix),("activity",same),("global",global_t)]}
        # Fixed support rule for all context-specific tiers; no test-set hyperparameter tuning.
        options=tiers[method] if order is None else [(name,dict(tiers["graph"])[name]) for name in order]
        chosen=next(((name,ts) for name,ts in options if len(ts)>=min_support or name=="global"),("none",[]))
        name,ts=chosen
        counts=Counter(t.target.activity for t in ts)
        ordered=sorted(counts,key=lambda a:(-counts[a],a))
        n=len(ts)
        return {"ranking":ordered,"support":n,"tier":name,"confidence":counts[ordered[0]]/n if n else 0,
                "distribution":{a:counts[a] for a in ordered},"evidence":ts}
    def claims(self,b,prev,cases,asof=None,bounded=True):
        r=self.forecast(b,prev,cases,asof=asof,bounded=bounded)
        return {**r,"evidence":[{"case":t.source.case,"previous_bucket":t.previous.id if t.previous else None,
          "source_bucket":t.source.id,"target_bucket":t.target.id,"source_events":[e.id for e in t.source.events],
          "target_events":[{"id":e.id,"row":e.row,"sha256":e.sha} for e in t.target.events],
          "observed_at":t.target.time.isoformat(),"target_activity":t.target.activity,"supports_prediction":bool(r["ranking"] and t.target.activity==r["ranking"][0])} for t in r["evidence"]]}
    def queries(self,cases):
        for c in sorted(cases):
            bs=self.cases[c]
            for i,b in enumerate(bs[:-1]):
                target=bs[i+1]
                if b.activity and target.activity:
                    yield b,bs[i-1] if i else None,target

def physical_events(events):
    """Exclude only explicit synthetic boundary markers, retaining raw row IDs."""
    return (e for e in events if e.activity not in {"Start","End"})

def summary(g):
    return {"rows":len(g.events),"cases":len(g.cases),"buckets":sum(map(len,g.cases.values())),
            "activities":len({e.activity for e in g.events}),"resources":len({e.resource for e in g.events}),
            "nodes":len(g.nodes),"edges":len(g.edges),"eligible_transitions":len(g.transitions),
            "ambiguous_buckets":sum(b.activity is None for bs in g.cases.values() for b in bs),
            "train_cases":len(g.train),"test_cases":len(g.test),"crossing_cases":len(g.cases)-len(g.train)-len(g.test),
            "cutoff":CUTOFF.isoformat(),"time_min":min(e.start for e in g.events).isoformat(),"time_max":max(e.end for e in g.events).isoformat()}
