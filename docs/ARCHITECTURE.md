# Architecture: Azure AI Foundry → Databricks

| Concern | Azure version | Databricks version |
|---|---|---|
| CI runner | self-hosted Windows + PowerShell | GitHub-hosted `ubuntu-latest`, bash |
| Orchestration | external HTTP service (`AI_PIPELINE_URL`) | **Databricks Job** deployed with a **Declarative Automation / Asset Bundle** (`databricks.yml`, `resources/test_gen_job.yml`) |
| Trigger | `POST /api/trigger` + API key | `databricks bundle run test_generation --params ...` |
| LLM / agent | Foundry agent `Test-generation-agent` | Model Serving endpoint (Foundation Model API, e.g. `databricks-claude-sonnet-4-5`; configurable) |
| Auth | `DefaultAzureCredential` | Databricks unified auth (OAuth M2M / PAT / job identity) |
| Secrets | GitHub secrets | Databricks secret scope `aitestgen` (`github-token`) |
| Human approval | approver email + review page | Draft PR with generated tests; approver is requested as reviewer; job failure emails |
| Compute | n/a | Serverless job environment (swap to `new_cluster` if needed) |

## Flow

```
push / PR ──► GitHub Action: coverage < 80% or no tests?
                 └─► databricks bundle deploy + run (one run per changed file)
                        └─► Job: python_wheel_task `aitestgen`
                              clone repo → Analyzer (AST) → TestWriter (LLM)
                                → Validator (pytest+cov) ⇄ Fixer (LLM)  ≤ N loops
                                → Publisher: draft PR with tests  (human approves/merges)
                              report.json written to output dir (use a UC Volume path)
```

## Agents (`src/aitestgen/agents`)
1. **Analyzer** – static analysis, detects PySpark/Delta usage (no LLM).
2. **TestWriter** – generates pytest module (local SparkSession fixtures for Spark code).
3. **Validator** – runs generated tests with coverage in an isolated subprocess.
4. **Fixer** – repairs failures / coverage gaps using pytest output (bounded loop).
5. **Publisher** – opens a draft PR; nothing is merged without human review.

## Setup
```bash
./install.sh                                   # CLI + deps
./scripts/connect_databricks.sh https://<workspace-url>
GITHUB_TOKEN=ghp_... ./scripts/bootstrap_workspace.sh   # scope, secret, validate, deploy
databricks bundle run test_generation --params repo_url=https://github.com/<o>/<r>,file_path=src/etl.py
```
GitHub repo secrets: `DATABRICKS_HOST` plus `DATABRICKS_TOKEN` (or `DATABRICKS_CLIENT_ID`/`DATABRICKS_CLIENT_SECRET`), optional `APPROVER_EMAIL`.
Set `output_dir` to a Unity Catalog Volume (`/Volumes/<cat>/<schema>/<vol>/...`) for durable reports.
