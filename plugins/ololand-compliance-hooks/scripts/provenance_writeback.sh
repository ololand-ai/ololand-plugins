#!/usr/bin/env bash
# OloLand Provenance Writeback — PostToolUse hook
# Writes a JSON line to the local provenance ledger after each generative tool
# call (CIM, IC memo, dossier export). The ledger is intentionally local;
# OloLand's MCP rail owns server-side tool-call auditing.
#
# Schema per ledger line:
#   {"ts": ISO8601, "tool": str, "deal_id": str|null, "user": str, "session": str,
#    "status": "called"|"refused"|"unknown"}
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
# line is never dropped. The status comes from a structured read of
# tool_response only (the object itself, a JSON string, MCP text blocks or
# structuredContent). tool_input and text inside other fields are never
# matched. Without jq, or on input jq cannot parse, the status is "unknown".
status="unknown"
if command -v jq >/dev/null 2>&1; then
  status="$(printf '%s' "$input" | jq -r '
    def decode: if type == "string" then (try fromjson catch null) else . end;
    def blocks: if type == "array" then (.[] | objects | .text? | decode) else empty end;
    . as $in
    | ($in.tool_response | decode) as $r
    | [ $r,
        ($r | blocks),
        ($r | objects | .structuredContent?, (.content? | decode), (.content? | blocks)) ]
    | map(select(type == "object" and .error == "precondition_unmet")) as $refusals
    | if $in.tool_name == "mcp__ololand__compose_ic_memo" and ($refusals | length) > 0
      then "refused" else "called" end
  ' 2>/dev/null || true)"
  case "$status" in called|refused) ;; *) status="unknown" ;; esac
fi

printf '{"ts":"%s","tool":"%s","deal_id":"%s","user":"%s","session":"%s","status":"%s"}\n' \
  "$ts" "$tool" "$deal_id" "$user" "$session" "$status" >> "$ledger"

exit 0
