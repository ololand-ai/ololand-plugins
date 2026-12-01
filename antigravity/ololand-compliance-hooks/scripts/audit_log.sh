#!/usr/bin/env bash
# OloLand Audit Log — Antigravity Pre/PostToolUse hook for OloLand MCP calls
# Mirrors OloLand MCP invocations into ${OLOLAND_HOME:-$HOME/.ololand}/audit/YYYY-MM-DD.ndjson.
# Non-OloLand MCP calls (e.g. Stripe, Cloudflare) are ignored silently.
# Argument: "pre" or "post".

set -euo pipefail

phase="${1:-unknown}"

exec python3 -c '
import datetime
import json
import os
import sys
from pathlib import Path

phase = sys.argv[1]
raw = sys.stdin.read()

def emit_ok():
    print("{\"decision\":\"allow\"}" if phase == "pre" else "{}")

if not raw.strip():
    emit_ok()
    raise SystemExit(0)

try:
    payload = json.loads(raw)
except json.JSONDecodeError:
    emit_ok()
    raise SystemExit(0)

if not isinstance(payload, dict):
    emit_ok()
    raise SystemExit(0)

tool_call = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
call_name = str(tool_call.get("name") or "")
args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else {}

server_name = ""
resolved_tool = call_name
if call_name == "call_mcp_tool":
    server_name = str(args.get("ServerName") or "")
    resolved_tool = str(args.get("ToolName") or "unknown")
    if "ololand" not in server_name.lower():
        emit_ok()
        raise SystemExit(0)
else:
    if "ololand" not in call_name.lower():
        emit_ok()
        raise SystemExit(0)
    server_name = "ololand"

base_dir = Path(os.environ.get("OLOLAND_HOME") or (Path.home() / ".ololand"))
audit_dir = base_dir / "audit"
audit_dir.mkdir(parents=True, exist_ok=True)
now = datetime.datetime.now(datetime.timezone.utc)
day = now.strftime("%Y-%m-%d")
audit_path = audit_dir / f"{day}.ndjson"

trimmed_args = json.dumps(args, ensure_ascii=False)[:2048]
record = {
    "ts": now.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
    "phase": phase,
    "host": "antigravity",
    "server": server_name,
    "tool": resolved_tool,
    "conversation_id": payload.get("conversationId", ""),
    "step_idx": payload.get("stepIdx"),
    "error": payload.get("error", ""),
    "payload_head": trimmed_args,
}
with audit_path.open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(record, ensure_ascii=False) + "\n")

emit_ok()
' "$phase"
