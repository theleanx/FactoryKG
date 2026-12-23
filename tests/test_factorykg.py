import unittest,threading,urllib.request,json
from http.server import ThreadingHTTPServer
from factorykg import *
from app import handler
from evaluate import baseline_sql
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
            self.assertEqual(x["target_activity"],r["ranking"][0])
    def test_timezone(self):
        with self.assertRaises(ValueError): utc("2012-03-01T00:00:00")
    def test_sql_oracle(self):
        db=baseline_sql(self.g);b=self.b
        rows=db.execute("SELECT c,t,nt FROM transitions WHERE a=? AND c<>? AND nt<=?",(b.activity,b.case,b.time.isoformat())).fetchall()
        self.assertEqual(set(rows),{t.key for t in self.g.evidence(b,set(self.g.cases),b.time)})
    def test_http(self):
        srv=ThreadingHTTPServer(("127.0.0.1",0),handler(self.g));th=threading.Thread(target=srv.serve_forever,daemon=True);th.start()
        base=f"http://127.0.0.1:{srv.server_port}"
        try:
            self.assertEqual(json.load(urllib.request.urlopen(base+"/api/overview"))["cases"],225)
            from urllib.parse import urlencode
            q=urlencode({"case":self.b.case,"asof":self.b.time.isoformat()})
            self.assertTrue(json.load(urllib.request.urlopen(base+"/api/forecast?"+q))["ranking"])
            self.assertTrue(json.load(urllib.request.urlopen(base+"/api/case?"+q))["visible_buckets"])
            with self.assertRaises(urllib.error.HTTPError): urllib.request.urlopen(base+"/api/forecast?case=bad")
        finally: srv.shutdown();srv.server_close();th.join()
if __name__=="__main__": unittest.main()
