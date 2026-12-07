"""Agent 3 - Validator: runs the generated tests with coverage in a subprocess."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ValidationResult:
    passed: bool
    coverage: float | None
    output: str


class ValidatorAgent:
    name = "validator"

    def __init__(self, timeout: int = 600):
        self.timeout = timeout

    def run(self, repo_root: Path, test_code: str, module_path: str) -> ValidationResult:
        with tempfile.TemporaryDirectory() as tmp:
            test_file = Path(tmp) / f"test_generated_{Path(module_path).stem}.py"
            test_file.write_text(test_code, encoding="utf-8")
            cov_json = Path(tmp) / "cov.json"
            cmd = [sys.executable, "-m", "pytest", str(test_file), "-q", "--tb=short", "-p", "no:cacheprovider",
                   f"--cov={Path(module_path).with_suffix('').as_posix().replace('/', '.')}",
                   f"--cov-report=json:{cov_json}", f"--rootdir={tmp}"]
            try:
                proc = subprocess.run(cmd, cwd=repo_root, capture_output=True, text=True, timeout=self.timeout,
                                      env=_env_with_paths(repo_root))
            except subprocess.TimeoutExpired:
                return ValidationResult(False, None, "pytest timed out")
            coverage = None
            if cov_json.exists():
                try:
                    coverage = float(json.loads(cov_json.read_text())["totals"]["percent_covered"])
                except (KeyError, ValueError):
                    pass
            return ValidationResult(proc.returncode == 0, coverage, (proc.stdout + proc.stderr)[-6000:])


def _env_with_paths(repo_root: Path) -> dict:
    import os

    env = dict(os.environ)
    paths = [str(repo_root), str(repo_root / "src")]
    env["PYTHONPATH"] = os.pathsep.join(paths + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    return env
