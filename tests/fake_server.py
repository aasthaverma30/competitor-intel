"""Runs the app in API-engine mode with a fake, slow Claude on port 8791, to watch the browser driver.

    uv run python tests/fake_server.py
"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["INTEL_ENGINE"] = "api"
os.environ.setdefault("ANTHROPIC_API_KEY", "fake")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import uvicorn  # noqa: E402

import app as appmod  # noqa: E402
from intel import cloud  # noqa: E402
from intel.agent import StepResult  # noqa: E402
from intel.store import LocalStore  # noqa: E402
from cloud_mode_test_helpers import fake  # noqa: E402


def fake_run(prompt, schema, **kw):
    time.sleep(2)
    kw["on_event"]("web_search → fake query")
    return StepResult(fake(schema), 0.01, 1, None, ["web_search → fake query"])


cloud.run_step_api = fake_run
appmod.store = LocalStore(Path(tempfile.mkdtemp()))
uvicorn.run(appmod.app, host="127.0.0.1", port=8791)
