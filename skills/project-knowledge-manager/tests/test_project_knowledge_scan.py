from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "project_knowledge_scan.py"
SPEC = importlib.util.spec_from_file_location("project_knowledge_scan", SCRIPT_PATH)
assert SPEC and SPEC.loader
SCAN_MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = SCAN_MODULE
SPEC.loader.exec_module(SCAN_MODULE)


class ProjectKnowledgeScanTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.write(
            "package.json",
            json.dumps({
                "scripts": {
                    "build": "vite build",
                    "test": "vitest run",
                    "release": "node scripts/release.js",
                }
            }),
        )
        self.write("README.md", "# Demo\n")
        self.write("AGENTS.md", "# AGENTS\n")
        self.write(".env", "PUBLIC_MODE=demo\nSECRET_TOKEN=do-not-print\n")
        self.write("config/environments.json", '{"mode":"demo"}\n')
        self.write("src/main.ts", "import { apiClient } from './api/client'\n")
        self.write("src/api/client.ts", "export const apiClient = axios.create()\n")
        self.write("src/auth/session.ts", "export function refreshToken() {}\n")
        self.write("src/router/routes.ts", "export const routes = []\n")
        self.write("deploy/Jenkinsfile", "pipeline {}\n")
        self.write("tests/client.test.ts", "test('client', () => {})\n")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def write(self, relative: str, content: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def scan(self) -> dict[str, object]:
        return SCAN_MODULE.scan(
            self.root,
            include_hidden_known=True,
            max_file_bytes=200_000,
            max_files=5_000,
            snippets=True,
        )

    def test_covers_engineering_runtime_and_knowledge_surfaces(self) -> None:
        result = self.scan()

        for area in ("engineering", "build", "deployment", "environment", "testing", "source_entry"):
            self.assertEqual("found", result["coverage"][area]["status"])

    def test_reports_risk_signal_candidates_without_claiming_semantic_truth(self) -> None:
        result = self.scan()

        self.assertIn("src/api/client.ts", result["risk_signals"]["request"])
        self.assertIn("src/auth/session.ts", result["risk_signals"]["authentication"])
        self.assertIn("src/router/routes.ts", result["risk_signals"]["routing"])
        self.assertIn("不能替代风险", SCAN_MODULE.render_text(result))

    def test_default_cli_is_text_and_json_flag_is_machine_readable(self) -> None:
        text_run = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), str(self.root)],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertTrue(text_run.stdout.startswith("项目知识证据地图\n"))

        json_run = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), str(self.root), "--json"],
            check=True,
            capture_output=True,
            text=True,
        )
        payload = json.loads(json_run.stdout)
        self.assertEqual(SCAN_MODULE.SCHEMA_VERSION, payload["schema_version"])
        self.assertIn("coverage_gaps", payload)

    def test_environment_scan_reports_file_and_keys_without_values(self) -> None:
        result = self.scan()

        self.assertIn(".env", result["root_markers"]["environment_files"])
        self.assertEqual(
            ["PUBLIC_MODE", "SECRET_TOKEN"],
            result["root_markers"]["environment_key_index"][".env"],
        )
        rendered = SCAN_MODULE.render_text(result)
        serialized = json.dumps(result, ensure_ascii=False)
        self.assertIn("SECRET_TOKEN", rendered)
        self.assertNotIn("do-not-print", rendered)
        self.assertNotIn("do-not-print", serialized)

    def test_human_summary_reports_package_manager_evidence_values(self) -> None:
        self.write(
            "package.json",
            json.dumps({
                "packageManager": "pnpm@9.12.0",
                "scripts": {"build": "vite build"},
            }),
        )
        self.write(".nvmrc", "18.20.8\n")
        self.write("pnpm-lock.yaml", "lockfileVersion: '9.0'\n")

        result = self.scan()

        package_managers = result["human_summary"]["package_managers"]
        self.assertIn("package.json", package_managers)
        self.assertIn("packageManager:pnpm@9.12.0", package_managers)
        self.assertIn(".nvmrc", package_managers)
        self.assertIn("lockfile:pnpm-lock.yaml", package_managers)
        self.assertNotIn("package_manager_field", package_managers)
        self.assertNotIn("lockfile_names", package_managers)

    def test_uni_modules_deemphasis_signals_distinguish_third_party_and_project_owned(self) -> None:
        self.write(
            "src/uni_modules/mp-html/README.md",
            "# mp-html\n\n"
            "DCloud 插件市场组件，上游示例项目使用 npm install 安装。\n",
        )
        self.write(
            "src/uni_modules/business-panel/README.md",
            "# business-panel\n\n"
            "本项目维护的业务组件。\n",
        )

        result = self.scan()

        self.assertIn(
            "src/uni_modules/mp-html/README.md",
            result["deemphasis_signals"]["third_party_uni_module_doc"],
        )
        self.assertIn(
            "src/uni_modules/business-panel/README.md",
            result["deemphasis_signals"]["project_owned_uni_module"],
        )
        rendered = SCAN_MODULE.render_text(result)
        self.assertIn("疑似第三方 uni_modules 文档", rendered)
        self.assertIn("疑似项目维护 uni_modules 组件", rendered)

    def test_agent_tool_materials_do_not_emit_business_risk_signals(self) -> None:
        self.write(
            ".codex/skills/openspec-propose/SKILL.md",
            "# OpenSpec helper\n\n"
            "Handle auth, route, payment, request and permission workflow prompts.\n",
        )

        result = self.scan()

        agent_paths = {
            item["path"]
            for item in result["knowledge_surfaces"]["agent_infrastructure"]
        }
        self.assertIn(".codex/skills/openspec-propose/SKILL.md", agent_paths)
        self.assertNotIn(
            ".codex/skills/openspec-propose/SKILL.md",
            result["risk_signals"]["authentication"],
        )
        self.assertNotIn(
            ".codex/skills/openspec-propose/SKILL.md",
            result["business_priority_signals"]["payment"]["paths"],
        )


if __name__ == "__main__":
    unittest.main()
