"""Databricks equivalent of the Foundry run_agent.py: smoke-test the LLM serving endpoint."""
import os

from databricks.sdk import WorkspaceClient

from aitestgen.llm import DatabricksLLM

endpoint = os.getenv("AITESTGEN_LLM_ENDPOINT", "databricks-claude-sonnet-4-5")
print(DatabricksLLM(endpoint, client=WorkspaceClient()).chat(
    "You generate pytest unit tests for data-engineering code.", "Tell me what you can help with."))
