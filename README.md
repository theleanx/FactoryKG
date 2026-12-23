# FactoryKG: Production-event evidence at a point in time

A runnable, read-only manufacturing research prototype. FactoryKG materializes a typed graph of production cases, timestamp buckets, completion events, activity types and resource IDs. It returns next-completion forecasts with historical transition paths and original source row fingerprints. It is not an SAP integration, autonomous transaction controller, or validated production deployment.

## Reproduce
Python 3.12.16 was used. Core functionality uses only the standard library.
1. Obtain the exact CSV using `python fetch_data.py` (internet access required). See DATA.md for source, hash and rights.
2. `python -m unittest discover -s tests -v`
3. `python evaluate.py`
4. Optional stronger baseline and cutoff sensitivity: `python -m pip install -r requirements.txt`, then `python sensitivity.py`.
5. `python app.py` and open http://127.0.0.1:8765. Select a held-out case and an ISO 8601 UTC timestamp, e.g., Case101 / 2012-03-15T12:00:00+00:00.

The output files under results/ were produced by actual execution. The CSV contains one row per eligible held-out pair; timing measurements vary by hardware, while counts and predictions are deterministic. On repository checkout predictions.csv may be compressed as predictions.csv.gz; decompress with gzip or reproduce it.

## Design
- UTC completion buckets preserve simultaneous rows; mixed-activity buckets do not create artificial ordered activity transitions. Start/End markers remain as represented by the mirror.
- Each event retains source row number and SHA-256 of the selected row fields. Hashes are for reproducibility, not signatures.
- Graph forecasts use fixed reference cases whose last completion precedes 2012-03-01 UTC; test cases start at or after the cutoff. Crossing cases excluded, not randomly split.
- Exact joint previous activity/current activity/resource matching backs off to resource, suffix, current activity and global counts. Support minimum 5, except global fallback; lexical tie-breaking. Support share is not a calibrated probability. The UI abstains below 0.60.
- Separately, rolling activity lookup searches all other cases subject to target completion at or before the query; SQL reconstruction verifies the candidate sets. Unbounded lookup is deliberately invalid for historical use, not a competing deployable model.
- The dataset has no ingestion timestamps. Completion-time visibility is an offline assumption.

## Findings and limits
721 next-completion queries from 63 held-out cases. Top-1: global 42.6%, Markov 54.5%, suffix 54.8%, graph 53.8%. The graph is **not superior on top-1**. The all-case retrieval audit observed 72,704 future transition occurrences without the temporal bound and zero with it, across 721 queries; 0 candidate-set discrepancies with SQL. This is a temporal predicate / implementation check, not independent evidence of policy superiority. Repeated transition occurrences are not unique events. See results/summary.json and sensitivity.json.

No live ERP, LLM, real-time data ingestion, operator trial, causal discovery, or external validation has been performed. Source data are historical and single-site. See SOFTWARE_RIGHTS.md. The manuscript is not published here pending submission and review instructions.

Run `python verification.py` after evaluating to compare actual target labels and winning evidence with the raw-source SQL reconstruction. A browser UI test was attempted but Chromium was unavailable; HTTP endpoints are covered by automated integration tests.

Optional: `python plot_results.py` after both experiment scripts to regenerate the manuscript's three figures. The supplied PNGs were generated using the measured results; font rendering can vary by host.
