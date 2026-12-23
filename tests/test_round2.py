import unittest,json,csv,gzip
from pathlib import Path
from round2_experiments import marker_audit,original_example,load_original
from query_audit import audit
from factorykg import FactoryGraph
ROOT=Path(__file__).resolve().parents[1]
class Round2(unittest.TestCase):
    def test_end_only(self):
        self.assertEqual(marker_audit(),{'mixed_total':251,'contains_end':225,'contains_start':0,'contains_both':0,'contains_neither':26,'mixed_final':218})
    def test_original_proof(self):
        x=original_example()
        self.assertEqual(x['support'],45); self.assertEqual(sum(x['distribution'].values()),45);self.assertEqual(x['winner_count'],17)
    def test_independent_queries(self):
        for m,n in [(True,724),(False,721)]:
            x=audit(m);self.assertEqual(x['sql_query_count'],n);self.assertEqual(x['graph_query_count'],n)
            self.assertTrue(all(v==0 for k,v in x.items() if 'missing_from' in k or 'mismatch' in k))
    def test_original_dataset(self):
        g=FactoryGraph(load_original())
        self.assertEqual(len(g.events),4543);self.assertEqual(len(g.cases),225)
        self.assertEqual(len({e.activity for e in g.events}),55)
        self.assertEqual(len(list(g.queries(g.test))),727)
    def test_replay_evidence(self):
        s=json.loads((ROOT/'results/round2_summary.json').read_text())
        for name,key,n in [('processed','processed',724),('original_4tu','original_4tu',727)]:
            with gzip.open(ROOT/f'results/{name}_round2_predictions.csv.gz','rt') as f:rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),n);self.assertTrue(all(int(r['rolling_graph_future'])==0 for r in rows))
            self.assertTrue(all(int(r['leaky_training_n'])-int(r['rolling_training_n'])==int(r['leaky_future_training_n']) for r in rows))
            for m,stats in s[key]['metrics'].items():self.assertEqual(sum(r[m]==r['actual'] for r in rows),stats['correct'])
