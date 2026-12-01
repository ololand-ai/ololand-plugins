# Plugin Publishing

This repository is a multi-target plugin marketplace. Maintainers edit canonical
YAML metadata and plugin implementation files, then generate Claude, Codex,
Cursor / Grok Bot, and Google Antigravity artifacts from the same source of truth.

## Source Of Truth

Edit these files by hand:

- `marketplace.yaml`
- `plugins/*/plugin.yaml`
- `plugins/*/skills/**`
- `plugins/*/commands/**`
- `plugins/*/agents/**`
- `plugins/*/hooks/**`
- `plugins/*/.mcp.json`
- `antigravity/ololand-compliance-hooks/scripts/*.sh`
- `antigravity/ololand-compliance-hooks/skills/**`
- `antigravity/ololand-compliance-hooks/README.md`

Do not hand-edit generated artifacts:

- `.claude-plugin/marketplace.json`
- `.agents/plugins/marketplace.json`
- `.cursor-plugin/marketplace.json`
- `plugins/*/.claude-plugin/plugin.json`
- `plugins/*/.codex-plugin/plugin.json`
- `plugins/*/.cursor-plugin/plugin.json`
- `plugins/*/.cursor-plugin/hooks.json`
- `plugins/*/skills/cmd-<command-name>/SKILL.md` files whose body says they were
  generated from Claude slash commands
- `antigravity/ololand/**` (generated in full from `plugins/ololand-dd`,
  `plugins/ololand-forensic-qoe`, and `plugins/cim-generator`)
- `antigravity/ololand-compliance-hooks/plugin.json`, `hooks.json`, and
  `assets/ololand-icon.png`

## Generate Artifacts

Install the generator dependency once:

```bash
python3 -m pip install -r scripts/requirements.txt
```

Regenerate all plugin artifacts:

```bash
python3 scripts/generate-plugin-artifacts.py
```

Check that generated artifacts are current:

```bash
./scripts/check-plugin-artifacts.sh
```

## Release Process

1. Create a release branch from `main`.
2. Update the relevant `plugins/<plugin>/plugin.yaml` version and metadata.
3. Update skills, commands, agents, hooks, or MCP config as needed.
4. Run `python3 scripts/generate-plugin-artifacts.py`.
5. Run `./scripts/check-plugin-artifacts.sh` and `./scripts/check-version-sync.sh`.
6. Open a PR including both source changes and generated artifacts.
7. Merge after GitHub Actions passes.
8. Tag the release, using either a plugin tag or marketplace tag:

```bash
git tag ololand-dd-v1.6.2
git push origin ololand-dd-v1.6.2
```

or:

```bash
git tag marketplace-v2026.05.12
git push origin marketplace-v2026.05.12
```

Pushing either tag pattern runs `.github/workflows/release.yml`, verifies the
generated artifacts again, and creates a GitHub Release with generated notes.

## Codex Compatibility

The generator writes Codex-compatible manifests at
`plugins/*/.codex-plugin/plugin.json` and a Codex marketplace at
`.agents/plugins/marketplace.json`.

Codex-specific plugin presentation metadata comes from each plugin's
`plugin.yaml` fields:

- `displayName`
- `shortDescription`
- `capabilities`
- `defaultPrompt`
- `interface`

The generator automatically includes Codex component paths when they exist:

- `skills` when `skills/*/SKILL.md` exists
- `hooks` when `hooks/hooks.json` exists
- `mcpServers` when `.mcp.json` exists
- `apps` when `.app.json` exists

Claude slash commands under `commands/*.md` are converted into generated Codex
skill wrappers under `skills/cmd-<command-name>/SKILL.md`. If a hand-written
skill already exists at that path, the generator fails instead of overwriting
it. Set `codex.generateCommandSkills: false` in a plugin's `plugin.yaml` to opt
out.

Claude sub-agent definitions remain in their existing folders. If Codex needs
equivalent behavior, add native Codex skills under `skills/` and regenerate
artifacts.

## Cursor / Grok Bot Compatibility

