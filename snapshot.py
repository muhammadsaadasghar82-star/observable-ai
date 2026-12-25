"""Export MLflow records and capture local report screenshots with Chromium."""
import json
import html
import shutil
from pathlib import Path
import mlflow
from playwright.sync_api import sync_playwright

root = Path("reports")
mlflow.set_tracking_uri(Path("mlruns").resolve().as_uri())
client = mlflow.MlflowClient()
runs = {}
for name, record in json.loads((root / "comparison.json").read_text())["runs"].items():
    rid = record["run_id"]
    data = client.get_run(rid).data
    runs[name] = dict(id=rid, params=data.params, metrics=data.metrics,
                      decision=data.tags["decision"],
                      artifacts=[a.path for a in client.list_artifacts(rid)])
(root / "tracking.json").write_text(json.dumps(runs, indent=2))
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page(viewport={"width": 990, "height": 450})
    for file, title in [("tracking", "MLflow experiment records"), ("monitor", "Traffic and rollback drill")]:
        source = html.escape((root / (file + ".json")).read_text())
        page.set_content(f"""<style>body{{margin:40px;background:#122238;color:#eff6ff;font:16px Arial}}
        pre{{font:16px/1.45 monospace}} b{{color:#79e2c6}}</style>
        <b>TICKET ROUTING &nbsp; / &nbsp; {file}.json</b><h1>{title}</h1><pre>{source}</pre>""")
        page.screenshot(path=str(root / (file + ".png")), full_page=True)
    browser.close()
