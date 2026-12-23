"""Read-only FactoryKG HTTP application. Run: python app.py."""
import argparse,json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs
from pathlib import Path
from factorykg import *
ROOT=Path(__file__).parent
def handler(graph):
    class Handler(BaseHTTPRequestHandler):
        def send_payload(self,code,payload,typ="application/json"):
            data=json.dumps(payload).encode() if typ=="application/json" else payload
            self.send_response(code);self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(data)
        def do_GET(self):
            u=urlparse(self.path);q=parse_qs(u.query)
            try:
                if u.path=="/":
                    self.send_payload(200,(ROOT/"web/index.html").read_bytes(),"text/html; charset=utf-8");return
                if u.path=="/api/overview":
                    out=summary(graph); out["test_case_ids"]=sorted(graph.test);self.send_payload(200,out);return
                if u.path=="/api/case":
                    case=q["case"][0]; asof=utc(q["asof"][0])
                    if case not in graph.test: raise ValueError("Select a held-out case")
                    bs=graph.prefix(case,asof)
                    self.send_payload(200,{"case":case,"asof":asof.isoformat(),"visible_buckets":[{"id":b.id,"time":b.time.isoformat(),"activity":b.activity,
                        "resource":b.resource,"events":[{"id":e.id,"row":e.row,"activity":e.activity,"resource":e.resource,"sha256":e.sha} for e in b.events]} for b in bs]});return
                if u.path=="/api/forecast":
                    case=q["case"][0];asof=utc(q["asof"][0])
                    if case not in graph.test: raise ValueError("Select a held-out case")
                    bs=graph.prefix(case,asof)
                    if not bs: raise ValueError("No completed events at the requested time")
                    mode=q.get("mode",["rolling"])[0]
                    if mode not in {"rolling","fixed"}:raise ValueError("Only time-bounded rolling and fixed modes are allowed")
                    refs=set(graph.cases) if mode=="rolling" else graph.train
                    r=graph.claims(bs[-1],bs[-2] if len(bs)>1 else None,refs,asof)
                    r["mode"]=mode
                    self.send_payload(200,{**r,"case":case,"asof":asof.isoformat(),"source_bucket":bs[-1].id,"decision":"review" if r["confidence"]>=.6 and r["ranking"] else "abstain",
                      "disclaimer":"Historical next-completion forecast; not an ERP instruction or causal diagnosis."});return
                if u.path=="/api/results":
                    self.send_payload(200,json.loads((ROOT/"results/revision_summary.json").read_text()));return
                self.send_payload(404,{"error":"Unknown endpoint"})
            except (KeyError,ValueError,IndexError) as e: self.send_payload(400,{"error":str(e)})
    return Handler
def main():
    p=argparse.ArgumentParser();p.add_argument("--host",default="127.0.0.1");p.add_argument("--port",type=int,default=8765);a=p.parse_args()
    g=FactoryGraph(physical_events(load()));print(f"FactoryKG: http://{a.host}:{a.port}",flush=True)
    ThreadingHTTPServer((a.host,a.port),handler(g)).serve_forever()
if __name__=="__main__":main()
