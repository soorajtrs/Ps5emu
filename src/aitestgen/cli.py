"""CLI entrypoint (used by the Databricks job's python_wheel_task and for local runs)."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from .config import Config
from .pipeline import run_from_job


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="aitestgen")
    p.add_argument("--repo-url", required=True)
    p.add_argument("--file-path", required=True)
    p.add_argument("--branch", default="main")
    p.add_argument("--approver", default="")
    p.add_argument("--llm-endpoint")
    p.add_argument("--output-dir")
    p.add_argument("--coverage-threshold", type=int, default=80)
    p.add_argument("--no-pr", action="store_true")
    a = p.parse_args(argv)
    cfg = Config(repo_url=a.repo_url, file_path=a.file_path, branch=a.branch, approver=a.approver,
                 coverage_threshold=a.coverage_threshold, open_pr=not a.no_pr)
    if a.llm_endpoint:
        cfg.llm_endpoint = a.llm_endpoint
    if a.output_dir:
        cfg.output_dir = a.output_dir
    report = run_from_job(cfg)
    print(json.dumps(asdict(report), indent=2))
    return 0 if report.status != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
