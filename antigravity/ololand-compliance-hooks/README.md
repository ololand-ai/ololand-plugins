# OloLand Compliance Hooks for Antigravity

Drop-in Antigravity lifecycle hooks (`hooks.json`) providing an MNPI pre-tool guard, citation enforcement on prose file writes, and local audit/provenance NDJSON ledgers for M&A and private-equity workflows.

Designed to run alongside the unified [`ololand`](../ololand/) Antigravity plugin — kept as a separate bundle so you can toggle local shell hooks independently without disabling OloLand's MCP server, skills, or subagents.

## What ships

| Hook Event | Script | Matcher | Behavior |
|---|---|---|---|
| `SessionStart` | `scripts/session_banner.sh` | — | Injects a session startup message confirming armed hooks and ledger paths |
| `PreToolUse` | `scripts/mnpi_guard.sh` | `run_command\|write_file\|edit_file\|write_to_file\|replace_file_content\|multi_replace_file_content` | Inspects `toolCall.args` only (never `lastUserInput`); denies MNPI-pattern inputs lacking `# mnpi:cleared` |
| `PreToolUse` | `scripts/citation_enforcer.sh` | `write_file\|edit_file\|write_to_file\|replace_file_content\|multi_replace_file_content` | Scans `.md`/`.txt`/`.rst` writes for unsourced `$`/`%`/`Nx` claims; logs warnings by default (`OLOLAND_CITATION_BLOCK=1` to deny) |
| `PreToolUse` / `PostToolUse` | `scripts/audit_log.sh` | `call_mcp_tool\|mcp_.*ololand.*\|ololand_.*` | Mirrors OloLand MCP calls to `~/.ololand/audit/YYYY-MM-DD.ndjson` (ignores unrelated MCP servers) |
| `PostToolUse` | `scripts/provenance_writeback.sh` | `call_mcp_tool\|mcp_.*ololand.*\|ololand_.*` | Records `compose_ic_memo`, `generate_investment_memo`, `generate_cim`, and `export_deal_dossier` calls to `~/.ololand/provenance/YYYY-MM-DD.ndjson` |
| `PostToolUse` | `scripts/tier_capacity_warning.sh` | `call_mcp_tool\|mcp_.*ololand.*\|ololand_.*` | Records a local breadcrumb if an OloLand MCP error reports `tier_capacity_exhausted` |

## Install

```bash
agy plugin install https://github.com/ololand-ai/ololand-plugins/tree/main/antigravity/ololand-compliance-hooks
```

Or from a local checkout:

```bash
agy plugin install ./antigravity/ololand-compliance-hooks
```

## Configuration

| Environment Variable | Default | Purpose |
|---|---|---|
| `OLOLAND_CITATION_BLOCK` | `0` | Set to `1` to deny prose file writes with unsourced numerical claims |
| `OLOLAND_HOME` | `~/.ololand` | Override the local ledger directory |

Server-side OloLand MCP rail auditing remains authoritative for all tool calls handled by OloLand. See `skills/compliance-hooks-setup/SKILL.md` for details and troubleshooting.
