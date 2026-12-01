#!/usr/bin/env bash
# OloLand Citation Enforcer — Antigravity PreToolUse hook (file write/edit tools)
# Scans written/edited prose artifact text (.md, .markdown, .txt, .rst) for
# numerical claims ($-amounts, %, or Nx multiples) lacking an inline citation
# marker ([...](...), [Source: ...], (p. NNN), or app.ololand.ai/deal).
#
# In default warn/log mode (OLOLAND_CITATION_BLOCK=0), logs unsourced samples
# to ${OLOLAND_HOME:-$HOME/.ololand}/audit/citation-warnings-YYYY-MM-DD.ndjson
# and allows the write. Set OLOLAND_CITATION_BLOCK=1 to return decision="deny".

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
    print("{\"decision\":\"allow\"}")
    raise SystemExit(0)

try:
    payload = json.loads(raw)
except json.JSONDecodeError:
    print("{\"decision\":\"allow\"}")
    raise SystemExit(0)

if not isinstance(payload, dict):
    print("{\"decision\":\"allow\"}")
    raise SystemExit(0)

tool_call = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else {}

# Only enforce on prose/report files when a path is present, avoiding false
# positives on source code (.py, .ts, .css, .json, etc.).
path_str = ""
for key in ("Path", "TargetFile", "path", "file_path"):
    val = args.get(key)
    if isinstance(val, str) and val.strip():
        path_str = val.strip()
        break

PROSE_SUFFIXES = {".md", ".markdown", ".txt", ".rst"}
if path_str:
    suffix = Path(path_str).suffix.lower()
    if suffix and suffix not in PROSE_SUFFIXES:
        print("{\"decision\":\"allow\"}")
        raise SystemExit(0)

chunks = []
for key in ("Content", "Replacement", "CodeContent", "ReplacementContent", "content", "new_string"):
    val = args.get(key)
    if isinstance(val, str) and val:
        chunks.append(val)

rep_chunks = args.get("ReplacementChunks")
if isinstance(rep_chunks, list):
    for item in rep_chunks:
        if isinstance(item, dict) and isinstance(item.get("ReplacementContent"), str):
            chunks.append(item["ReplacementContent"])

content = "\n".join(chunks)
if not content.strip():
    print("{\"decision\":\"allow\"}")
    raise SystemExit(0)

CLAIM_RE = re.compile(r"(\$[0-9][0-9,.]*|[0-9]+(?:\.[0-9]+)?%|[0-9]+(?:\.[0-9]+)?x)")
CITATION_RE = re.compile(r"\[.*\]\(.*\)|\[Source:|\(p\. [0-9]+\)|app\.ololand\.ai/deal")

unsourced = []
for line in content.splitlines():
    if CLAIM_RE.search(line) and not CITATION_RE.search(line):
        unsourced.append(line.strip()[:240])
        if len(unsourced) >= 3:
            break

if not unsourced:
    print("{\"decision\":\"allow\"}")
    raise SystemExit(0)

base_dir = Path(os.environ.get("OLOLAND_HOME") or (Path.home() / ".ololand"))
audit_dir = base_dir / "audit"
audit_dir.mkdir(parents=True, exist_ok=True)
now = datetime.datetime.now(datetime.timezone.utc)
day = now.strftime("%Y-%m-%d")
log_path = audit_dir / f"citation-warnings-{day}.ndjson"
record = {
    "ts": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    "host": "antigravity",
    "tool": tool_call.get("name", "unknown"),
    "path": path_str,
    "conversation_id": payload.get("conversationId", ""),
    "blocked": os.environ.get("OLOLAND_CITATION_BLOCK", "0") == "1",
    "samples": unsourced,
}
with log_path.open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(record, ensure_ascii=False) + "\n")

if os.environ.get("OLOLAND_CITATION_BLOCK", "0") == "1":
    print(
        json.dumps(
            {
                "decision": "deny",
                "reason": (
                    "OloLand Citation Enforcer: numerical claims without source "
                    "citation detected. Add a markdown link, [Source: ...] tag, "
                    "or (p. NNN) page reference. Block-mode enabled "
                    "(OLOLAND_CITATION_BLOCK=1). Sample: " + unsourced[0]
                ),
            },
            ensure_ascii=False,
        )
    )
else:
    print(
        "[ololand-compliance-hooks] warning: numerical claims without citations detected. Sample:\n"
        + "\n".join(unsourced),
        file=sys.stderr,
    )
    print("{\"decision\":\"allow\"}")
'
