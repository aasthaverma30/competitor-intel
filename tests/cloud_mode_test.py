"""Checks the API-engine (Vercel) path end to end with a fake Claude: create -> /next until finished ->
assembled dashboard data -> Excel/HTML export. Spends nothing.

    uv run python tests/cloud_mode_test.py
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["INTEL_ENGINE"] = "api"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import app as appmod  # noqa: E402
from intel import cloud  # noqa: E402
from intel.agent import StepResult  # noqa: E402
from intel.store import LocalStore  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cloud_mode_test_helpers import fake  # noqa: E402


calls = []


def fake_run(prompt, schema, **kw):
    calls.append(kw.get("use_tools"))
    kw["on_event"]("web_search → fake query")
    return StepResult(fake(schema), 0.01, 1, None, ["web_search → fake query"])


cloud.run_step_api = fake_run
tmp = Path(tempfile.mkdtemp())
appmod.store = LocalStore(tmp)
c = TestClient(appmod.app)

r = c.post("/api/runs", json={"mode": "competitors", "competitors": ["Acme", "Globex"], "depth": "quick"})
assert r.status_code == 200, r.text
rid = r.json()["id"]
for _ in range(30):
    j = c.post(f"/api/runs/{rid}/next").json()
    if j.get("idle") == "finished":
        break
d = c.get(f"/api/runs/{rid}").json()
assert d["status"] == "done", (d["status"], d["stage"])
assert len(d["competitors"]) == 2 and all(x["presence"] and x["adlib"] and x["reputation"] for x in d["competitors"])
assert d["niche"] and d["strategy"] and len(d["steps"]) == 2 + 2 * 3 + 1 - 0, len(d["steps"])
assert calls[-1] is False, "strategy step must run without tools"
assert c.get(f"/api/runs/{rid}/export.xlsx").status_code == 200
assert "Acme" in c.get(f"/api/runs/{rid}/export.html").text
assert any(x["id"] == rid for x in c.get("/api/runs").json())
assert c.get(f"/r/{rid}").status_code == 200
# stop / resume
c.post(f"/api/runs/{rid}/stop")
assert c.get(f"/api/runs/{rid}").json()["status"] == "cancelled"
c.post(f"/api/runs/{rid}/resume")
assert c.get(f"/api/runs/{rid}").json()["status"] == "done"
print(f"OK: {len(calls)} steps ran, status done, exports work ({tmp})")
