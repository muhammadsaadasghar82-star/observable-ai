import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import mlflow

from app import ACCESS, BASE, BILLING, RC, predict

DATA = Path("golden.csv")
OUT = Path("reports")
LIMITS = {"accuracy": .90, "access_recall": .85}


def passes(scores):
    return all(scores[key] >= value for key, value in LIMITS.items())


def evaluate(version):
    with DATA.open() as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        row["prediction"] = predict(row["text"], version)
    access = [r for r in rows if r["label"] == "access"]

    def correct(group):
        return sum(r["prediction"] == r["label"] for r in group) / len(group)

    metrics = dict(accuracy=correct(rows), access_recall=correct(access))
    with mlflow.start_run(run_name=version) as run:
        mlflow.log_params(dict(model_version=version, access_terms=ACCESS[version],
                               billing_terms=BILLING, dataset_version="1.0.0",
                               sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
                               commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()))
        mlflow.log_metrics(metrics)
        path = OUT / f"{version}.json"
        path.write_text(json.dumps(rows, indent=2))
        for artifact in (DATA, path, Path("app.py")):
            mlflow.log_artifact(str(artifact))
        decision = "PASS" if passes(metrics) else "BLOCK"
        mlflow.set_tag("decision", decision)
        return dict(run_id=run.info.run_id, decision=decision, **metrics)


if __name__ == "__main__":
    mlflow.set_tracking_uri(Path("mlruns").resolve().as_uri())
    mlflow.set_experiment("ticket-routing")
    results = {v: evaluate(v) for v in ACCESS}
    report = json.dumps(dict(minimum=LIMITS, runs=results), indent=2)
    (OUT / "comparison.json").write_text(report)
    print(report)
    target = sys.argv[1] if len(sys.argv) > 1 else RC
    sys.exit(0 if passes(results[target]) else 1)
