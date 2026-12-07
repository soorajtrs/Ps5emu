"""Agent 2 - Test writer: generates a pytest module for the target file."""
from __future__ import annotations

import re

from ..llm import LLM
from .analyzer import SourceAnalysis

SYSTEM = """You are a senior data-engineering test author. Write a complete pytest module.
Rules:
- Output ONLY python code (no prose). Import the module under test by its dotted path.
- Cover happy paths, edge cases (empty/null inputs) and error paths. No network or workspace calls: mock them.
- If the code uses PySpark, use a local SparkSession fixture (master local[1]) with tiny in-memory DataFrames.
- Tests must be deterministic and independent."""


def extract_code(text: str) -> str:
    m = re.search(r"```(?:python)?\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip() + "\n"


class TestWriterAgent:
    __test__ = False  # not a pytest class
    name = "test_writer"

    def __init__(self, llm: LLM):
        self.llm = llm

    def run(self, a: SourceAnalysis) -> str:
        user = (f"Module path: {a.path} (import as `{a.module}`)\n"
                f"Public functions: {a.functions}\nClasses: {a.classes}\nUses Spark: {a.uses_spark}\n\n"
                f"```python\n{a.source}\n```")
        return extract_code(self.llm.chat(SYSTEM, user))
