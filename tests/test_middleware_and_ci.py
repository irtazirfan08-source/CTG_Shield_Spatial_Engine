from pathlib import Path
import re

from fastapi.testclient import TestClient

import main

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_request_timing_and_generated_request_id_headers():
    client = TestClient(main.app)
    resp = client.get("/health")
    assert resp.status_code == 200

    proc_time = resp.headers.get("X-Process-Time")
    assert proc_time is not None and proc_time.endswith("ms")
    assert float(proc_time[:-2]) >= 0.0

    req_id = resp.headers.get("X-Request-ID")
    assert req_id is not None and len(req_id) == 12


def test_request_id_echoed_and_timing_present_on_404():
    client = TestClient(main.app)
    resp = client.get(
        "/api/v1/does-not-exist",
        headers={"X-Request-ID": "trace-ctg-2026"},
    )
    assert resp.status_code == 404
    assert resp.headers.get("X-Request-ID") == "trace-ctg-2026"
    proc_time = resp.headers.get("X-Process-Time")
    assert proc_time is not None and proc_time.endswith("ms")


def test_requirements_lists_websockets_and_core_dependencies():
    req_text = (ROOT_DIR / "requirements.txt").read_text(encoding="utf-8-sig")
    packages = {
        re.split(r"[><=!~\[]", line.strip(), maxsplit=1)[0].lower()
        for line in req_text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    assert "websockets" in packages
    assert "httpx" in packages
    assert "redis" in packages
    assert "fastapi" in packages


def test_ci_workflow_runs_python_311_and_312_matrix():
    workflow = (ROOT_DIR / ".github" / "workflows" / "test.yml").read_text(
        encoding="utf-8-sig"
    )
    assert "python-version:" in workflow
    assert '"3.11"' in workflow
    assert '"3.12"' in workflow
    assert "pytest tests/ -v" in workflow
