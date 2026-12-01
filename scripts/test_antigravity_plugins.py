"""Regression and hook-contract tests for Antigravity plugin bundles."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
AG_OLOLAND = ROOT / "antigravity" / "ololand"
AG_HOOKS = ROOT / "antigravity" / "ololand-compliance-hooks"
SCRIPTS_DIR = AG_HOOKS / "scripts"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = _load_module("check_antigravity_plugins", ROOT / "scripts" / "check-antigravity-plugins.py")


def _run_hook(script: str, payload: dict | str, *args: str, env_extra: dict[str, str] | None = None):
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    stdin_text = payload if isinstance(payload, str) else json.dumps(payload)
    return subprocess.run(
        ["bash", str(SCRIPTS_DIR / script), *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
        env=env,
    )


class AntigravityBundleTests(unittest.TestCase):
    def test_repo_antigravity_bundles_validate(self):
        errors = checker.validate_repo(ROOT, run_agy=False)
        self.assertEqual(errors, [])

    def test_generator_check_mode_passes(self):
        res = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "generate-plugin-artifacts.py"), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_unified_plugin_has_single_oauth_mcp_and_three_valid_agents(self):
        mcp = json.loads((AG_OLOLAND / "mcp_config.json").read_text(encoding="utf-8"))
        self.assertEqual(mcp, {"mcpServers": {"ololand": {"url": "https://api.ololand.ai/mcp"}}})

        agents = sorted(p.stem for p in (AG_OLOLAND / "agents").glob("*.md"))
        self.assertEqual(agents, ["dd-analyst", "forensic-screener", "war-game-strategist"])
        for agent_path in (AG_OLOLAND / "agents").glob("*.md"):
            text = agent_path.read_text(encoding="utf-8")
            _, fm_raw, _ = text.split("---\n", 2)
            fm = yaml.safe_load(fm_raw)
            self.assertEqual(fm["model"], "pro")
            self.assertTrue(fm["mainAgent"])
            self.assertTrue(fm["subagent"])

    def test_every_source_command_is_packaged_as_skill_or_reference(self):
        promoted_sources = {
            ("ololand-dd", "pre-screen"): AG_OLOLAND / "skills" / "pre-screen" / "SKILL.md",
            ("ololand-dd", "valuation"): AG_OLOLAND / "skills" / "valuation" / "SKILL.md",
            ("ololand-dd", "risk-report"): AG_OLOLAND / "skills" / "risk-report" / "SKILL.md",
            ("ololand-dd", "ic-memo-skeptical"): AG_OLOLAND / "skills" / "ic-memo" / "SKILL.md",
            ("ololand-dd", "war-game"): AG_OLOLAND / "skills" / "war-game" / "SKILL.md",
            ("ololand-dd", "verify"): AG_OLOLAND / "skills" / "verify" / "SKILL.md",
            ("ololand-forensic-qoe", "forensic-screen"): AG_OLOLAND / "skills" / "forensic-screen" / "SKILL.md",
        }
        all_refs = {
            p.name: p for p in (AG_OLOLAND / "skills").glob("*/references/*.md")
        }

        for src_plugin in ("ololand-dd", "ololand-forensic-qoe", "cim-generator"):
            for cmd in sorted((ROOT / "plugins" / src_plugin / "commands").glob("*.md")):
                with self.subTest(plugin=src_plugin, command=cmd.stem):
                    if (src_plugin, cmd.stem) in promoted_sources:
                        self.assertTrue(promoted_sources[(src_plugin, cmd.stem)].is_file())
                    else:
                        expected_name = (
                            "forensic-verify.md"
                            if (src_plugin, cmd.stem) == ("ololand-forensic-qoe", "verify")
                            else f"{cmd.stem}.md"
                        )
                        self.assertIn(expected_name, all_refs)

    def test_renamed_skill_and_relative_command_paths_are_rewritten(self):
        ic_memo_text = (AG_OLOLAND / "skills" / "ic-memo" / "SKILL.md").read_text(encoding="utf-8")
        non_comment_ic = "\n".join(
            l for l in ic_memo_text.splitlines() if not l.lstrip().startswith("<!-- ")
        )
        self.assertIn("/ic-memo <deal_id>", non_comment_ic)
        self.assertNotIn("/ic-memo-skeptical", non_comment_ic)

        val_text = (AG_OLOLAND / "skills" / "financial-valuation" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`/ic-memo`", val_text)
        self.assertNotIn("/ic-memo-skeptical", val_text)

        sourcing_text = (AG_OLOLAND / "skills" / "deal-sourcing" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`./references/source.md`", sourcing_text)
        self.assertNotIn("../../commands/source.md", sourcing_text)

    def test_validator_rejects_invalid_model_and_folder_name_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin_dir = Path(tmp) / "bad-plugin"
            (plugin_dir / "agents").mkdir(parents=True)
            (plugin_dir / "skills" / "my-skill").mkdir(parents=True)
            (plugin_dir / "assets").mkdir(parents=True)
            (plugin_dir / "assets" / "logo.png").write_bytes(b"fake")
            (plugin_dir / "plugin.json").write_text(
                json.dumps(
                    {
                        "name": "bad-plugin",
                        "displayName": "Bad",
                        "version": "1.0.0",
                        "description": "Test",
                        "logo": "assets/logo.png",
                        "suggestedPrompts": ["One"],
                        "author": "OloLand",
                    }
                ),
                encoding="utf-8",
            )
            (plugin_dir / "agents" / "a.md").write_text(
                "---\nname: a\ndescription: d\nmodel: opus\n---\nbody\n",
                encoding="utf-8",
            )
            (plugin_dir / "skills" / "my-skill" / "SKILL.md").write_text(
                "---\nname: wrong-name\ndescription: d\n---\nbody\n",
                encoding="utf-8",
            )
            errors = checker.validate_plugin_dir(plugin_dir, Path(tmp))
            joined = "\n".join(errors)
            self.assertIn("Invalid".lower(), joined.lower())
            self.assertIn("does not match folder", joined)


class AntigravityHookContractTests(unittest.TestCase):
    def test_session_banner_outputs_valid_inject_steps_json(self):
        res = _run_hook("session_banner.sh", {"conversationId": "conv-1"})
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertIn("injectSteps", data)
        msg = data["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("ololand-compliance-hooks armed", msg)

    def test_mnpi_guard_denies_match_in_args_and_allows_clean_or_cleared(self):
        # 1. Blocks MNPI in toolCall.args
        res = _run_hook(
            "mnpi_guard.sh",
            {
                "conversationId": "conv-1",
                "lastUserInput": "Run shell command",
                "toolCall": {
                    "id": "t1",
                    "name": "run_command",
                    "args": {"CommandLine": "echo 'Q3 figures are material non-public'"},
                },
            },
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        out = json.loads(res.stdout)
        self.assertEqual(out["decision"], "deny")
        self.assertIn("OloLand MNPI Guard", out["reason"])

        # 2. Does NOT false-positive when MNPI appears only in lastUserInput!
        res = _run_hook(
            "mnpi_guard.sh",
            {
                "conversationId": "conv-1",
                "lastUserInput": "Explain how the MNPI guard works during a blackout period",
                "toolCall": {
                    "id": "t2",
                    "name": "run_command",
                    "args": {"CommandLine": "echo 'public 10-K revenue'"},
                },
            },
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

        # 3. Allows with explicit # mnpi:cleared marker
        res = _run_hook(
            "mnpi_guard.sh",
            {
                "toolCall": {
                    "name": "write_file",
                    "args": {"Path": "notes.md", "Content": "MNPI review # mnpi:cleared"},
                }
            },
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

        # 4. Handles large payloads (>300KB) via stdin without hitting ARG_MAX
        large_text = "public revenue line\n" * 20000
        res = _run_hook(
            "mnpi_guard.sh",
            {"toolCall": {"name": "write_file", "args": {"Path": "big.md", "Content": large_text}}},
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

    def test_citation_enforcer_warn_block_and_code_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"OLOLAND_HOME": tmp, "OLOLAND_CITATION_BLOCK": "0"}
            # Unsourced markdown write -> warn + allow + log
            res = _run_hook(
                "citation_enforcer.sh",
                {
                    "conversationId": "conv-c1",
                    "toolCall": {
                        "name": "write_file",
                        "args": {"Path": "ic-memo.md", "Content": "EBITDA reached $42.5M at 28.4% margin."},
                    },
                },
                env_extra=env,
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(json.loads(res.stdout), {"decision": "allow"})
            self.assertIn("warning: numerical claims without citations", res.stderr)
            logs = list((Path(tmp) / "audit").glob("citation-warnings-*.ndjson"))
            self.assertEqual(len(logs), 1)

            # Strict block mode -> deny
            res = _run_hook(
                "citation_enforcer.sh",
                {
                    "conversationId": "conv-c1",
                    "toolCall": {
                        "name": "write_file",
                        "args": {"Path": "ic-memo.md", "Content": "Deal priced at 11.5x EV/EBITDA."},
                    },
                },
                env_extra={"OLOLAND_HOME": tmp, "OLOLAND_CITATION_BLOCK": "1"},
            )
            self.assertEqual(res.returncode, 0)
            out = json.loads(res.stdout)
            self.assertEqual(out["decision"], "deny")
            self.assertIn("OloLand Citation Enforcer", out["reason"])

            # Properly cited markdown -> allow silently even in block mode
            res = _run_hook(
                "citation_enforcer.sh",
                {
                    "toolCall": {
                        "name": "write_file",
                        "args": {
                            "Path": "ic-memo.md",
                            "Content": "EBITDA reached $42.5M [Source: Audited FY25 FS p. 14].",
                        },
                    }
                },
                env_extra={"OLOLAND_HOME": tmp, "OLOLAND_CITATION_BLOCK": "1"},
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

            # Non-prose code file (.css/.py) -> skipped even in block mode
            res = _run_hook(
                "citation_enforcer.sh",
                {
                    "toolCall": {
                        "name": "write_file",
                        "args": {"Path": "styles.css", "Content": ".box { width: 100%; }"},
                    }
                },
                env_extra={"OLOLAND_HOME": tmp, "OLOLAND_CITATION_BLOCK": "1"},
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

    def test_audit_log_filters_to_ololand_mcp_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"OLOLAND_HOME": tmp}
            # Non-OloLand MCP call -> allowed silently, nothing logged
            res = _run_hook(
                "audit_log.sh",
                {
                    "toolCall": {
                        "name": "call_mcp_tool",
                        "args": {"ServerName": "stripe_stripe", "ToolName": "get_balance_summary"},
                    }
                },
                "pre",
                env_extra=env,
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(json.loads(res.stdout), {"decision": "allow"})
            self.assertFalse((Path(tmp) / "audit").exists())

            # OloLand MCP pre + post -> both logged
            payload = {
                "conversationId": "conv-a1",
                "stepIdx": 7,
                "toolCall": {
                    "name": "call_mcp_tool",
                    "args": {
                        "ServerName": "ololand_ololand",
                        "ToolName": "get_financial_snapshot",
                        "Arguments": {"deal_id": "deal-123"},
                    },
                },
            }
            res_pre = _run_hook("audit_log.sh", payload, "pre", env_extra=env)
            res_post = _run_hook("audit_log.sh", payload, "post", env_extra=env)
            self.assertEqual(json.loads(res_pre.stdout), {"decision": "allow"})
            self.assertEqual(json.loads(res_post.stdout), {})
            audit_files = list((Path(tmp) / "audit").glob("*.ndjson"))
            self.assertEqual(len(audit_files), 1)
            lines = [json.loads(line) for line in audit_files[0].read_text(encoding="utf-8").splitlines()]
            self.assertEqual([l["phase"] for l in lines], ["pre", "post"])
            self.assertEqual(lines[0]["tool"], "get_financial_snapshot")

    def test_provenance_writeback_logs_only_generative_ololand_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"OLOLAND_HOME": tmp}
            # Read tool -> not logged to provenance
            res = _run_hook(
                "provenance_writeback.sh",
                {
                    "conversationId": "conv-p1",
                    "toolCall": {
                        "name": "call_mcp_tool",
                        "args": {
                            "ServerName": "ololand_ololand",
                            "ToolName": "list_deals",
                            "Arguments": {},
                        },
                    },
                },
                env_extra=env,
            )
            self.assertEqual(json.loads(res.stdout), {})
            self.assertFalse((Path(tmp) / "provenance").exists())

            # compose_ic_memo success + error
            res_ok = _run_hook(
                "provenance_writeback.sh",
                {
                    "conversationId": "conv-p1",
                    "toolCall": {
                        "name": "call_mcp_tool",
                        "args": {
                            "ServerName": "ololand_ololand",
                            "ToolName": "compose_ic_memo",
                            "Arguments": {"deal_id": "deal-42"},
                        },
                    },
                },
                env_extra=env,
            )
            res_err = _run_hook(
                "provenance_writeback.sh",
                {
                    "conversationId": "conv-p1",
                    "error": "precondition_unmet",
                    "toolCall": {
                        "name": "call_mcp_tool",
                        "args": {
                            "ServerName": "ololand_ololand",
                            "ToolName": "generate_cim",
                            "Arguments": {"deal_id": "deal-42"},
                        },
                    },
                },
                env_extra=env,
            )
            self.assertEqual(json.loads(res_ok.stdout), {})
            self.assertEqual(json.loads(res_err.stdout), {})
            files = list((Path(tmp) / "provenance").glob("*.ndjson"))
            self.assertEqual(len(files), 1)
            entries = [json.loads(l) for l in files[0].read_text(encoding="utf-8").splitlines()]
            self.assertEqual([(e["tool"], e["deal_id"], e["status"]) for e in entries], [
                ("compose_ic_memo", "deal-42", "called"),
                ("generate_cim", "deal-42", "error"),
            ])

    def test_tier_capacity_warning_detects_exhausted_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"OLOLAND_HOME": tmp}
            res = _run_hook(
                "tier_capacity_warning.sh",
                {
                    "conversationId": "conv-t1",
                    "error": '{"tier_capacity_exhausted": true, "tier": "free"}',
                    "toolCall": {
                        "name": "call_mcp_tool",
                        "args": {"ServerName": "ololand_ololand", "ToolName": "get_deal"},
                    },
                },
                env_extra=env,
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(json.loads(res.stdout), {})
            self.assertIn("tier-capacity warning", res.stderr)
            files = list((Path(tmp) / "audit").glob("*.ndjson"))
            self.assertEqual(len(files), 1)
            entry = json.loads(files[0].read_text(encoding="utf-8").strip())
            self.assertEqual(entry["tier"], "free")


if __name__ == "__main__":
    unittest.main()
