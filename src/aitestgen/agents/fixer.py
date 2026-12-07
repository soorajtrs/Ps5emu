"""Agent 4 - Fixer/reviewer: repairs failing or low-coverage generated tests."""
from __future__ import annotations

from ..llm import LLM
from .analyzer import SourceAnalysis
from .validator import ValidationResult
from .writer import extract_code

SYSTEM = """You fix pytest modules. Given the source under test, the current tests and the pytest output,
return the full corrected test module only (python code, no prose). Never weaken tests by deleting assertions
to hide real bugs; fix wrong expectations/mocks, and add tests for uncovered branches."""


class FixerAgent:
    name = "fixer"

    def __init__(self, llm: LLM):
        self.llm = llm

    def run(self, a: SourceAnalysis, tests: str, result: ValidationResult, threshold: int) -> str:
        reason = "tests FAILED" if not result.passed else f"coverage {result.coverage}% below {threshold}%"
        user = (f"Reason: {reason}\n\nSOURCE:\n```python\n{a.source}\n```\n\nTESTS:\n```python\n{tests}\n```\n\n"
                f"PYTEST OUTPUT:\n{result.output}")
        return extract_code(self.llm.chat(SYSTEM, user))
