# FactoryKG v0.3: Evidence-bounded manufacturing event forecasting

This is a read-only event-graph prototype, not a live ERP integration or a graph-neural predictor. The revision addresses all supplied peer-review comments using newly executed experiments and full opposing evidence. The earlier v0.1 results remain in Git history; the current manuscript uses v0.3 and additionally evaluates the verified original 4TU archive and rolling/leaky learned model.

## Reproduce
Python 3.12.16, scikit-learn 1.8.0, matplotlib 3.10.8.
```sh
python fetch_data.py
python -m pip install -r requirements.txt
python evaluate.py
python verification.py
python query_audit.py
python label_audit.py
python secondary_analysis.py
# Limit BLAS threads when using eight fork workers on Linux
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python round2_experiments.py
python -m unittest discover -s tests -v
python plot_results.py
python app.py
```
Open http://127.0.0.1:8765. Select a held-out case and UTC timestamp, e.g. Case109 / 2012-03-05T11:43:00+00:00. Rolling as-of is default; fixed training optional. The leaky reference is intentionally not exposed as an operational mode. Full selected-tier distribution and supporting AND opposing transitions are returned. The input is a public processed manufacturing log, not client data.

## Key experiments
- 724 marker-free eligible test pairs, 63 contributing cases. Fixed graph 378/724, rolling graph 382/724, deliberately leaky graph 386/724. Leaky minus rolling +0.55 pp (case bootstrap interval -0.73 to +2.12 pp); 36 changed winners, 13 corrected and 9 broken predictions. Not statistically established inflation; the interval still permits a small positive or negative effect. 11,274 future selected-tier evidence occurrences in leaky vs zero rolling.
- Fixed global, Markov, suffix and logistic comparators; rolling and leaky suffix comparators; all graph tier/support ablations; confidence thresholds with Wilson and case-bootstrap intervals.
- Marker-retained sensitivity (721 pairs) and shared 658-pair comparison; cutoff and crossing-case inclusion sensitivity. Alternate 55-label export paired fine/coarse task, not an independent site.
- Initial SQL path check reconstructs targets, tiers and distributions but uses graph-derived query list/context. query_audit.py now independently reconstructs cohorts and all query-context rows from the CSV, matching 724 physical and 721 marker-retained queries. These are shared-data/specification consistency checks, not external validation.
- Evidence time is completion-time proxy, not verified ingestion time. Rolling evaluation admits observed transitions from other evaluation cases (prequential replay), excluding the query case; it is not a fixed case-disjoint benchmark. Models/thresholds not tuned on test. No causal or production-control performance claim.
- Full results in results/revision_summary.json, label_audit.json, secondary_analysis.json, primary_predictions.csv.gz and markers_predictions.csv.gz; exact example proof paths in JSON. 19 automated tests. SHA-256 manifest for all shipped files. Data provenance and rights in DATA.md and SOFTWARE_RIGHTS.md. Raw datasets and source archive not included.

## Round-two additions
- Original archive: 4,543 records, 225 cases, 55 activities, 31 Resource labels and 49 Worker IDs; 727 eligible test queries. Fixed/rolling/leaky graph 355/359/359 correct; fixed/rolling/leaky logistic 362/365/371 correct. On processed 724-query test, logistic 384/388/392 correct. Leaky minus rolling logistic +0.55 pp (95% paired case interval -0.54 to +1.68) and +0.83 pp (-0.34 to +2.07) respectively. Original timestamp offsets are unknown; use source clock explicitly, not inferred UTC.
- round2_experiments.py regenerates original_example_full_distribution.json (fixed training, retained markers, 17/45), round2_summary.json and both additional compressed per-query prediction files. The SQL query audit, raw archive hash and tests are included. The dashboard remains a processed-log read-only application; original-source and learned-model replay are offline research experiments.
- A second complete round-two run reproduced the summary, both compressed prediction files and the fixed 17/45 example byte-for-byte; see results/round2_reproduction.txt.
