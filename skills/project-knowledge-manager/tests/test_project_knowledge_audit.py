from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "project_knowledge_audit.py"
SPEC = importlib.util.spec_from_file_location("project_knowledge_audit", SCRIPT_PATH)
assert SPEC and SPEC.loader
AUDIT_MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = AUDIT_MODULE
SPEC.loader.exec_module(AUDIT_MODULE)


class ProjectKnowledgeAuditTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.write("README.md", "# Demo\n")
        self.write("AGENTS.md", "# AGENTS\n")
        self.write("CLAUDE.md", "@AGENTS.md\n")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def write(self, relative: str, content: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def issues(self) -> list[str]:
        return [finding.issue for finding in AUDIT_MODULE.audit(self.root)]

    def recommendations_by_issue(self) -> dict[str, str]:
        return {finding.issue: finding.recommendation for finding in AUDIT_MODULE.audit(self.root)}

    def route_gate_hint_ids(self) -> list[str]:
        return [
            hint["id"]
            for hint in AUDIT_MODULE.build_route_gate_hints(AUDIT_MODULE.audit(self.root))
        ]

    def test_single_doc_directly_linked_from_root_passes(self) -> None:
        self.write("README.md", "# Demo\n\n[Architecture](docs/architecture.md)\n")
        self.write("docs/architecture.md", "# Architecture\n")

        self.assertNotIn(
            "Long-term docs are not reachable from README.md or AGENTS.md.",
            self.issues(),
        )

    def test_multiple_docs_reachable_through_docs_readme_pass(self) -> None:
        self.write("README.md", "# Demo\n\n[Docs](docs/)\n")
        self.write("docs/README.md", "# Docs\n\n[A](a.md)\n\n[B](b.md)\n")
        self.write("docs/a.md", "# A\n")
        self.write("docs/b.md", "# B\n")

        self.assertNotIn(
            "Long-term docs are not reachable from README.md or AGENTS.md.",
            self.issues(),
        )

    def test_unreachable_doc_is_reported(self) -> None:
        self.write("docs/orphan.md", "# Orphan\n")

        self.assertIn(
            "Long-term docs are not reachable from README.md or AGENTS.md.",
            self.issues(),
        )

    def test_broken_relative_link_is_reported(self) -> None:
        self.write("README.md", "# Demo\n\n[Missing](docs/missing.md)\n")

        self.assertIn("Project Markdown contains unresolved relative links.", self.issues())

    def test_existing_directory_link_without_readme_is_not_broken(self) -> None:
        (self.root / "openspec/specs").mkdir(parents=True, exist_ok=True)
        self.write("README.md", "# Demo\n\n[Specs](openspec/specs/)\n")

        self.assertNotIn("Project Markdown contains unresolved relative links.", self.issues())

    def test_duplicate_common_commands_are_reported(self) -> None:
        commands = "pnpm build\npnpm test\n"
        self.write("README.md", f"# Demo\n\n{commands}")
        self.write("AGENTS.md", f"# AGENTS\n\n{commands}")

        self.assertIn("AGENTS.md appears to duplicate README command details.", self.issues())

    def test_module_readme_does_not_require_root_index(self) -> None:
        self.write("src/service/README.md", "# Service\n\nCross-file maintenance notes.\n")

        issues = self.issues()
        self.assertNotIn(
            "Long-term docs are not reachable from README.md or AGENTS.md.",
            issues,
        )
        self.assertNotIn("Module README is not linked from a root entry.", issues)

    def test_missing_claude_adapter_is_reported(self) -> None:
        (self.root / "CLAUDE.md").unlink()

        self.assertIn("Missing Claude Code adapter.", self.issues())

    def test_single_line_claude_adapter_passes(self) -> None:
        issues = self.issues()

        self.assertNotIn("CLAUDE.md does not thinly reference AGENTS.md first.", issues)
        self.assertNotIn("CLAUDE.md may be maintaining a second rule set.", issues)

    def test_existing_thin_claude_specific_adaptation_passes(self) -> None:
        self.write(
            "CLAUDE.md",
            "@AGENTS.md\n\n# Claude Code\n\nUse the repository-local MCP configuration.\n",
        )

        issues = self.issues()
        self.assertNotIn("CLAUDE.md does not thinly reference AGENTS.md first.", issues)
        self.assertNotIn("CLAUDE.md may be maintaining a second rule set.", issues)

    def test_bloated_root_readme_cookbook_is_reported(self) -> None:
        sections = []
        for index in range(90):
            sections.append(
                f"## BaseForm 示例 {index}\n\n"
                "```ts\n"
                "const form = [{ label: '名称', prop: 'name', comp: 'input' }];\n"
                "```\n"
            )
        self.write("README.md", "# Demo\n\n项目入口。\n\n" + "\n".join(sections))

        self.assertIn(
            "Root README may be carrying module cookbook or implementation detail.",
            self.issues(),
        )

    def test_template_residue_in_existing_knowledge_is_reported(self) -> None:
        self.write(
            "README.md",
            "# admin-template\n\n"
            "TODO: replace this default template project name.\n\n"
            "pnpm dev\n",
        )

        self.assertIn(
            "Existing knowledge may contain template residue or stale content.",
            self.issues(),
        )

    def test_frontend_scaffold_readme_is_reported(self) -> None:
        self.write(
            "README.md",
            "# Vue 3 + TypeScript + Vite\n\n"
            "This template should help get you started developing with Vue 3 and TypeScript in Vite.\n"
            "## Recommended IDE Setup\n\n"
            "Use Volar's Take Over mode.\n",
        )

        self.assertIn(
            "README.md appears to retain frontend scaffold template content.",
            self.issues(),
        )
        self.assertIn("entry_layer_untrusted", self.route_gate_hint_ids())

    def test_frontend_stack_line_does_not_count_as_scaffold_readme(self) -> None:
        self.write(
            "README.md",
            "# Demo\n\n"
            "## 技术栈\n\n"
            "- Vue 3 + TypeScript + Vite。\n",
        )

        self.assertNotIn(
            "README.md appears to retain frontend scaffold template content.",
            self.issues(),
        )

    def test_stale_existing_doc_update_marker_is_reported(self) -> None:
        self.write(
            "docs/request.md",
            "# Request\n\n"
            "最后更新：2021-04-01\n\n"
            "所有请求统一经过 src/request/client.ts。\n",
        )
        self.write("README.md", "# Demo\n\n[Request](docs/request.md)\n")

        self.assertIn(
            "Existing knowledge may contain template residue or stale content.",
            self.issues(),
        )

    def test_recent_existing_doc_update_marker_passes(self) -> None:
        self.write(
            "docs/request.md",
            "# Request\n\n"
            "最后更新：2999-04-01\n\n"
            "请求入口见源码。\n",
        )
        self.write("README.md", "# Demo\n\n[Request](docs/request.md)\n")

        self.assertNotIn(
            "Existing knowledge may contain template residue or stale content.",
            self.issues(),
        )

    def test_readme_exact_node_patch_with_nvmrc_is_reported(self) -> None:
        self.write(".nvmrc", "18\n")
        self.write("README.md", "# Demo\n\n## 环境\n\n- Node：18.20.8\n")

        self.assertIn(
            "README.md may be maintaining exact Node patch versions.",
            self.issues(),
        )

    def test_readme_node_major_mismatch_with_nvmrc_is_reported(self) -> None:
        self.write(".nvmrc", "18\n")
        self.write("README.md", "# Demo\n\n## 环境\n\n- Node：16\n")

        self.assertIn(
            "README.md Node major may not match .nvmrc.",
            self.issues(),
        )

    def test_readme_pnpm_with_only_package_lock_is_reported(self) -> None:
        self.write("README.md", "# Demo\n\n## 环境\n\npnpm install\n")
        self.write("package-lock.json", "{}\n")
        self.write("package.json", '{"scripts":{"dev":"npm run dev"}}\n')

        self.assertIn(
            "README.md mentions pnpm without matching pnpm evidence.",
            self.issues(),
        )

    def test_readme_pnpm_with_package_manager_pnpm_passes(self) -> None:
        self.write("README.md", "# Demo\n\n## 环境\n\npnpm install\n")
        self.write("package.json", '{"packageManager":"pnpm@8.15.9"}\n')

        self.assertNotIn(
            "README.md mentions pnpm without matching pnpm evidence.",
            self.issues(),
        )

    def test_multiple_javascript_lockfiles_are_reported(self) -> None:
        self.write("package-lock.json", "{}\n")
        self.write("pnpm-lock.yaml", "lockfileVersion: '6.0'\n")

        self.assertIn("Multiple JavaScript lock files found.", self.issues())

    def test_markdown_references_missing_package_script(self) -> None:
        self.write("package.json", '{"scripts":{"build":"vite build","test":"vitest"}}\n')
        self.write("README.md", "# Demo\n\n```bash\npnpm build\npnpm chs2test\nnpm run release\n```\n")

        self.assertIn(
            "Markdown references package scripts that do not exist.",
            self.issues(),
        )
        self.assertIn("source_of_truth_conflict", self.route_gate_hint_ids())

    def test_pnpm_version_text_is_not_treated_as_package_script(self) -> None:
        self.write("package.json", '{"scripts":{"build":"vite build"}}\n')
        self.write("README.md", "# Demo\n\n- 包管理器：pnpm 8.15.9\n- 包管理器：pnpm 10.x\n")

        self.assertNotIn(
            "Markdown references package scripts that do not exist.",
            self.issues(),
        )

    def test_third_party_uni_modules_readme_is_deemphasized_for_script_refs(self) -> None:
        self.write("package.json", '{"scripts":{"build":"vite build"}}\n')
        self.write(
            "src/uni_modules/mp-html/README.md",
            "# mp-html\n\n"
            "DCloud 插件市场组件，上游示例项目可运行：\n\n"
            "```bash\n"
            "pnpm build:uni-app\n"
            "```\n",
        )

        findings = AUDIT_MODULE.audit(self.root)
        self.assertNotIn(
            "Markdown references package scripts that do not exist.",
            [finding.issue for finding in findings],
        )
        self.assertIn(
            "src/uni_modules/mp-html/README.md: probable third-party uni_modules document",
            AUDIT_MODULE.deemphasized_markdown(self.root),
        )

    def test_project_owned_uni_modules_readme_is_still_audited(self) -> None:
        self.write("package.json", '{"scripts":{"build":"vite build"}}\n')
        self.write(
            "src/uni_modules/business-panel/README.md",
            "# business-panel\n\n"
            "本项目维护的业务组件，修改后需要运行：\n\n"
            "```bash\n"
            "pnpm verify:business-panel\n"
            "```\n",
        )

        self.assertIn(
            "Markdown references package scripts that do not exist.",
            self.issues(),
        )

    def test_module_readme_copied_from_another_component_is_reported(self) -> None:
        self.write(
            "src/common/components/GcAgeInput/README.md",
            "# GcSearchCard\n\n"
            "```tsx\n"
            "import { GcSearchCard } from '../GcSearchCard';\n"
            "<GcSearchCard />\n"
            "```\n",
        )

        self.assertIn(
            "Module README may be copied from another component.",
            self.issues(),
        )
        self.assertIn("entry_layer_untrusted", self.route_gate_hint_ids())

    def test_design_doc_stale_content_is_report_and_handoff(self) -> None:
        self.write("DESIGN.md", "# Design\n\n最后更新：2021-04-01\n")

        recommendations = self.recommendations_by_issue()
        self.assertIn("Protected lifecycle materials may contain stale or template content.", recommendations)
        self.assertIn("hand it off", recommendations["Protected lifecycle materials may contain stale or template content."])
        self.assertIn("Do not treat this audit finding as default authorization", recommendations["Protected lifecycle materials may contain stale or template content."])

    def test_openspec_duplicate_recommendation_is_handoff(self) -> None:
        self.write("README.md", "# Demo\n\n[Spec](docs/spec.md)\n")
        self.write("docs/spec.md", "# Spec\n\n验收标准：必须通过。\n")
        self.write("openspec/README.md", "# OpenSpec\n")

        recommendations = self.recommendations_by_issue()
        self.assertIn("docs may duplicate behavior/specification content while openspec exists.", recommendations)
        self.assertIn("hand it off", recommendations["docs may duplicate behavior/specification content while openspec exists."])
        self.assertIn("active specification system", recommendations["docs may duplicate behavior/specification content while openspec exists."])

    def test_agents_lifecycle_inventory_recommendation_is_handoff(self) -> None:
        self.write(
            ".agents/skills/routes/SKILL.md",
            "# UI Rules\n\n"
            "- `Button`\n"
            "- `Input`\n"
            "- `Modal`\n"
            "- `Table`\n"
            "- `Form`\n"
            "- `Select`\n",
        )

        recommendations = self.recommendations_by_issue()
        self.assertIn("Protected lifecycle inventories may lack maintenance closure.", recommendations)
        self.assertIn("hand it off", recommendations["Protected lifecycle inventories may lack maintenance closure."])

    def test_protected_lifecycle_findings_emit_route_gate_hint(self) -> None:
        self.write("DESIGN.md", "# Design\n\n最后更新：2021-04-01\n")

        self.assertIn("protected_lifecycle_drift_cluster", self.route_gate_hint_ids())

    def test_source_truth_conflicts_emit_route_gate_hint(self) -> None:
        commands = "pnpm build\npnpm test\n"
        self.write("README.md", f"# Demo\n\n{commands}")
        self.write("AGENTS.md", f"# AGENTS\n\n{commands}")

        self.assertIn("source_of_truth_conflict", self.route_gate_hint_ids())

    def test_entry_layer_untrusted_emit_route_gate_hint(self) -> None:
        self.write(
            "README.md",
            "# admin-template\n\nTODO: replace this default template project name.\n",
        )

        self.assertIn("entry_layer_untrusted", self.route_gate_hint_ids())


if __name__ == "__main__":
    unittest.main()
