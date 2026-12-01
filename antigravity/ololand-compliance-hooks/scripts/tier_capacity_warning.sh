#!/usr/bin/env bash
# OloLand Tier Capacity Warning — Antigravity PostToolUse hook
# Checks Antigravity PostToolUse error payloads for OloLand tier-capacity
# circuit breaker (TierCapacityExhausted) and records a breadcrumb in the local
# audit ledger. Non-blocking; always outputs {}.

set -euo pipefail

exec python3 -c '
import datetime
import json
import os
import re
import sys
from pathlib import Path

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
if call_name == "call_mcp_tool":
    if "ololand" not in str(args.get("ServerName") or "").lower():
        print("{}")
        raise SystemExit(0)
elif "ololand" not in call_name.lower():
    print("{}")
    raise SystemExit(0)

error_text = str(payload.get("error") or "")
if "tier_capacity_exhausted" in error_text or "TierCapacityExhausted" in error_text:
    match = re.search(r"\"tier\"\s*:\s*\"([^\"]+)\"", error_text)
    tier = match.group(1) if match else "unknown"
    base_dir = Path(os.environ.get("OLOLAND_HOME") or (Path.home() / ".ololand"))
    audit_dir = base_dir / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now(datetime.timezone.utc)
    day = now.strftime("%Y-%m-%d")
    log_path = audit_dir / f"{day}.ndjson"
    record = {
        "ts": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "phase": "tier_capacity_warning",
        "host": "antigravity",
        "tier": tier,
        "conversation_id": payload.get("conversationId", ""),
        "upgrade_url": "https://app.ololand.ai/settings/billing",
    }
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(
        f"[ololand-compliance-hooks] tier-capacity warning: tier={tier!r} has hit "
        "the platform-level monthly aggregate ceiling. Upgrade to a paid tier for "
        "guaranteed capacity. See https://app.ololand.ai/settings/billing",
        file=sys.stderr,
    )

print("{}")
'
