import json
import math
from statistics import mean

from fastapi.testclient import TestClient
from app import BASE, RC, create
from evaluate import OUT


def summarize(events):
    lengths = [e["chars"] for e in events if e["chars"] is not None]
    return dict(count=len(events), error_rate=mean(e["status"] >= 400 for e in events),
                mean_chars=mean(lengths),
                p95_ms=sorted(e["latency_ms"] for e in events)[math.ceil(.95*len(events))-1])


def simulate():
    events = []
    windows = {}
    with TestClient(create(BASE, events)) as client:
        for name in ("reference", "shifted"):
            for i in range(20):
                text = ["Need a refund", "Account locked", "Export fails"][i % 3]
                if name == "shifted":
                    text = "" if i % 5 == 0 else text + " after the latest update" * 4
                client.post("/route", json={"text": text})
            windows[name] = summarize(events[-20:])
    recent = windows["shifted"]
    ratio = recent["mean_chars"] / windows["reference"]["mean_chars"]
    alerts = []
    if recent["error_rate"] > .05:
        alerts.append("HTTP errors above 5%")
    if ratio > 2:
        alerts.append("Mean input length above 2x reference")
    checks = []
    for version in (RC, BASE):
        with TestClient(create(version, events)) as client:
            health = client.get("/health")
            response = client.post("/route", json={"text": "I am locked out"})
            assert health.status_code == response.status_code == 200
            assert health.json() == {"status": "ok", "version": version}
            checks.append(dict(health=health.json(), probe=response.json()))
    assert checks[0]["probe"]["label"] != "access"
    assert checks[1]["probe"] == {"label": "access", "version": BASE}
    return events, dict(windows=windows, length_ratio=ratio, alerts=alerts, rollback=checks)


if __name__ == "__main__":
    events, summary = simulate()
    (OUT / "requests.jsonl").write_text("".join(json.dumps(e)+"\n" for e in events))
    report = json.dumps(summary, indent=2)
    (OUT / "monitor.json").write_text(report)
    print(report)
