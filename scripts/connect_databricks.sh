#!/bin/sh
# Connect the Databricks CLI to your workspace.
#   Interactive (browser OAuth):  ./scripts/connect_databricks.sh https://adb-123.4.azuredatabricks.net
#   Non-interactive (PAT):        DATABRICKS_TOKEN=dapi... ./scripts/connect_databricks.sh <host>
set -e
HOST="${1:-$DATABRICKS_HOST}"
PROFILE="${DATABRICKS_PROFILE:-DEFAULT}"
[ -n "$HOST" ] || { echo "usage: $0 <workspace-url>"; exit 1; }
if [ -n "$DATABRICKS_TOKEN" ]; then
  printf '%s' "$DATABRICKS_TOKEN" | databricks configure --host "$HOST" --profile "$PROFILE"
else
  databricks auth login --host "$HOST" --profile "$PROFILE"
fi
databricks current-user me --profile "$PROFILE"
echo "Connected. Next: ./scripts/bootstrap_workspace.sh"
