#!/bin/sh
# One-time workspace setup: secret scope for the GitHub token (clone + draft PRs).
set -e
SCOPE="${AITESTGEN_SECRET_SCOPE:-aitestgen}"
databricks secrets create-scope "$SCOPE" 2>/dev/null || echo "scope $SCOPE exists"
[ -n "$GITHUB_TOKEN" ] && databricks secrets put-secret "$SCOPE" github-token --string-value "$GITHUB_TOKEN"
databricks bundle validate -t dev
databricks bundle deploy -t dev