The generator writes Cursor-format manifests at
`plugins/*/.cursor-plugin/plugin.json` and a Cursor marketplace at
`.cursor-plugin/marketplace.json`. Grok Bot installs that format.

Cursor manifests reuse the same on-disk components as Claude and Codex:

- `skills` → `./skills/`
- `commands` → `./commands/`
- `agents` → `./agents/` when present
- `mcpServers` → `./.mcp.json` when present
- `logo` → `assets/ololand-icon.png` when present

Claude `hooks/hooks.json` files are not pointed at directly. Cursor auto-discovers
`hooks/hooks.json` unless the manifest sets `hooks`, and the Claude PreToolUse /
PostToolUse shape is not a Cursor hook file. The generator writes a SessionStart-only
Cursor hooks file at `.cursor-plugin/hooks.json` and points the manifest there.
Claude matcher-based tool hooks stay unported; use the shared compliance and
citation skills for explicit review on Cursor / Grok Bot.

`scripts/check-cursor-plugins.py` (run from `check-plugin-artifacts.sh`) verifies
that every Cursor manifest parses, referenced paths exist, skill frontmatter is
valid, and MCP configs contain no literal secrets.

## Google Antigravity Compatibility

`scripts/generate-plugin-artifacts.py` (via `scripts/antigravity_builder.py`)
generates two standalone native Antigravity bundles under `antigravity/`, keeping
`plugins/` untouched so Cowork's 430 KiB budget, Claude Directory file checks,
and OpenAI hook SHA-256 fingerprints stay intact:

- `antigravity/ololand/` — Unified OloLand bundle combining `ololand-dd`,
  `ololand-forensic-qoe`, and `cim-generator` under one Streamable HTTP OAuth
  `mcp_config.json` (`https://api.ololand.ai/mcp`), 31 skills (24 domain skills +
  7 promoted workflows), all remaining command runbooks under
  `skills/<domain>/references/`, 3 Antigravity-native agents (`model: pro`,
  `mainAgent: true`, `subagent: true`), and always-on `rules/AGENTS.md`.
- `antigravity/ololand-compliance-hooks/` — Separate toggleable bundle shipping a
  root `hooks.json` and Antigravity-contract shell scripts (`PLUGIN_ROOT`,
  camelCase `toolCall` stdin, JSON stdout decisions / `injectSteps`).

`scripts/check-antigravity-plugins.py` and `scripts/test_antigravity_plugins.py`
run automatically inside `scripts/check-plugin-artifacts.sh`. Locally, also run:

```bash
agy plugin validate ./antigravity/ololand --strict
agy plugin validate ./antigravity/ololand-compliance-hooks --strict
```

See [docs/antigravity-install.md](./antigravity-install.md) for user installation
and OAuth setup.

## Portable OpenAI Draft Uploads

Keep local Claude/Codex sources and private `.app.json` bindings in place.
Export a separate public ZIP for each plugin; the exporter does not modify
the source or include local hooks, scripts, or private application bindings:

```bash
python3 scripts/export-openai-plugin.py ololand-dd --output ../artifacts/ololand-dd-openai-draft.zip
python3 scripts/export-openai-plugin.py ololand-forensic-qoe --output ../artifacts/ololand-forensic-qoe-openai-draft.zip
python3 scripts/export-openai-plugin.py ololand-compliance-hooks --output ../artifacts/ololand-compliance-hooks-openai-draft.zip
python3 scripts/export-openai-plugin.py cim-generator --output ../artifacts/cim-generator-openai-draft.zip
python3 -m unittest discover -s scripts -p 'test_export_openai_plugin.py' -v
```

Each upload includes a workflow skill for every compatible `commands/*.md`, even when
`codex.generateCommandSkills` is false. Commands are rendered from canonical
Markdown directly into the temporary export; generated local wrappers are not
required. References to local commands are translated to packaged workflow
names. Forensic review fixtures and existing draft cases remain scoped to the
Forensic package, along with its PDF cost-confirmation and coverage limits.

