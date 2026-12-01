#!/usr/bin/env bash
# OloLand session banner — Antigravity SessionStart hook
# Outputs Antigravity SessionStart JSON with injectSteps so the session begins
# with a clear confirmation of active local compliance hooks.

set -euo pipefail

# Consume stdin cleanly (Antigravity passes session metadata JSON on stdin).
cat >/dev/null || true

cat <<'JSON'
{"injectSteps":[{"systemMessage":{"systemMessage":"[ololand-compliance-hooks armed] PreToolUse MNPI guard active on shell/file writes. PreToolUse citation enforcer active on markdown/text writes (warn/log mode; set OLOLAND_CITATION_BLOCK=1 to deny). Local provenance ledger: ~/.ololand/provenance/. Local audit ledger: ~/.ololand/audit/. OloLand MCP rail auditing remains authoritative for server-side calls."}}]}
JSON
