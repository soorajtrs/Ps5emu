from pathlib import Path

from aitestgen.agents import AnalyzerAgent
from aitestgen.agents.writer import extract_code
from aitestgen.config import Config
from aitestgen.pipeline import repo_slug, run_pipeline

GOOD = "from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n"
BAD = "from calc import add\n\ndef test_add():\n    assert add(1, 2) == 4\n"


class FakeLLM:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    def chat(self, system, user):
        self.calls += 1
        return "```python\n" + self.replies.pop(0) + "```"


class FakePublisher:
    def run(self, *a):
        return "https://github.com/o/r/pull/1"


def _repo(tmp_path: Path) -> Path:
    (tmp_path / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    return tmp_path


def test_extract_code_strips_fences():
    assert extract_code("x\n```python\nprint(1)\n```") == "print(1)\n"


def test_analyzer_finds_public_functions(tmp_path):
    a = AnalyzerAgent().run(_repo(tmp_path), "calc.py")
    assert a.functions == ["add"] and a.module == "calc" and not a.uses_spark


def test_analyzer_rejects_path_escape(tmp_path):
    import pytest

    with pytest.raises(ValueError):
        AnalyzerAgent().run(_repo(tmp_path), "../etc/passwd")


def test_repo_slug():
    assert repo_slug("https://github.com/acme/data-etl.git") == "acme/data-etl"


def test_pipeline_fixes_failing_tests_then_opens_pr(tmp_path):
    root = _repo(tmp_path)
    cfg = Config(repo_url="https://github.com/o/r", file_path="calc.py", output_dir=str(tmp_path / "out"))
    llm = FakeLLM([BAD, GOOD])
    rep = run_pipeline(cfg, llm, root, publisher=FakePublisher())
    assert rep.status == "approved_pending" and rep.iterations == 2 and llm.calls == 2
    assert rep.pr_url.endswith("/pull/1")
    assert (tmp_path / "out" / rep.run_id / "report.json").exists()


def test_pipeline_flags_needs_attention_when_unfixable(tmp_path):
    cfg = Config(repo_url="https://github.com/o/r", file_path="calc.py", max_fix_iterations=1,
                 output_dir=str(tmp_path / "out"), open_pr=False)
    rep = run_pipeline(cfg, FakeLLM([BAD, BAD]), _repo(tmp_path))
    assert rep.status == "needs_attention" and not rep.passed
