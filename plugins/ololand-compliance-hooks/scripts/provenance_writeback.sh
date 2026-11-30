#!/usr/bin/env bash
# OloLand Provenance Writeback — PostToolUse hook
# Writes a JSON line to the local provenance ledger after each generative tool
# call (CIM, IC memo, dossier export). The ledger is intentionally local;
# OloLand's MCP rail owns server-side tool-call auditing.
#
# Schema per ledger line:
#   {"ts": ISO8601, "tool": str, "deal_id": str|null, "user": str, "session": str,
#    "status": "called"|"refused"}
#
# This is the local provenance layer Anthropic's empty hooks/ leaves to vendors.

set -euo pipefail

input="$(cat)"

ledger_dir="${HOME}/.ololand/provenance"
mkdir -p "$ledger_dir"
ledger="${ledger_dir}/$(date -u +%Y-%m-%d).ndjson"

ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
tool="$(printf '%s' "$input" | grep -oE '"tool_name"\s*:\s*"[^"]*"' | head -1 | sed 's/.*"\([^"]*\)"$/\1/' || echo unknown)"
deal_id="$(printf '%s' "$input" | grep -oE '"deal_id"\s*:\s*"[^"]*"' | head -1 | sed 's/.*"\([^"]*\)"$/\1/' || echo "")"
user="${USER:-unknown}"
session="${CLAUDE_SESSION_ID:-${TERM_SESSION_ID:-local}}"

# compose_ic_memo answers {"error": "precondition_unmet", ...} when the server
# refuses to start a memo. The call is still recorded, marked "refused", so a
# line is never dropped. Only the text after the tool_response key is read:
# tool_input is caller-supplied, and its quotes arrive escaped, so it cannot
# contain an unescaped "tool_response" key of its own.
status="called"
if [ "$tool" = "mcp__ololand__compose_ic_memo" ]; then
  case "$input" in
    *'"tool_response"'*)
      response="${input#*\"tool_response\"}"
      if printf '%s' "$response" | grep -qE 'error\\*"[[:space:]]*:[[:space:]]*\\*"precondition_unmet'; then
        status="refused"
      fi
      ;;
  esac
fi

printf '{"ts":"%s","tool":"%s","deal_id":"%s","user":"%s","session":"%s","status":"%s"}\n' \
  "$ts" "$tool" "$deal_id" "$user" "$session" "$status" >> "$ledger"

exit 0
