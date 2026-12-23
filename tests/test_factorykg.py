import unittest,threading,urllib.request,json
from http.server import ThreadingHTTPServer
from factorykg import *
from app import handler
from evaluate_v2 import sql_raw,sql_evidence
class TestFactoryKG(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=FactoryGraph(load())
        cls.b,cls.p,cls.t=next(cls.g.queries(cls.g.test))
    def test_source_hash(self): self.assertEqual(hashlib.sha256(DATA.read_bytes()).hexdigest(),SHA256)
    def test_size(self): self.assertEqual(len(self.g.events),4953);self.assertEqual(len(self.g.cases),225)
    def test_partitions(self): self.assertFalse(self.g.train & self.g.test);self.assertEqual(len(self.g.train),109);self.assertEqual(len(self.g.test),67)
    def test_future_edges(self):
        for a,l,b,t in self.g.edges:
            if l=="NEXT_BUCKET": self.assertEqual(a.split(":")[1],b.split(":")[1]);self.assertEqual(t,utc(b.split(":",2)[2]))
    def test_ambiguous_excluded(self):
        self.assertTrue(all(t.source.activity and t.target.activity for t in self.g.transitions))
    def test_bounded(self):
        for b,p,t in self.g.queries(self.g.test):
            self.assertTrue(all(x.target.time<=b.time and x.source.case!=b.case for x in self.g.evidence(b,set(self.g.cases),b.time)))
    def test_unbounded_negative_control(self):
        self.assertTrue(any(t.target.time>b.time for b,p,z in self.g.queries(self.g.test) for t in self.g.evidence(b,set(self.g.cases),b.time,False)))
    def test_evidence_hash(self):
        r=self.g.claims(self.b,self.p,self.g.train)
        self.assertTrue(r["evidence"])
        for x in r["evidence"]:
            self.assertLessEqual(utc(x["observed_at"]),self.b.time)
            self.assertEqual(x["supports_prediction"],x["target_activity"]==r["ranking"][0])
    def test_timezone(self):
        with self.assertRaises(ValueError): utc("2012-03-01T00:00:00")
    def test_sql_oracle(self):
        db=sql_raw(False);b=self.b
        rows=db.execute("SELECT c,t,nt FROM transitions WHERE a=? AND c<>? AND nt<=?",(b.activity,b.case,b.time.isoformat())).fetchall()
        self.assertEqual({tuple(x) for x in rows},{t.key for t in self.g.evidence(b,set(self.g.cases),b.time)})
    def test_full_distribution(self):
        g=FactoryGraph(physical_events(load()));b,p,t=next(g.queries(g.test));f=g.claims(b,p,set(g.cases));self.assertEqual(sum(f["distribution"].values()),f["support"]);self.assertEqual(len(f["evidence"]),f["support"]);self.assertEqual(Counter(x["target_activity"] for x in f["evidence"]),f["distribution"]);self.assertTrue(all(utc(x["observed_at"])<=b.time and x["case"]!=b.case for x in f["evidence"]))
    def test_marker_removal(self):
        g=FactoryGraph(physical_events(load()));self.assertEqual(len(g.events),4503);self.assertEqual(sum(b.activity is None for bs in g.cases.values() for b in bs),28);self.assertEqual(g.test,self.g.test)
    def test_selected_tier_sql(self):
        g=FactoryGraph(physical_events(load()));db=sql_raw(True);b,p,t=next(g.queries(g.test));f=g.forecast(b,p,set(g.cases));tier,rows=sql_evidence(db,b,p,None,b.time,True);self.assertEqual(tier,f["tier"]);self.assertEqual({(x["c"],x["t"],x["nt"],x["na"]) for x in rows},{(*x.key,x.target.activity) for x in f["evidence"]})
    def test_http(self):
        srv=ThreadingHTTPServer(("127.0.0.1",0),handler(self.g));th=threading.Thread(target=srv.serve_forever,daemon=True);th.start()
        base=f"http://127.0.0.1:{srv.server_port}"
        try:
            self.assertEqual(json.load(urllib.request.urlopen(base+"/api/overview"))["cases"],225)
            from urllib.parse import urlencode
            q=urlencode({"case":self.b.case,"asof":self.b.time.isoformat()})
            response=json.load(urllib.request.urlopen(base+"/api/forecast?"+q));self.assertTrue(response["ranking"]);self.assertEqual(response["mode"],"rolling");self.assertEqual(response["support"],len(response["evidence"]));self.assertEqual(response["support"],sum(response["distribution"].values()))
            with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(base+"/api/forecast?"+q+"&mode=leaky")
            self.assertTrue(json.load(urllib.request.urlopen(base+"/api/case?"+q))["visible_buckets"])
            with self.assertRaises(urllib.error.HTTPError): urllib.request.urlopen(base+"/api/forecast?case=bad")
        finally: srv.shutdown();srv.server_close();th.join()
if __name__=="__main__": unittest.main()
