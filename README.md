# AI Unit-Test Framework for Databricks

Installs into a data-engineering repo and automatically generates, validates and proposes unit tests
(via draft PRs) using a multi-agent pipeline running as a Databricks Job. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Quick start: `./install.sh` → `./scripts/connect_databricks.sh <workspace-url>` → `./scripts/bootstrap_workspace.sh`.
Local tests: `pip install -e ".[dev]" && pytest`.

## Web app (Databricks App)

`webapp/` is a FastAPI + static-JS UI (Runs, New run, Run detail) that starts and monitors the
`test_generation` job through the Databricks Jobs API. It uses the ambient Databricks identity
(`WorkspaceClient()`), so on Databricks Apps no token is needed; locally it uses your CLI profile.

```bash
pip install -e ".[web]" && python -m uvicorn webapp.app:app --app-dir . --port 8000   # local
databricks bundle deploy && databricks bundle summary   # note the job id, or leave unset to find by name
# Deploy: upload webapp/ to the workspace, then
databricks apps create testgen-ai && databricks apps deploy testgen-ai --source-code-path <workspace path of webapp>
```
Set `TESTGEN_JOB_ID` to pin a job. The app's service principal needs CAN_MANAGE_RUN on the job.
Not exposed in the UI: LLM endpoint and max fix attempts (bundle variables, not job parameters).
