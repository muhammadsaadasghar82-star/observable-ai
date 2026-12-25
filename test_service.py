import csv

import pytest
from fastapi.testclient import TestClient

from app import BASE, RC, create, predict
from evaluate import DATA, passes
from monitor import simulate, summarize


@pytest.mark.parametrize("body", [{}, {"text": " "}, {"text": 2}, {"text": "x"*501},
                                  {"text": "ok", "unexpected": True}])
def test_validation(body):
    assert TestClient(create(BASE)).post("/route", json=body).status_code == 422


def test_trace():
    logs = []
    result = TestClient(create(BASE, logs)).post("/route", json={"text": "Refund!"})
    assert result.json() == {"version": BASE, "label": "billing"}
    assert result.headers["X-Request-ID"] == logs[0]["request_id"]
    assert "Refund" not in str(logs)


def test_gate():
    assert passes(dict(accuracy=.90, access_recall=.85))
    assert not passes(dict(accuracy=.89, access_recall=1))
    assert not passes(dict(accuracy=1, access_recall=.84))


def test_fixture():
    with DATA.open() as f:
        rows = list(csv.DictReader(f))
    assert len(set(r["text"] for r in rows)) == 24
    for version, expected in [(BASE, 23), (RC, 20)]:
        assert sum(predict(r["text"], version) == r["label"] for r in rows) == expected


def test_incident():
    events, report = simulate()
    assert len(set(e["request_id"] for e in events)) == 44
    assert len(report["alerts"]) == 2
    assert summarize(events[:40])["error_rate"] == .1
    assert report["rollback"][-1]["probe"]["label"] == "access"


def test_percentile():
    assert summarize([dict(chars=1, status=200, latency_ms=i)
                      for i in range(1, 21)])["p95_ms"] == 19
