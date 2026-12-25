# Observable AI · Support ticket routing

A local FastAPI service assigns English tickets to access, billing or technical support. The mock model checks access keywords first, then billing terms, with technical as the fallback. No API keys or training data are needed. This small synthetic benchmark tests release mechanics. It cannot establish performance on customer traffic.

## Reproduce locally

In a Git checkout on Linux with Python 3.12, run from the repository root.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python monitor.py
python evaluate.py 1.0.0
python evaluate.py 1.1.0-rc.1
echo $?  # expect 1 for the blocked candidate
```

Each evaluation tracks both models using MLflow's local file store in mlruns/ and gates the version on the command line. Run IDs, request IDs, timestamps and timings vary. The [tracking export](reports/tracking.json) includes the dataset checksum, Git revision, keyword parameters, scores and artifact names. MLflow stores the CSV, model source and case predictions per run. To refresh the export and both browser screenshots of the local reports, install Chromium and run these optional commands after evaluation and monitoring.

```bash
python -m pip install playwright
python snapshot.py
```

## Serve and probe

```bash
MODEL_VERSION=1.0.0 python -m uvicorn app:app --port 8000
```

In a second terminal run the checks below. Expect HTTP 200 with version 1.0.0, HTTP 200 with label access, then HTTP 422. Each response carries an X-Request-ID header matching the server log. The schema accepts a single text field with 1–500 characters after trimming.

```bash
curl -i http://localhost:8000/health
curl -i http://localhost:8000/route -H 'Content-Type: application/json' -d '{"text":"I am locked out"}'
curl -i http://localhost:8000/route -H 'Content-Type: application/json' -d '{"text":" "}'
```

## Release decision

The [golden set](golden.csv) has eight cases per queue. Accuracy measures all correct routes. Access recall counts correctly routed access tickets divided by eight. Lockouts are time-sensitive, so both thresholds must hold. A minimum accuracy of 90% allows two total misses and minimum recall of 85% permits one access miss.

| Version | Accuracy | Access recall | Gate |
|---|---:|---:|---|
| [1.0.0](reports/1.0.0.json) | 23/24 | 7/8 | Pass |
| [1.1.0-rc.1](reports/1.1.0-rc.1.json) | 20/24 | 4/8 | Block |

The [workflow](.github/workflows/verify.yml) checks pytest, the incident simulation and the expected rejection before gating the stable package. Only a passing stable gate allows artifact upload. Deployment is local. See [release notes](RELEASES.md), [gate results](reports/comparison.json), [test output](reports/tests.txt) and [MLflow report screenshot](reports/tracking.png).

## Incident drill

[Request events](reports/requests.jsonl) contain metadata and trimmed lengths. The first 40 calls exercise the stable API via TestClient. The final four independently probe rollback. P95 uses nearest rank on middleware elapsed time including validation and excluding network transit. HTTP errors include all responses with status ≥400.

| Window | Requests | Errors | P95 | Mean valid length |
|---|---:|---:|---:|---:|
| Reference | 20 | 0% | 0.682 ms | 13.05 |
| Shifted | 20 | 20% | 0.619 ms | 109.06 |

Four deliberately blank inputs triggered 422 responses and breached the 5% alert threshold. Repeated context on valid tickets raised mean length 8.36 times, exceeding the 2× drift threshold. Investigate client validation and duplicated context before retraining. Length alone cannot establish a change in accuracy. Alerts appear in the [console report](reports/monitor.json) and [report screenshot](reports/monitor.png).