Incompatible workflows are disclosed in the exported
`unsupported-workflows.json` with canonical workflow ID, omitted skill ID,
status, reason, and permitted next action. The OpenAI DD upload excludes
`ololand-dd/commands/dd-correct.md` (`ololand-dd-dd-correct`): its current
`submit_agent_claim_correction` handler always records `surface=cowork`, so an
OpenAI invocation would have incorrect provenance. The canonical command and
any local wrappers remain unchanged. Exported cross-references explain the
unsupported workflow, and DD skills explicitly prohibit invoking that handler
from OpenAI or claiming a correction was submitted. This upload contains 58 of
the 60 DD command workflows. The two exclusions are the Cowork-only
claim-correction workflow and the native cap-table workflow; cap-table tools are
unavailable on the ChatGPT OAuth rail. The cap-table command must be used in the
native OloLand app or another connected native MCP host. Neither exclusion is a
completed or portable write.

Every local `agents/*.md` role also requires an explicit entry in
`openai.portable.agentRoles`, with `adapter: explicit-role-workflow-v1` and the
SHA-256 `sourceSha256` of that role's Markdown source. The reviewed DD analyst,
forensic screener, and war-game strategist roles export as distinct role skills.
They preserve bounded execution authority, evidence controls, and human gates.
When the host lacks authorized delegation, the assistant follows the role's
steps sequentially and must not claim independent agents ran. Local model
selectors are not copied. Missing, unknown, changed, or new unmapped roles fail
closed rather than silently disappearing from an upload.

OpenAI listing overrides belong in `openai.interface` in canonical YAML. Supply
`shortDescription` (at most 30 characters), a supported display name, accurate
`longDescription`, HTTPS website/support/privacy/terms URLs, and real package
paths for `logo` and `composerIcon`. All four packages reuse the existing
OloLand icon. Metadata under `openai.portable` describes export adapters and
is not published as an OpenAI manifest extension.
Override `defaultPrompt` here when the original host's starter actions are
unavailable in OpenAI. Compliance starters request explicit review, connection
setup, and read-only evidence review; the original local-hook starters remain
unchanged in canonical host metadata.

A source with `hooks/` must declare a recognized
`openai.portable.hooksAdapter` with its adapter `id` and the SHA-256
`sourceSha256` of `hooks/hooks.json`, plus `sourceFilesSha256`, a complete map of
plugin-relative paths to hashes for that manifest and every file in the local
`scripts/` tree. This covers direct implementations and local helper scripts:
Compliance includes all seven implementation scripts and uses
`explicit-compliance-review-v1`, the only recognized adapter. DD shipped a
setup hook until 1.27.2 and now has none; a DD hook tree fails the export
rather than reviving the retired `explicit-dd-setup-v1`. Missing/unknown adapters or a
changed manifest, changed/added implementation, incomplete map, or missing hook
tree fails closed. Symlinked manifests, scripts, directories, and command
sources are rejected before their redirected contents are read. The hook
manifest parser accepts only reviewed local bash invocations and the exact
existing guarded banner/setup forms; outside/traversal/dynamic paths, injected
shell commands, and unknown invocation forms are rejected without execution.
Review the changed source and its portable
limitations before updating that declaration; do not simply refresh the hash
to bypass the check. The hashes verify reviewed bytes, not the security or
behavioral equivalence of arbitrary shell code. Security review remains
necessary when implementation or dependencies change. A source without `.mcp.json` can declare its public HTTPS
connection under `openai.portable.mcpServers`; Compliance does so explicitly.

OpenAI cannot execute local lifecycle hooks. DD has no hooks; its setup skill
is an explicit OAuth connection workflow. The Compliance adapter provides **user-invoked** setup and
document/deal review. It cannot automatically block arbitrary client or other
application tools, enforce citations across sessions, mirror local audit logs,
write local provenance ledgers, or claim the local hooks are armed. These
workflows are not equivalent to automatic hook enforcement. Server-side MCP
rail auditing remains authoritative for calls handled by that server; evidence
blockers and human-only approval gates remain in OloLand.

