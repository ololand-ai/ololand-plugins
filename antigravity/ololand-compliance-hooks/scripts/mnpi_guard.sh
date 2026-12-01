#!/usr/bin/env bash
# OloLand MNPI Guard — Antigravity PreToolUse hook
# Reads Antigravity camelCase PreToolUse JSON on stdin and inspects ONLY
# toolCall.args (never lastUserInput, cwd, or transcriptPath) for MNPI patterns.
#
# Allow-marker: `# mnpi:cleared` anywhere in toolCall.args.
# Antigravity PreToolUse contract: always output JSON on stdout with required
# "decision" ("allow" or "deny") and optional "reason".

set -euo pipefail

exec python3 -c '
import json
import re
import sys

raw = sys.stdin.read()
if not raw.strip():
    print("{\"decision\":\"allow\"}")
    raise SystemExit(0)

PATTERNS = re.compile(
    r"material non-public|insider trading window|MNPI|blackout period|earnings under embargo",
    re.IGNORECASE,
)

# Inspect only toolCall.args when valid Antigravity JSON is received so user
# chat prompts mentioning "MNPI" in lastUserInput do not cause false positives.
# Fall back to scanning raw text only if stdin is malformed JSON (fail-closed).
try:
    payload = json.loads(raw)
except json.JSONDecodeError:
    target = raw
else:
    if isinstance(payload, dict) and isinstance(payload.get("toolCall"), dict):
        args = payload["toolCall"].get("args")
        target = json.dumps(args, ensure_ascii=False) if args is not None else ""
    else:
        target = raw

if PATTERNS.search(target) and "# mnpi:cleared" not in target:
    print(
        json.dumps(
            {
                "decision": "deny",
                "reason": (
                    "OloLand MNPI Guard: tool input references material non-public "
                    "information patterns without a # mnpi:cleared marker. Add the "
                    "marker after compliance review, or rephrase to use only public "
                    "sources."
                ),
            },
            ensure_ascii=False,
        )
    )
else:
    print("{\"decision\":\"allow\"}")
'
