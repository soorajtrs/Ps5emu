"""Pipeline configuration (all values overridable via job parameters / env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class Config:
    repo_url: str = ""
    branch: str = "main"
    file_path: str = ""
    approver: str = ""
    # Databricks Foundation Model / external-model serving endpoint used by the agents.
    llm_endpoint: str = field(default_factory=lambda: os.getenv("AITESTGEN_LLM_ENDPOINT", "databricks-claude-sonnet-4-5"))
    max_fix_iterations: int = 3
    coverage_threshold: int = 80
    # Where run reports + generated tests are written (UC Volume or local path).
    output_dir: str = field(default_factory=lambda: os.getenv("AITESTGEN_OUTPUT_DIR", "./aitestgen_output"))
    # Secret scope holding `github-token` (needed to clone private repos and open PRs).
    secret_scope: str = field(default_factory=lambda: os.getenv("AITESTGEN_SECRET_SCOPE", "aitestgen"))
    open_pr: bool = True
