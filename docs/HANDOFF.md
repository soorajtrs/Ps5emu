# Handoff: Databricks AI test-pipeline (move to local session)

## Goal
User had a zip (`test_fmw.zip`, Azure AI Foundry scaffold: GitHub workflow + `run_agent.py` calling Foundry agent
"Test-generation-agent"). Re-architected for Databricks, plus install the Databricks CLI and connect it to the workspace.

## State
- Branch: `claude/peaceful-faraday-x8of1w` (pushed to `soorajtrs/ps5emu`). Repo had no prior commits; all files are new.
- Done: multi-agent pipeline (`src/aitestgen`: analyzer, writer, validator, fixer, publisher), Asset Bundle
  (`databricks.yml`, `resources/test_gen_job.yml`), Ubuntu GitHub workflow, scripts (`install.sh`, `scripts/*`), docs.
  6 unit tests pass locally (`pip install -e ".[dev]" && pytest`). `databricks bundle validate` parses; fails only on missing auth.
- NOT done / untested: connecting CLI to workspace, `bundle deploy`, running the job, LLM endpoint call, PR creation.
  The Azure original agent logic was not in the zip; the agent prompts here are new.

## Workspace
- Host: https://enb-accenture.cloud.databricks.com (AWS-style domain)
- CLI was installed only in the cloud container (v1.30.0). It is NOT installed on the user's Mac
  (`zsh: command not found: databricks`). The user declined to give a token to the cloud session.
- Cloud session could not attach to the Mac (no folder offered to cloud sessions).

## Next steps (local)
1. `brew tap databricks/tap && brew install databricks`  (or official install.sh via curl | sudo sh)
2. `databricks auth login --host https://enb-accenture.cloud.databricks.com --profile DEFAULT`  (or PAT: `databricks configure ...`)
3. `databricks current-user me`
4. `git clone -b claude/peaceful-faraday-x8of1w <repo-url>`; `python -m pip wheel . --no-deps -w dist`
5. `GITHUB_TOKEN=<pat> ./scripts/bootstrap_workspace.sh` (creates secret scope `aitestgen`, validates, deploys)
6. `databricks bundle run test_generation --params repo_url=...,file_path=...`

## Things to verify / known caveats
- LLM endpoint default `databricks-claude-sonnet-4-5` is a guess: check Serving in the workspace, set `llm_endpoint` var.
- Job env dependency `../dist/*.whl` needs the wheel built first; check serverless env spec works in the workspace.
- Workflow secrets needed: `DATABRICKS_HOST`, `DATABRICKS_TOKEN` (or CLIENT_ID/SECRET), optional `APPROVER_EMAIL`.
- Workflow always deploys to `dev` target; `prod` target is a stub.
- Publisher/llm/cli have low test coverage (pipeline mocked with a fake LLM).
