#!/usr/bin/env bash
# OloLand Provenance Writeback — Antigravity PostToolUse hook
# Writes a JSON line to ${OLOLAND_HOME:-$HOME/.ololand}/provenance/YYYY-MM-DD.ndjson
# after each OloLand generative tool call (IC memo, CIM, deal dossier export).
#
# Note on status: Antigravity PostToolUse stdin carries toolCall, stepIdx, and
# error, but does not include the MCP response body. Status is recorded as
# "error" when error is non-empty and "called" otherwise. Server-side OloLand
# MCP rail auditing remains authoritative for response-level outcomes.

set -euo pipefail

exec python3 -c '
import datetime
import getpass
import json
import os
import sys
from pathlib import Path

GENERATIVE_TOOLS = {
    "compose_ic_memo",
    "generate_investment_memo",
    "generate_cim",
    "export_deal_dossier",
}

raw = sys.stdin.read()
if not raw.strip():
    print("{}")
    raise SystemExit(0)

try:
    payload = json.loads(raw)
except json.JSONDecodeError:
    print("{}")
    raise SystemExit(0)

if not isinstance(payload, dict):
    print("{}")
    raise SystemExit(0)

tool_call = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
call_name = str(tool_call.get("name") or "")
args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else {}

tool_args = args
if call_name == "call_mcp_tool":
    server_name = str(args.get("ServerName") or "")
    if "ololand" not in server_name.lower():
        print("{}")
        raise SystemExit(0)
    resolved_tool = str(args.get("ToolName") or "")
    nested = args.get("Arguments")
    if isinstance(nested, dict):
        tool_args = nested
else:
    if "ololand" not in call_name.lower():
        print("{}")
        raise SystemExit(0)
    resolved_tool = call_name
    for candidate in GENERATIVE_TOOLS:
        if call_name.endswith(candidate):
            resolved_tool = candidate
            break

if resolved_tool not in GENERATIVE_TOOLS:
    print("{}")
    raise SystemExit(0)

deal_id = str(tool_args.get("deal_id") or "")
error_text = str(payload.get("error") or "")
status = "error" if error_text.strip() else "called"

base_dir = Path(os.environ.get("OLOLAND_HOME") or (Path.home() / ".ololand"))
ledger_dir = base_dir / "provenance"
ledger_dir.mkdir(parents=True, exist_ok=True)
now = datetime.datetime.now(datetime.timezone.utc)
day = now.strftime("%Y-%m-%d")
ledger_path = ledger_dir / f"{day}.ndjson"

record = {
    "ts": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    "host": "antigravity",
    "tool": resolved_tool,
    "deal_id": deal_id,
    "user": os.environ.get("USER") or getpass.getuser() or "unknown",
    "session": str(payload.get("conversationId") or os.environ.get("TERM_SESSION_ID") or "local"),
    "status": status,
}
with ledger_path.open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(record, ensure_ascii=False) + "\n")

print("{}")
'
