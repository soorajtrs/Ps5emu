# AI Unit-Test Framework for Databricks

Installs into a data-engineering repo and automatically generates, validates and proposes unit tests
(via draft PRs) using a multi-agent pipeline running as a Databricks Job. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Quick start: `./install.sh` → `./scripts/connect_databricks.sh <workspace-url>` → `./scripts/bootstrap_workspace.sh`.
Local tests: `pip install -e ".[dev]" && pytest`.
