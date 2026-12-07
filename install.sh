#!/bin/sh
# Installs the Databricks CLI (if missing) and this project's Python dependencies.
set -e
if ! command -v databricks >/dev/null 2>&1; then
  curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/main/install.sh | sh
fi
databricks --version
pip install -r requirements.txt --user
pip install -e . --user
