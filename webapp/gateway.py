"""Thin wrapper around the Databricks Jobs API for the test-generation job.

Kept separate from the HTTP layer so it can be swapped for a fake in tests.
"""
from __future__ import annotations

import json
import os
from typing import Any

JOB_NAME_FRAGMENT = "AI test generation pipeline"


def map_status(life_cycle: str | None, result: str | None) -> str:
    """Collapse Databricks run states into the five UI statuses."""
    life_cycle, result = life_cycle or "", result or ""
    if life_cycle in ("PENDING", "QUEUED", "WAITING_FOR_RETRY", "BLOCKED"):
        return "Queued"
    if life_cycle in ("RUNNING", "TERMINATING"):
        return "Running"
    if result == "SUCCESS":
        return "Passed"
    if result in ("CANCELED", "CANCELLED"):
        return "Cancelled"
    if life_cycle in ("INTERNAL_ERROR",) or result in ("FAILED", "TIMEDOUT", "MAXIMUM_CONCURRENT_RUNS_REACHED"):
        return "Failed"
    return "Running"


def _params(run: Any) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in getattr(run, "job_parameters", None) or []:
        out[p.name] = p.value or ""
    return out


def _state(run: Any) -> tuple[str | None, str | None]:
    st = getattr(run, "state", None)
    if not st:
        return None, None
    lc = getattr(st, "life_cycle_state", None)
    rs = getattr(st, "result_state", None)
    return getattr(lc, "value", lc), getattr(rs, "value", rs)


def summarize(run: Any) -> dict[str, Any]:
    lc, rs = _state(run)
    p = _params(run)
    return {
        "run_id": run.run_id,
        "file_path": p.get("file_path", ""),
        "repo_url": p.get("repo_url", ""),
        "branch": p.get("branch", ""),
        "approver": p.get("approver", ""),
        "status": map_status(lc, rs),
        "state_message": getattr(getattr(run, "state", None), "state_message", "") or "",
        "start_time": run.start_time,
        "end_time": run.end_time,
        "url": getattr(run, "run_page_url", "") or "",
    }


def parse_report(logs: str | None) -> dict[str, Any] | None:
    """The CLI prints its RunReport as pretty JSON on stdout; pull it out of the log text."""
    if not logs:
        return None
    start = logs.find("{")
    while start != -1:
        try:
            obj, _ = json.JSONDecoder().raw_decode(logs[start:])
            if isinstance(obj, dict) and "run_id" in obj and "status" in obj:
                return obj
        except ValueError:
            pass
        start = logs.find("{", start + 1)
    return None


class JobsGateway:
    def __init__(self, client: Any | None = None, job_id: int | None = None):
        if client is None:
            from databricks.sdk import WorkspaceClient

            client = WorkspaceClient()
        self.w = client
        env_id = os.getenv("TESTGEN_JOB_ID")
        self._job_id = job_id or (int(env_id) if env_id else None)

    @property
    def job_id(self) -> int:
        if self._job_id is None:
            matches = [j for j in self.w.jobs.list(name=None) if JOB_NAME_FRAGMENT in (j.settings.name or "")]
            if not matches:
                raise LookupError("Test-generation job not found; run `databricks bundle deploy` or set TESTGEN_JOB_ID")
            self._job_id = matches[0].job_id
        return self._job_id

    def list_runs(self, limit: int = 25) -> list[dict[str, Any]]:
        runs = self.w.jobs.list_runs(job_id=self.job_id, limit=limit, expand_tasks=False)
        # list_runs omits job_parameters on some SDK versions, so enrich from get_run when missing.
        out = []
        for r in runs:
            if not getattr(r, "job_parameters", None):
                r = self.w.jobs.get_run(run_id=r.run_id)
            out.append(summarize(r))
        return out

    def start(self, repo_url: str, branch: str, file_path: str, approver: str) -> int:
        wait = self.w.jobs.run_now(
            job_id=self.job_id,
            job_parameters={"repo_url": repo_url, "branch": branch, "file_path": file_path, "approver": approver},
        )
        return wait.response.run_id

    def detail(self, run_id: int) -> dict[str, Any]:
        run = self.w.jobs.get_run(run_id=run_id)
        info = summarize(run)
        report = None
        for task in getattr(run, "tasks", None) or []:
            try:
                out = self.w.jobs.get_run_output(run_id=task.run_id)
            except Exception:  # output unavailable until the task finishes
                continue
            report = parse_report(getattr(out, "logs", None))
            if report:
                break
        info["report"] = report
        info["stages"] = stages_for(info["status"], report)
        return info

    def cancel(self, run_id: int) -> None:
        self.w.jobs.cancel_run(run_id=run_id)


STAGES = ["Analyzer", "Writer", "Validator", "Fixer", "Publisher"]


def stages_for(status: str, report: dict[str, Any] | None) -> list[dict[str, str]]:
    """Derive the stepper from what we know. Databricks only exposes one task, so without a
    report we can only say whether the whole pipeline is queued, running, or finished."""
    if report:
        iterations = report.get("iterations", 0) or 0
        passed = bool(report.get("passed"))
        pr = bool(report.get("pr_url"))
        return [
            {"name": "Analyzer", "state": "done"},
            {"name": "Writer", "state": "done"},
            {"name": "Validator", "state": "done" if passed or iterations else "active"},
            {"name": "Fixer", "state": "done" if iterations > 1 else "skipped"},
            {"name": "Publisher", "state": "done" if pr else ("skipped" if status == "Passed" else "todo")},
        ]
    if status == "Queued":
        return [{"name": n, "state": "todo"} for n in STAGES]
    if status == "Running":
        return [{"name": n, "state": "active" if i == 0 else "todo"} for i, n in enumerate(STAGES)]
    state = "done" if status == "Passed" else "todo"
    return [{"name": n, "state": state} for n in STAGES]
