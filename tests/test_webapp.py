from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient

from webapp.app import app, get_gateway
from webapp.gateway import JobsGateway, map_status, parse_report, stages_for


def run(rid, lc, rs=None, **p):
    params = {"repo_url": "https://github.com/a/b", "branch": "main", "file_path": "x.py", "approver": "", **p}
    return NS(run_id=rid, state=NS(life_cycle_state=lc, result_state=rs, state_message=""), start_time=1, end_time=2,
              run_page_url="u", job_parameters=[NS(name=k, value=v) for k, v in params.items()], tasks=[NS(run_id=rid + 1000)])


class FakeW:
    def __init__(self):
        self.started, self.cancelled = None, None
        self.jobs = self

    def list(self, name=None):
        return [NS(job_id=7, settings=NS(name="[dev] AI test generation pipeline"))]

    def list_runs(self, **kw):
        return [run(1, "TERMINATED", "SUCCESS"), run(2, "RUNNING"), run(3, "TERMINATED", "FAILED")]

    def get_run(self, run_id):
        return run(run_id, "TERMINATED", "SUCCESS")

    def get_run_output(self, run_id):
        return NS(logs='noise\n{"run_id": "r", "status": "approved_pending", "iterations": 2, "passed": true, "pr_url": "http://pr", "history": []}')

    def run_now(self, job_id, job_parameters):
        self.started = (job_id, job_parameters)
        return NS(response=NS(run_id=99))

    def cancel_run(self, run_id):
        self.cancelled = run_id


@pytest.fixture
def client():
    w = FakeW()
    app.dependency_overrides[get_gateway] = lambda: JobsGateway(client=w)
    yield TestClient(app), w
    app.dependency_overrides.clear()


def test_status_mapping():
    assert map_status("PENDING", None) == "Queued"
    assert map_status("RUNNING", None) == "Running"
    assert map_status("TERMINATED", "SUCCESS") == "Passed"
    assert map_status("TERMINATED", "FAILED") == "Failed"
    assert map_status("TERMINATED", "CANCELED") == "Cancelled"


def test_parse_report_ignores_noise():
    assert parse_report("x {bad} y") is None
    assert parse_report('log {"a":1}\n{"run_id":"r","status":"s"}')["run_id"] == "r"


def test_stages_without_report():
    assert [s["state"] for s in stages_for("Running", None)][:2] == ["active", "todo"]


def test_list_runs_and_stats(client):
    c, _ = client
    d = c.get("/api/runs").json()
    assert d["stats"] == {"total": 3, "pass_rate": 50, "running": 1}


def test_create_run_passes_job_parameters(client):
    c, w = client
    r = c.post("/api/runs", json={"repo_url": "https://github.com/a/b", "file_path": "/src/x.py", "approver": "a@b.c"})
    assert r.status_code == 201 and r.json() == {"run_id": 99}
    assert w.started == (7, {"repo_url": "https://github.com/a/b", "branch": "main", "file_path": "src/x.py", "approver": "a@b.c"})


@pytest.mark.parametrize("body", [{"repo_url": "ftp://x", "file_path": "a.py"}, {"repo_url": "https://github.com/a/b", "file_path": "../etc/passwd"}])
def test_create_run_validation(client, body):
    c, w = client
    assert c.post("/api/runs", json=body).status_code == 422 and w.started is None


def test_detail_includes_report_and_cancel(client):
    c, w = client
    d = c.get("/api/runs/5").json()
    assert d["report"]["pr_url"] == "http://pr" and d["stages"][-1]["state"] == "done"
    assert c.post("/api/runs/5/cancel").status_code == 202 and w.cancelled == 5


def test_static_index_served(client):
    c, _ = client
    assert "TestGen AI" in c.get("/").text
