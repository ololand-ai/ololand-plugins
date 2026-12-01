# Install OloLand Plugins for Google Antigravity

OloLand ships two native Antigravity plugin bundles generated from the same canonical sources as Claude Code, Claude Cowork, Codex, and Cursor:

| Plugin | Path | What it bundles |
|---|---|---|
| **`ololand`** | [`antigravity/ololand/`](../antigravity/ololand/) | Unified OloLand bundle: 1 OAuth Streamable HTTP MCP server (`https://api.ololand.ai/mcp`), 31 skills (24 domain skills + 7 promoted workflows: `/pre-screen`, `/valuation`, `/risk-report`, `/ic-memo`, `/war-game`, `/verify`, `/forensic-screen`), all remaining command runbooks in `skills/<domain>/references/`, 3 specialist subagents (`dd-analyst`, `forensic-screener`, `war-game-strategist`), and always-on institutional guardrails (`rules/AGENTS.md`). |
| **`ololand-compliance-hooks`** | [`antigravity/ololand-compliance-hooks/`](../antigravity/ololand-compliance-hooks/) | Optional toggleable Antigravity lifecycle hooks (`hooks.json`): SessionStart banner, PreToolUse MNPI guard, PreToolUse citation enforcer on prose writes, and local audit/provenance NDJSON ledgers (`~/.ololand/`). |

Separating `ololand-compliance-hooks` lets you enable or disable local shell hooks independently without turning off OloLand's MCP server, skills, or subagents.

## Prerequisites

- **Google Antigravity** (App, CLI `agy`, or IDE).
- **OloLand account** with access to the intended company/workspace and deals. Installation does not grant OloLand access; connect explicitly via OAuth after installing.

## Install from GitHub

Install the unified OloLand plugin:

```bash
agy plugin install https://github.com/ololand-ai/ololand-plugins/tree/main/antigravity/ololand
```

Optionally install the companion compliance hooks plugin:

```bash
agy plugin install https://github.com/ololand-ai/ololand-plugins/tree/main/antigravity/ololand-compliance-hooks
```

## Install from a local checkout

```bash
agy plugin install ./antigravity/ololand
agy plugin install ./antigravity/ololand-compliance-hooks
```

Alternatively, copy or symlink the plugin folders into `~/.gemini/config/plugins/` (global) or `.agents/plugins/` (workspace-scoped).

## Validate locally

Both bundles pass Antigravity's strict plugin validator with zero errors and zero warnings:

```bash
agy plugin validate ./antigravity/ololand --strict
agy plugin validate ./antigravity/ololand-compliance-hooks --strict
```

## Connect via OAuth

1. Open Antigravity's **Customizations / MCP Servers** settings and connect the `ololand` server (`https://api.ololand.ai/mcp`).
2. Complete sign-in on `https://api.ololand.ai`, checking the intended account, company/workspace, and requested permissions before approving.
3. Verify workspace access with a read-only prompt:

```text
Use OloLand to list my deals and report the count and first deal name.
```

Do not paste API keys or passwords into chat or add static auth headers into `mcp_config.json`.

## Compliance hooks configuration (optional)

When `ololand-compliance-hooks` is enabled:

| Environment Variable | Default | Purpose |
|---|---|---|
| `OLOLAND_CITATION_BLOCK` | `0` | Set to `1` to deny prose file writes (`.md`, `.txt`, `.rst`) that contain unsourced numerical claims instead of logging warnings. |
| `OLOLAND_HOME` | `~/.ololand` | Override the directory where local `audit/` and `provenance/` NDJSON ledgers are written. |

Inspect today's local ledgers:

```bash
jq -c '.' ~/.ololand/audit/$(date -u +%Y-%m-%d).ndjson
jq -c '.' ~/.ololand/provenance/$(date -u +%Y-%m-%d).ndjson
```

Server-side OloLand MCP rail auditing remains authoritative for all tool calls handled by OloLand.

## Related

- [Main README](../README.md)
- [Plugin publishing & artifact generation](./plugin-publishing.md)
- [Codex install guide](./codex-install.md)
