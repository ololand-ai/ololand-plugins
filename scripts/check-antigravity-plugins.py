#!/usr/bin/env python3
"""Validate Antigravity plugin bundles under antigravity/.

Checks plugin.json against Antigravity's v1 plugin manifest schema, verifies
skills (folder == YAML name, relative reference links resolve), agents (valid
Antigravity model tier), rules/AGENTS.md (no frontmatter, under 24KB),
mcp_config.json (Streamable HTTP HTTPS URL, no literal secrets), and hooks.json
(valid root Antigravity structure and executable scripts).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]

MANIFEST_ALLOWED_FIELDS = {
    "$schema",
    "name",
    "displayName",
    "display_name",
    "description",
    "version",
    "disabled",
    "logo",
    "suggestedPrompts",
    "suggested_prompts",
    "skills",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
}
AUTHOR_ALLOWED_FIELDS = {"name", "email", "url"}
PLUGIN_NAME_RE = re.compile(r"^[a-zA-Z0-9_-]+$")
LOGO_EXTS = {".png", ".svg", ".jpg", ".jpeg", ".webp"}
VALID_AGENT_MODELS = {"inherit", "flash_lite", "flash", "pro"}
FLAT_HOOK_EVENTS = {"SessionStart", "PreInvocation", "PostInvocation", "Stop"}
GROUPED_HOOK_EVENTS = {"PreToolUse", "PostToolUse"}
SECRET_PATTERNS = (
    re.compile(r"olo_agent_sk_[A-Za-z0-9_-]+"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{12,}"),
    re.compile(r"\bsk-[A-Za-z0-9]{16,}"),
)
REF_LINK_RE = re.compile(r"\]\(\./(references/[^)]+)\)")
STALE_CMD_PATH_RE = re.compile(r"(?:\.\./)+commands/[a-z0-9_-]+\.md")
STALE_PROMOTED_RE = re.compile(r"/ic-memo-skeptical(?![a-z0-9-])")
RULES_MAX_BYTES = 24_000


class Findings:
    def __init__(self) -> None:
        self.errors: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)


def rel(path: Path, repo_root: Path) -> str:
    try:
        return path.relative_to(repo_root).as_posix()
    except ValueError:
        return path.as_posix()


def load_json(path: Path, repo_root: Path, findings: Findings) -> Any:
    if not path.is_file():
        findings.error(f"{rel(path, repo_root)}: file does not exist")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        findings.error(f"{rel(path, repo_root)}: invalid JSON ({exc})")
        return None


def parse_frontmatter(
    path: Path, repo_root: Path, findings: Findings
) -> tuple[dict[str, Any] | None, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        findings.error(f"{rel(path, repo_root)}: missing YAML frontmatter")
        return None, text
    parts = text.split("---\n", 2)
    if len(parts) < 3:
        findings.error(f"{rel(path, repo_root)}: unterminated YAML frontmatter")
        return None, text
    try:
        data = yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError as exc:
        findings.error(f"{rel(path, repo_root)}: invalid YAML frontmatter ({exc})")
        return None, parts[2]
    if not isinstance(data, dict):
        findings.error(f"{rel(path, repo_root)}: YAML frontmatter must be a mapping")
        return None, parts[2]
    return data, parts[2]


def check_manifest(
    plugin_root: Path, repo_root: Path, findings: Findings
) -> dict[str, Any] | None:
    manifest_path = plugin_root / "plugin.json"
    manifest = load_json(manifest_path, repo_root, findings)
    if not isinstance(manifest, dict):
        return None

    extra = set(manifest) - MANIFEST_ALLOWED_FIELDS
    if extra:
        findings.error(
            f"{rel(manifest_path, repo_root)}: unsupported fields {sorted(extra)}"
        )

    name = manifest.get("name")
    if not isinstance(name, str) or not PLUGIN_NAME_RE.match(name):
        findings.error(f"{rel(manifest_path, repo_root)}: invalid or missing name")
    elif name != plugin_root.name:
        findings.error(
            f"{rel(manifest_path, repo_root)}: name {name!r} does not match directory {plugin_root.name!r}"
        )

    for required in ("displayName", "version", "description"):
        val = manifest.get(required)
        if not isinstance(val, str) or not val.strip():
            findings.error(
                f"{rel(manifest_path, repo_root)}: {required} must be a non-empty string"
            )

    logo = manifest.get("logo")
    if not isinstance(logo, str) or not logo.strip() or logo.startswith("/"):
        findings.error(
            f"{rel(manifest_path, repo_root)}: logo must be a relative path"
        )
    else:
        logo_path = (plugin_root / logo).resolve()
        if not logo_path.is_relative_to(plugin_root.resolve()) or not logo_path.is_file():
            findings.error(
                f"{rel(manifest_path, repo_root)}: logo {logo!r} does not exist inside plugin"
            )
        elif logo_path.suffix.lower() not in LOGO_EXTS:
            findings.error(
                f"{rel(manifest_path, repo_root)}: unsupported logo extension {logo_path.suffix!r}"
            )

    prompts = manifest.get("suggestedPrompts")
    if not isinstance(prompts, list) or not (1 <= len(prompts) <= 3):
        findings.error(
            f"{rel(manifest_path, repo_root)}: suggestedPrompts must have 1-3 items"
        )
    elif any(not isinstance(p, str) or not p.strip() for p in prompts):
        findings.error(
            f"{rel(manifest_path, repo_root)}: suggestedPrompts items must be non-empty strings"
        )

    author = manifest.get("author")
    if isinstance(author, dict):
        extra_author = set(author) - AUTHOR_ALLOWED_FIELDS
        if extra_author:
            findings.error(
                f"{rel(manifest_path, repo_root)}: unsupported author fields {sorted(extra_author)}"
            )
    elif not isinstance(author, str) or not author.strip():
        findings.error(
            f"{rel(manifest_path, repo_root)}: author must be a string or object"
        )

    repo = manifest.get("repository")
    if repo is not None and not isinstance(repo, str):
        findings.error(
            f"{rel(manifest_path, repo_root)}: repository must be a string URL"
        )

    return manifest


def check_mcp_config(plugin_root: Path, repo_root: Path, findings: Findings) -> None:
    mcp_path = plugin_root / "mcp_config.json"
    if not mcp_path.exists():
        return
    text = mcp_path.read_text(encoding="utf-8")
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            findings.error(
                f"{rel(mcp_path, repo_root)}: looks like a literal secret/token"
            )
    data = load_json(mcp_path, repo_root, findings)
    if not isinstance(data, dict):
        return
    servers = data.get("mcpServers")
    if not isinstance(servers, dict) or not servers:
        findings.error(f"{rel(mcp_path, repo_root)}: mcpServers must be a non-empty object")
        return
    for server_name, cfg in servers.items():
        if not isinstance(cfg, dict):
            findings.error(f"{rel(mcp_path, repo_root)}: server {server_name!r} must be an object")
            continue
        url = cfg.get("url") or cfg.get("serverUrl")
        if not isinstance(url, str) or not url.startswith("https://"):
            findings.error(
                f"{rel(mcp_path, repo_root)}: server {server_name!r} must specify an https:// url"
            )


def check_skills(plugin_root: Path, repo_root: Path, findings: Findings) -> None:
    skills_dir = plugin_root / "skills"
    if not skills_dir.is_dir():
        return
    seen_names: set[str] = set()
    for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            findings.error(f"{rel(skill_dir, repo_root)}: missing SKILL.md")
            continue
        fm, body = parse_frontmatter(skill_md, repo_root, findings)
        if fm is None:
            continue
        name = fm.get("name")
        desc = fm.get("description")
        if not isinstance(name, str) or not name.strip():
            findings.error(f"{rel(skill_md, repo_root)}: missing frontmatter name")
        elif name != skill_dir.name:
            findings.error(
                f"{rel(skill_md, repo_root)}: name {name!r} does not match folder {skill_dir.name!r}"
            )
        elif name in seen_names:
            findings.error(f"{rel(skill_md, repo_root)}: duplicate skill name {name!r}")
        else:
            seen_names.add(name)

        if not isinstance(desc, str) or not desc.strip():
            findings.error(f"{rel(skill_md, repo_root)}: missing frontmatter description")

        body_bytes = len(body.encode("utf-8"))
        if body_bytes > RULES_MAX_BYTES:
            findings.error(
                f"{rel(skill_md, repo_root)}: skill body is {body_bytes} bytes "
                f"(exceeds Antigravity's {RULES_MAX_BYTES}-byte inline limit)"
            )

        for match in REF_LINK_RE.finditer(body):
            ref_rel = match.group(1)
            ref_target = (skill_dir / ref_rel).resolve()
            if not ref_target.is_relative_to(skill_dir.resolve()) or not ref_target.is_file():
                findings.error(
                    f"{rel(skill_md, repo_root)}: broken reference link ./{ref_rel}"
                )

        for md_file in [skill_md, *sorted((skill_dir / "references").glob("*.md"))] if (skill_dir / "references").is_dir() else [skill_md]:
            non_comment = "\n".join(
                line
                for line in md_file.read_text(encoding="utf-8").splitlines()
                if not line.lstrip().startswith("<!-- ")
            )
            if STALE_CMD_PATH_RE.search(non_comment):
                findings.error(
                    f"{rel(md_file, repo_root)}: contains unrewritten relative commands/*.md path"
                )
            if STALE_PROMOTED_RE.search(non_comment):
                findings.error(
                    f"{rel(md_file, repo_root)}: references /ic-memo-skeptical instead of promoted /ic-memo"
                )


def check_agents(plugin_root: Path, repo_root: Path, findings: Findings) -> None:
    agents_dir = plugin_root / "agents"
    if not agents_dir.is_dir():
        return
    for agent_md in sorted(agents_dir.glob("*.md")):
        fm, _ = parse_frontmatter(agent_md, repo_root, findings)
        if fm is None:
            continue
        for req in ("name", "description"):
            if not isinstance(fm.get(req), str) or not fm[req].strip():
                findings.error(f"{rel(agent_md, repo_root)}: missing frontmatter {req}")
        model = fm.get("model")
        if model is not None and model not in VALID_AGENT_MODELS:
            findings.error(
                f"{rel(agent_md, repo_root)}: invalid Antigravity model tier {model!r} "
                f"(expected one of {sorted(VALID_AGENT_MODELS)})"
            )


def check_rules(plugin_root: Path, repo_root: Path, findings: Findings) -> None:
    rules_dir = plugin_root / "rules"
    if not rules_dir.is_dir():
        return
    agents_md = rules_dir / "AGENTS.md"
    if agents_md.is_file():
        raw = agents_md.read_bytes()
        if len(raw) > RULES_MAX_BYTES:
            findings.error(
                f"{rel(agents_md, repo_root)}: exceeds {RULES_MAX_BYTES}-byte limit ({len(raw)} bytes)"
            )
        if raw.startswith(b"---\n"):
            findings.error(
                f"{rel(agents_md, repo_root)}: AGENTS.md must not include YAML frontmatter"
            )


def check_hooks(plugin_root: Path, repo_root: Path, findings: Findings) -> None:
    if (plugin_root / "hooks" / "hooks.json").exists():
        findings.error(
            f"{rel(plugin_root / 'hooks' / 'hooks.json', repo_root)}: "
            "native Antigravity plugins must place hooks.json at plugin root"
        )
    hooks_path = plugin_root / "hooks.json"
    if not hooks_path.exists():
        return
    data = load_json(hooks_path, repo_root, findings)
    if not isinstance(data, dict) or not data:
        findings.error(f"{rel(hooks_path, repo_root)}: hooks.json must be a non-empty object")
        return

    for hook_name, spec in data.items():
        if not isinstance(spec, dict):
            findings.error(f"{rel(hooks_path, repo_root)}: hook {hook_name!r} must be an object")
            continue
        for event, entries in spec.items():
            if event == "enabled":
                continue
            if event in FLAT_HOOK_EVENTS:
                if not isinstance(entries, list):
                    findings.error(f"{rel(hooks_path, repo_root)}: {hook_name}.{event} must be a list")
                    continue
                for handler in entries:
                    _check_hook_handler(plugin_root, repo_root, hooks_path, handler, findings)
            elif event in GROUPED_HOOK_EVENTS:
                if not isinstance(entries, list):
                    findings.error(f"{rel(hooks_path, repo_root)}: {hook_name}.{event} must be a list")
                    continue
                for group in entries:
                    if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                        findings.error(
                            f"{rel(hooks_path, repo_root)}: {hook_name}.{event} entries must have matcher + hooks list"
                        )
                        continue
                    for handler in group["hooks"]:
                        _check_hook_handler(plugin_root, repo_root, hooks_path, handler, findings)
            else:
                findings.error(
                    f"{rel(hooks_path, repo_root)}: unsupported hook event {event!r}"
                )


def _check_hook_handler(
    plugin_root: Path,
    repo_root: Path,
    hooks_path: Path,
    handler: Any,
    findings: Findings,
) -> None:
    if not isinstance(handler, dict):
        findings.error(f"{rel(hooks_path, repo_root)}: hook handler must be an object")
        return
    cmd = handler.get("command")
    if not isinstance(cmd, str) or not cmd.strip():
        findings.error(f"{rel(hooks_path, repo_root)}: hook handler missing command")
        return
    for match in re.finditer(r"\./(scripts/[A-Za-z0-9_.-]+)", cmd):
        script_path = (plugin_root / match.group(1)).resolve()
        if not script_path.is_relative_to(plugin_root.resolve()) or not script_path.is_file():
            findings.error(
                f"{rel(hooks_path, repo_root)}: missing hook script {match.group(1)!r}"
            )
        elif not os.access(script_path, os.X_OK):
            findings.error(
                f"{rel(script_path, repo_root)}: hook script is not executable (chmod +x required)"
            )


def check_no_claude_leftovers(
    plugin_root: Path, repo_root: Path, findings: Findings
) -> None:
    for disallowed in (".mcp.json", "commands"):
        if (plugin_root / disallowed).exists():
            findings.error(
                f"{rel(plugin_root / disallowed, repo_root)}: "
                "Claude-only artifact should not exist inside an Antigravity plugin"
            )


def validate_plugin_dir(plugin_root: Path, repo_root: Path) -> list[str]:
    findings = Findings()
    check_manifest(plugin_root, repo_root, findings)
    check_mcp_config(plugin_root, repo_root, findings)
    check_skills(plugin_root, repo_root, findings)
    check_agents(plugin_root, repo_root, findings)
    check_rules(plugin_root, repo_root, findings)
    check_hooks(plugin_root, repo_root, findings)
    check_no_claude_leftovers(plugin_root, repo_root, findings)
    return findings.errors


def validate_repo(repo_root: Path, run_agy: bool = False) -> list[str]:
    ag_dir = repo_root / "antigravity"
    if not ag_dir.is_dir():
        return ["antigravity/ directory does not exist"]

    errors: list[str] = []
    expected_plugins = ("ololand", "ololand-compliance-hooks")
    for name in expected_plugins:
        pdir = ag_dir / name
        if not pdir.is_dir():
            errors.append(f"antigravity/{name}: missing plugin directory")
            continue
        errors.extend(validate_plugin_dir(pdir, repo_root))

    # Version lockstep against canonical plugin.yaml sources.
    version_pairs = (
        ("ololand", "ololand-dd"),
        ("ololand-compliance-hooks", "ololand-compliance-hooks"),
    )
    for ag_name, src_name in version_pairs:
        ag_manifest_path = ag_dir / ag_name / "plugin.json"
        src_yaml_path = repo_root / "plugins" / src_name / "plugin.yaml"
        if ag_manifest_path.is_file() and src_yaml_path.is_file():
            ag_ver = str(json.loads(ag_manifest_path.read_text(encoding="utf-8")).get("version", ""))
            src_ver = str((yaml.safe_load(src_yaml_path.read_text(encoding="utf-8")) or {}).get("version", ""))
            if ag_ver != src_ver:
                errors.append(
                    f"antigravity/{ag_name}/plugin.json: version {ag_ver!r} "
                    f"does not match plugins/{src_name}/plugin.yaml {src_ver!r}"
                )

    if run_agy:
        agy_bin = shutil.which("agy")
        if agy_bin:
            for name in expected_plugins:
                pdir = ag_dir / name
                res = subprocess.run(
                    [agy_bin, "plugin", "validate", str(pdir), "--strict", "--json"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if res.returncode != 0:
                    errors.append(
                        f"agy plugin validate --strict failed for antigravity/{name}:\n"
                        f"{res.stdout}\n{res.stderr}".strip()
                    )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument(
        "--agy-validate",
        action="store_true",
        help="Also run `agy plugin validate --strict` if `agy` is installed on PATH",
    )
    args = parser.parse_args()
    errors = validate_repo(args.root.resolve(), run_agy=args.agy_validate)
    if errors:
        print("Antigravity plugin validation failed:", file=sys.stderr)
        for err in errors:
            print(f"  {err}", file=sys.stderr)
        return 1
    print("ok: Antigravity plugin bundles (ololand, ololand-compliance-hooks) are valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
