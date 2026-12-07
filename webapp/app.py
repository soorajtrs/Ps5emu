"""TestGen AI web app: FastAPI backend + static frontend, deployable as a Databricks App."""
from __future__ import annotations

import re
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator

try:  # package import (tests) or flat import (Databricks Apps runs from webapp/)
    from .gateway import JobsGateway
except ImportError:
    from gateway import JobsGateway

STATIC = Path(__file__).parent / "static"
REPO_RE = re.compile(r"^https://[\w.-]+/[\w.-]+/[\w.-]+(\.git)?/?$")

_gateway: JobsGateway | None = None


def get_gateway() -> JobsGateway:
    global _gateway
    if _gateway is None:
        _gateway = JobsGateway()
    return _gateway


class NewRun(BaseModel):
    repo_url: str
    branch: str = "main"
    file_path: str
    approver: str = ""

    @field_validator("repo_url")
    @classmethod
    def _repo(cls, v: str) -> str:
        v = v.strip()
        if not REPO_RE.match(v):
            raise ValueError("repo_url must look like https://github.com/owner/repo")
        return v

    @field_validator("file_path")
    @classmethod
    def _path(cls, v: str) -> str:
        v = v.strip().lstrip("/")
        if not v or ".." in v.split("/"):
            raise ValueError("file_path must be a relative path inside the repository")
        return v

    @field_validator("branch")
    @classmethod
    def _branch(cls, v: str) -> str:
        return v.strip() or "main"


app = FastAPI(title="TestGen AI")


@app.get("/api/runs")
def list_runs(gw: JobsGateway = Depends(get_gateway)):
    runs = gw.list_runs()
    done = [r for r in runs if r["status"] in ("Passed", "Failed")]
    passed = sum(r["status"] == "Passed" for r in done)
    return {
        "runs": runs,
        "stats": {
            "total": len(runs),
            "pass_rate": round(100 * passed / len(done)) if done else None,
            "running": sum(r["status"] in ("Running", "Queued") for r in runs),
        },
    }


@app.post("/api/runs", status_code=201)
def create_run(body: NewRun, gw: JobsGateway = Depends(get_gateway)):
    return {"run_id": gw.start(body.repo_url, body.branch, body.file_path, body.approver)}


@app.get("/api/runs/{run_id}")
def get_run(run_id: int, gw: JobsGateway = Depends(get_gateway)):
    try:
        return gw.detail(run_id)
    except Exception as exc:
        raise HTTPException(404, f"Run not found: {exc}") from exc


@app.post("/api/runs/{run_id}/cancel", status_code=202)
def cancel_run(run_id: int, gw: JobsGateway = Depends(get_gateway)):
    gw.cancel(run_id)
    return {"ok": True}


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