The offline tests inspect the actual archives, account for every command as
packaged or explicitly unsupported, confirm portable MCP dependencies, verify binding/credential exclusion,
exercise fail-closed adapters, check source preservation, and validate each
listing's five positive and three negative draft cases and required string
fields. DD's cases cover baseline reads, an explicit model candidate, the Full
DD role, IC readiness/human handoff, and source-backed draft verification.
CIM's cases cover complete and selected reads, missing/in-progress states, and
explicit generation. Compliance's cases cover supplied-material review,
citations, MNPI authorization scope, assumption evidence, and reconnection;
manual review cases do not falsely require or claim an MCP invocation.
Descriptions identify reviewer data/access prerequisites. They do not
execute live reviewer scenarios or establish portal readiness. Keep these ZIPs
as drafts until authorized live review, reviewer access, authentic demo
recordings, and submission prerequisites are completed. Do not invent demo
URLs or mark unrun review cases as passed.
Omit publication country selections until the actual authorized choices are
known. The publisher has explicitly selected all supported countries for all
four portable packages, represented by `countries: []`. This preserves
Forensic's previously settled selection and records the confirmed choices for
DD, CIM, and Compliance.

`check-plugin-artifacts.sh` runs the exporter unittest suite after checking
generated metadata. Both pull-request artifact CI and tagged release CI use
that shared script, so an exporter regression blocks either path. The suite
also checks that its failure propagates through the script.


## Claude Directory Packages

The directory packages use host-managed OAuth at the fixed OloLand HTTPS MCP
endpoint. Do not add credential environment reads, credential-file reads, manual
Authorization headers, or headless key-writing helpers to these bundles. The
user completes sign-in and reviews consent in the host's normal connection flow.
Automated environments without that flow are not supported by these packages.

The directory accepts command hooks, and files other than Markdown, text,
JSON, YAML and PNG/JPEG/GIF/WebP/ICO images, only from Verified organizations.
OloLand is not Verified, so the listed packages (`ololand-dd`,
`ololand-forensic-qoe`, `cim-generator`) ship no `hooks/`, no `scripts/`, no
generated Cursor hook file and no `#!` files. `ololand-compliance-hooks` is
hooks by design and is not a directory listing until the organization is
Verified; it remains available through this marketplace.

Claude listing fields belong in `claude.extraManifestFields` in each canonical
`plugin.yaml`. Existing icons are 512-pixel square PNG files. Privacy and terms
URLs use the published OloLand policies; support and documentation point to this
repository. Generate manifests rather than editing them directly.

`check-plugin-artifacts.sh` includes the directory regression suite: fixed
OAuth-only MCP declarations, listing metadata/icon requirements, absence of
legacy credential paths, and the allowed-file-type/no-hooks check above. Run
`claude plugin validate plugins/<name>` with a current Claude Code CLI as well.

The directory refuses a version whose skill, command or agent text ranks its
own rules above what the user says later (portal finding "Skill rules outrank
later user requests", which refused `ololand-dd` 1.29.1 at fb7f34f). Write a
workflow step as a default the user can decline, and write a platform limit as
a fact with the place to go instead ("the MCP rail refuses `approve_ic_package`;
direct the user to the in-app approval surface"). The portal names no file;
the regression suite holds the phrasings removed in 1.29.2.

These checks do not constitute a directory safety scan, policy approval, or
live tool testing. After a reviewed change reaches the directory's tracked
branch, use Check for new commits on the existing listing and inspect the
reported commit/version. Preserve existing submissions. Listing metadata may
not replace an icon already stored by the portal.

The remote MCP connector has a separate review and tool-annotation requirement.
Use a populated authorized reviewer account for bounded live tests, record
actual tool outcomes, and complete portal acknowledgments manually. Do not
claim that every tool ran based on schema checks.

The shared Cursor SessionStart output adapter has a pre-existing protocol gap
for Compliance's session banner. When a source hook is removed, the generator
deletes the stale `.cursor-plugin/hooks.json`. Cursor package validation is not
a claim that its hook context was consumed in a live session.
