"""Orchestrator: Analyzer -> Writer -> (Validator <-> Fixer loop) -> Publisher."""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .agents import AnalyzerAgent, FixerAgent, PublisherAgent, TestWriterAgent, ValidatorAgent
from .config import Config
from .llm import LLM


@dataclass
class RunReport:
    run_id: str
    file_path: str
    status: str = "started"  # approved_pending | needs_attention | failed
    iterations: int = 0
    passed: bool = False
    coverage: float | None = None
    pr_url: str = ""
    history: list[dict] = field(default_factory=list)


def clone_repo(repo_url: str, branch: str, dest: Path, token: str = "") -> None:
    url = repo_url
    if token and url.startswith("https://"):
        url = url.replace("https://", f"https://x-access-token:{token}@", 1)
    subprocess.run(["git", "clone", "--depth", "1", "--branch", branch, url, str(dest)],
                   check=True, capture_output=True, text=True)


def repo_slug(repo_url: str) -> str:
    m = re.search(r"github\.com[/:]([^/]+/[^/.]+?)(?:\.git)?/?$", repo_url)
    if not m:
        raise ValueError(f"not a GitHub repo URL: {repo_url}")
    return m.group(1)


def run_pipeline(cfg: Config, llm: LLM, repo_root: Path, github_token: str = "",
                 publisher: PublisherAgent | None = None) -> RunReport:
    report = RunReport(run_id=uuid.uuid4().hex, file_path=cfg.file_path)
    try:
        analysis = AnalyzerAgent().run(repo_root, cfg.file_path)
        tests = TestWriterAgent(llm).run(analysis)
        validator, fixer = ValidatorAgent(), FixerAgent(llm)
        for i in range(1, cfg.max_fix_iterations + 2):
            result = validator.run(repo_root, tests, cfg.file_path)
            report.iterations, report.passed, report.coverage = i, result.passed, result.coverage
            report.history.append({"iteration": i, "passed": result.passed, "coverage": result.coverage})
            good = result.passed and (result.coverage or 0) >= cfg.coverage_threshold
            if good or i > cfg.max_fix_iterations:
                break
            tests = fixer.run(analysis, tests, result, cfg.coverage_threshold)
        good = report.passed and (report.coverage or 0) >= cfg.coverage_threshold
        report.status = "approved_pending" if good else "needs_attention"
        out = Path(cfg.output_dir) / report.run_id
        out.mkdir(parents=True, exist_ok=True)
        (out / f"test_{Path(cfg.file_path).stem}.py").write_text(tests)
        if cfg.open_pr and (publisher or github_token):
            pub = publisher or PublisherAgent(github_token, repo_slug(cfg.repo_url))
            summary = (f"Status: **{report.status}** - tests passed: {report.passed}, "
                       f"coverage: {report.coverage}% (threshold {cfg.coverage_threshold}%), "
                       f"fix iterations: {report.iterations}")
            report.pr_url = pub.run(cfg.branch, cfg.file_path, tests, report.run_id, summary, cfg.approver)
    except Exception as exc:  # surface in the job result instead of losing it
        report.status = "failed"
        report.history.append({"error": f"{type(exc).__name__}: {exc}"})
        _write_report(cfg, report)
        raise
    _write_report(cfg, report)
    return report


def _write_report(cfg: Config, report: RunReport) -> None:
    out = Path(cfg.output_dir) / report.run_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(asdict(report), indent=2))


def run_from_job(cfg: Config) -> RunReport:
    """Job entrypoint: clone the repo, run the agents with Databricks-hosted LLM + secrets."""
    from databricks.sdk import WorkspaceClient

    from .llm import DatabricksLLM

    w = WorkspaceClient()
    token = ""
    try:
        token = w.dbutils.secrets.get(cfg.secret_scope, "github-token")
    except Exception:
        pass  # public repo / PR step skipped without a token
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "repo"
        clone_repo(cfg.repo_url, cfg.branch, root, token)
        return run_pipeline(cfg, DatabricksLLM(cfg.llm_endpoint, client=w), root, token)
