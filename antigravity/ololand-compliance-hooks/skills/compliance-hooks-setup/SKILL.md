---
name: compliance-hooks-setup
description: Use when the user asks to enable, configure, or troubleshoot OloLand compliance hooks in Antigravity, or to run an explicit citation, MNPI, or assumption-evidence compliance review on deal materials.
---

# OloLand Compliance Hooks — Antigravity Setup & Review

This plugin ships Antigravity-native lifecycle hooks (`hooks.json` at the plugin root) that run automatically alongside the `ololand` plugin or any other finance workflow.

## What runs automatically in Antigravity

- **SessionStart → Session Banner** (`scripts/session_banner.sh`): Injects a startup system message confirming which hooks and local ledgers are active.
- **PreToolUse → MNPI Guard** (`scripts/mnpi_guard.sh`): Inspects `toolCall.args` on `run_command`, `write_file`, `edit_file`, `write_to_file`, `replace_file_content`, and `multi_replace_file_content`. Blocks (`decision: "deny"`) when MNPI-suggestive patterns appear without `# mnpi:cleared`. Does **not** inspect `lastUserInput`, so discussing MNPI policy in chat does not trigger false positives.
- **PreToolUse → Citation Enforcer** (`scripts/citation_enforcer.sh`): Inspects prose/report writes (`.md`, `.markdown`, `.txt`, `.rst`) for numerical claims (`$`, `%`, `Nx`) without an inline citation (`[...](...)`, `[Source: ...]`, `(p. NNN)`, or `app.ololand.ai/deal`). Logs samples to `~/.ololand/audit/citation-warnings-YYYY-MM-DD.ndjson` and allows by default; set `OLOLAND_CITATION_BLOCK=1` to upgrade to `decision: "deny"`.
- **PreToolUse + PostToolUse → Local Audit Log** (`scripts/audit_log.sh`): Mirrors OloLand MCP calls (`call_mcp_tool` targeting an `ololand` server, or direct OloLand MCP tools) into `~/.ololand/audit/YYYY-MM-DD.ndjson`. Unrelated MCP servers are ignored.
- **PostToolUse → Provenance Writeback** (`scripts/provenance_writeback.sh`): Appends an NDJSON entry to `~/.ololand/provenance/YYYY-MM-DD.ndjson` after `compose_ic_memo`, `generate_investment_memo`, `generate_cim`, or `export_deal_dossier`.
- **PostToolUse → Tier Capacity Warning** (`scripts/tier_capacity_warning.sh`): Records a local audit breadcrumb if an OloLand MCP error payload reports `tier_capacity_exhausted`.

## Honest boundaries in Antigravity

- Antigravity's `PostToolUse` hook input carries `toolCall`, `stepIdx`, and `error`, **not** the full MCP response body. Consequently:
  - Provenance ledger status records `"error"` when `error` is non-empty and `"called"` otherwise; OloLand's server-side MCP rail audit ledger remains authoritative for full response outcomes (such as server-side `precondition_unmet` refusals).
  - Response-level **evidence-quality checks** (inspecting `approval_evidence_snapshot.warnings` or `quality_flags`) are performed explicitly by calling `get_assumption_control_summary`, `get_assumption_evidence_pack`, and `get_ic_package` (or running the `partner-signoff` skill's `ic-approve-readiness` runbook), rather than via a passive PostToolUse script.
- A `# mnpi:cleared` marker is a workflow guardrail only and does not establish legal or compliance authorization.

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `OLOLAND_CITATION_BLOCK` | `0` | Set to `1` to deny unsourced numerical claims in prose file writes instead of warning/logging. |
| `OLOLAND_HOME` | `~/.ololand` | Override the root directory for local `audit/` and `provenance/` NDJSON ledgers. |

## Local logs

```bash
jq -c '.' ~/.ololand/audit/$(date -u +%Y-%m-%d).ndjson
jq -c '.' ~/.ololand/provenance/$(date -u +%Y-%m-%d).ndjson
```

## Explicit compliance review checklist

When the user asks for an explicit compliance, citation, or MNPI review:
1. Confirm authorized scope before reviewing sensitive material. If authorization is unclear, stop and ask for human compliance confirmation.
2. Verify financial figures, multiples, and percentages against accessible OloLand tools (`get_financial_snapshot`, `search_deal_documents`, `get_evidence_links`) or user-supplied source excerpts; flag missing citations as unverified gaps.
3. For IC readiness, inspect `get_assumption_control_summary`, `get_assumption_evidence_pack`, and `get_ic_package` read-only — distinguish unsupported high/critical blockers from weak/partial warnings, and keep approval human-only in OloLand.

## Troubleshooting

- Verify the plugin is enabled in Antigravity Customizations or with `agy plugin list`.
- Test the MNPI guard directly:
  ```bash
  printf '{"toolCall":{"name":"run_command","args":{"CommandLine":"echo MNPI"}}}' | bash ./scripts/mnpi_guard.sh
  ```
- Local hooks need no OloLand credentials. For MCP tools, install and connect the companion `ololand` plugin via Antigravity's OAuth flow on `https://api.ololand.ai/mcp`.
