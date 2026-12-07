"""LLM access via Databricks Model Serving (OpenAI-compatible chat payload)."""
from __future__ import annotations

from typing import Protocol


class LLM(Protocol):
    def chat(self, system: str, user: str) -> str: ...


class DatabricksLLM:
    """Calls a Databricks serving endpoint (Foundation Model API, external model, or custom agent)."""

    def __init__(self, endpoint: str, max_tokens: int = 4096, temperature: float = 0.1, client=None):
        if client is None:
            from databricks.sdk import WorkspaceClient  # auth: env vars, ~/.databrickscfg or job identity

            client = WorkspaceClient()
        self._w = client
        self.endpoint = endpoint
        self.max_tokens = max_tokens
        self.temperature = temperature

    def chat(self, system: str, user: str) -> str:
        resp = self._w.api_client.do(
            "POST",
            f"/serving-endpoints/{self.endpoint}/invocations",
            body={
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "max_tokens": self.max_tokens,
                "temperature": self.temperature,
            },
        )
        content = resp["choices"][0]["message"]["content"]
        if isinstance(content, list):  # some endpoints return content blocks
            content = "".join(b.get("text", "") for b in content if isinstance(b, dict))
        return content
