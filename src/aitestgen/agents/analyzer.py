"""Agent 1 - Analyzer: deterministic static analysis of the target module (no LLM)."""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path

SPARK_MARKERS = ("pyspark", "databricks.connect", "delta")


@dataclass
class SourceAnalysis:
    path: str
    module: str
    source: str
    functions: list[str] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)
    uses_spark: bool = False


class AnalyzerAgent:
    name = "analyzer"

    def run(self, repo_root: Path, file_path: str) -> SourceAnalysis:
        full = (repo_root / file_path).resolve()
        if repo_root.resolve() not in full.parents:
            raise ValueError(f"file_path escapes repository: {file_path}")
        source = full.read_text(encoding="utf-8")
        tree = ast.parse(source)
        funcs = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and not n.name.startswith("_")]
        classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
        uses_spark = any(m in source for m in SPARK_MARKERS)
        module = ".".join(Path(file_path).with_suffix("").parts)
        return SourceAnalysis(file_path, module, source, funcs, classes, uses_spark)
