# Release notes

## 1.0.0 · Stable
Default three-queue classifier. Known issue: “Please help me sign in” falls through to technical. Add phrase coverage and test paraphrases before expanding use.

## 1.1.0-rc.1 · Rejected
The experimental vocabulary removes locked and verification to simulate a regression. Three additional access cases fall through. Keep 1.0.0 active.

## Rollback runbook
Run python monitor.py for the isolated rehearsal. It starts the rejected build in a test client, checks health and sends “I am locked out”. Health is green but the label is technical. It then closes the client, starts 1.0.0 and asserts healthy status, version and the recovered access label. See reports/monitor.json.

For a local incident, stop Uvicorn with Ctrl+C, restart with the stable command in README.md and run all three curl checks. Keep traffic paused if the version or route differs. Run python evaluate.py 1.0.0 and require exit code zero before resuming.
