#!/usr/bin/env python3
"""Collect a neutral evidence map for project knowledge work.

This script is intentionally read-only and does not decide project risks,
primary truth, core modules, or recommended writes. Those decisions belong to
the agent using the evidence map together with PKM governance rules.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "project-knowledge-scan/v1"

SKIPPED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "vendor",
    "dist",
    "build",
    "coverage",
    ".next",
    ".nuxt",
    ".turbo",
    ".cache",
    ".pytest_cache",
    ".mypy_cache",
    "__pycache__",
    ".venv",
    "venv",
    "target",
    ".gradle",
}

KNOWN_HIDDEN_DIRS = {
    ".agents",
    ".claude",
    ".codex",
    ".cursor",
    ".windsurf",
    ".github",
    ".gitlab",
}
AGENT_TOOL_DIRS = {".agents", ".claude", ".codex", ".cursor", ".windsurf"}

BINARY_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".svgz",
    ".mp4",
    ".mov",
    ".avi",
    ".mp3",
    ".wav",
    ".ttf",
    ".otf",
    ".woff",
    ".woff2",
    ".zip",
    ".tar",
    ".gz",
    ".tgz",
    ".rar",
    ".7z",
    ".pdf",
    ".pyc",
    ".class",
    ".jar",
}

TEXT_EXTENSIONS = {
    ".md",
    ".mdx",
    ".txt",
    ".json",
    ".jsonc",
    ".yaml",
    ".yml",
    ".toml",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".vue",
    ".py",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".swift",
    ".rb",
    ".php",
    ".sh",
    ".zsh",
    ".bash",
}

SENSITIVE_NAME = re.compile(r"(^\.env($|\.)|\.pem$|\.key$|id_rsa|id_dsa|id_ed25519)", re.I)
MARKDOWN_LINK = re.compile(r"!?\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
COMMAND_LINE = re.compile(r"^\s*(npm|pnpm|yarn|bun|npx|cargo|go|python|pytest|make)\b")
ENV_KEY_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")
VENDORED_DOC_HINT = re.compile(
    r"(插件市场|DCloud|uni-app\s*插件|示例项目|demo\s+project|"
    r"npm\s+install|yarn\s+add|pnpm\s+add|npm\s+run\s+build|pnpm\s+build:uni-app|"
    r"license|changelog|github\.com|gitee\.com|上游|forked\s+from)",
    re.I,
)
PROJECT_OWNED_DOC_HINT = re.compile(
    r"(本项目|当前项目|项目维护|业务组件|业务模块|维护说明|更新触发|验证方式|甘草|gancao)",
    re.I,
)

SOURCE_ENTRY = re.compile(
    r"(^|/)(src/)?(main|index|app|bootstrap)\.(js|jsx|ts|tsx|vue|py|go|rs|java|kt|swift|rb|php)$"
)

RISK_SIGNAL_RULES = {
    "request": re.compile(r"\b(axios|fetch|request|httpclient|api[_/-]?client)\b", re.I),
    "authentication": re.compile(r"\b(auth|oauth|token|session|login|sso)\b", re.I),
    "routing": re.compile(r"\b(router|route|routing|navigation|redirect)\b", re.I),
    "permission": re.compile(r"\b(permission|authorize|authorization|role|acl|access[_-]?control)\b", re.I),
    "state": re.compile(r"\b(vuex|pinia|redux|store|state[_ -]?machine)\b", re.I),
    "external_integration": re.compile(
        r"\b(bridge|payment|webhook|callback|kafka|rabbitmq|mqtt|external|third[_ -]?party)\b",
        re.I,
    ),
    "recovery": re.compile(r"\b(retry|fallback|rollback|recover|recovery|backoff|circuit[_ -]?breaker)\b", re.I),
}

BUSINESS_PRIORITY_SURFACE_RULES = {
    "prescription_medical_insurance": re.compile(
        r"\b(prescription|recipe|medical|medicare|insurance|doctor[_ -]?order)\b|"
        r"(处方|医嘱|医保|医疗|就诊|chs)",
        re.I,
    ),
    "order_billing_refund": re.compile(
        r"\b(order|charge|billing|refund|settlement|invoice)\b|"
        r"(订单|收费|退款|结算|发票)",
        re.I,
    ),
    "payment": re.compile(
        r"\b(pay|payment|wallet|barcodepay|paycode)\b|"
        r"(支付|钱包|收银|付款|微信支付|支付宝)",
        re.I,
    ),
    "permission_login_routing": re.compile(
        r"\b(auth|permission|role|router|route|guard|ticket|login|sso)\b|"
        r"(权限|登录|路由|角色|鉴权)",
        re.I,
    ),
    "public_infrastructure": re.compile(
        r"\b(service/http|getenv|domain|logger|print|cache|workflow|request|axios|fetch)\b|"
        r"(公共|基建|请求|环境|灰度|日志|打印|缓存|发布)",
        re.I,
    ),
    "project_component_library": re.compile(
        r"\b(base-element|components?|ui[-_ ]?kit|common[-_ ]?components?)\b|"
        r"(组件库|通用组件|业务组件)",
        re.I,
    ),
}

BUSINESS_PRIORITY_LABELS = {
    "prescription_medical_insurance": "处方 / 医嘱 / 医保",
    "order_billing_refund": "订单 / 收费 / 退款",
    "payment": "支付",
    "permission_login_routing": "权限 / 登录 / 路由",
    "public_infrastructure": "公共基建",
    "project_component_library": "项目组件库",
}

KNOWLEDGE_AREA_LABELS = {
    "engineering": "工程与依赖配置",
    "build": "构建入口",
    "deployment": "部署与发布",
    "environment": "环境与运行配置",
    "testing": "测试与验证",
    "docs_specs": "文档与规格",
    "agent_infrastructure": "本地 Agent 基建",
    "source_entry": "源码入口",
}


def relpath(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def add_evidence(items: list[dict[str, Any]], category: str, evidence_type: str, path: str, *,
                 line: int | None = None, value: str | None = None,
                 source: str = "scan", confidence: str = "deterministic") -> None:
    item: dict[str, Any] = {
        "id": f"evidence-{len(items) + 1:04d}",
        "category": category,
        "evidence_type": evidence_type,
        "path": path,
        "source": source,
        "confidence": confidence,
    }
    if line is not None:
        item["line"] = line
    if value is not None:
        item["value"] = value
    items.append(item)


def should_skip_dir(name: str, include_hidden_known: bool) -> tuple[bool, str | None]:
    if name in SKIPPED_DIRS:
        return True, "skipped_directory"
    if name.startswith(".") and name not in KNOWN_HIDDEN_DIRS:
        return True, "hidden_directory"
    if name in KNOWN_HIDDEN_DIRS and not include_hidden_known:
        return True, "hidden_known_directory"
    return False, None


def should_skip_file(path: Path) -> tuple[bool, str | None]:
    name = path.name
    if name == ".DS_Store":
        return True, "system_file"
    if SENSITIVE_NAME.search(name):
        return True, "sensitive_file"
    if path.suffix.lower() in BINARY_EXTENSIONS:
        return True, "binary_or_archive"
    return False, None


def is_text_candidate(path: Path) -> bool:
    return path.suffix.lower() in TEXT_EXTENSIONS or path.name in {
        "README",
        "AGENTS",
        "CLAUDE",
        "Dockerfile",
        "Jenkinsfile",
        "Makefile",
        "package.json",
        "pyproject.toml",
        "requirements.txt",
        "go.mod",
        "Cargo.toml",
        "pom.xml",
        "build.gradle",
        "settings.gradle",
        "pnpm-lock.yaml",
        "yarn.lock",
        "package-lock.json",
    }


def read_limited(path: Path, max_file_bytes: int) -> tuple[str, bool]:
    data = path.read_bytes()
    truncated = len(data) > max_file_bytes
    if truncated:
        data = data[:max_file_bytes]
    return data.decode("utf-8", errors="replace"), truncated


def read_env_key_names(path: Path, max_file_bytes: int) -> tuple[list[str], bool]:
    data = path.read_bytes()
    truncated = len(data) > max_file_bytes
    if truncated:
        data = data[:max_file_bytes]

    keys: list[str] = []
    seen: set[str] = set()
    for line in data.decode("utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = ENV_KEY_LINE.match(stripped)
        if match and match.group(1) not in seen:
            key = match.group(1)
            keys.append(key)
            seen.add(key)
    return keys, truncated


def collect_environment_metadata(
    root: Path, max_file_bytes: int
) -> tuple[list[str], dict[str, list[str]], list[dict[str, str]]]:
    files: list[str] = []
    key_index: dict[str, list[str]] = {}
    warnings: list[dict[str, str]] = []

    for path in sorted(root.glob(".env*")):
        if not path.is_file():
            continue
        name = path.name
        files.append(name)
        try:
            keys, truncated = read_env_key_names(path, max_file_bytes)
        except OSError as exc:
            warnings.append({"path": name, "kind": "env_key_scan_error", "detail": str(exc)})
            continue
        key_index[name] = keys
        if truncated:
            warnings.append({"path": name, "kind": "env_key_scan_truncated"})

    return files, key_index, warnings


def collect_paths(root: Path, include_hidden_known: bool, max_files: int) -> tuple[list[Path], list[dict[str, Any]], dict[str, int]]:
    files: list[Path] = []
    exclusions: list[dict[str, Any]] = []
    summary = {
        "files_seen": 0,
        "files_scanned": 0,
        "dirs_skipped": 0,
        "files_skipped": 0,
        "truncated_files": 0,
    }

    for current, dirnames, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)

        kept_dirs = []
        for dirname in dirnames:
            dir_path = current_path / dirname
            rel = relpath(dir_path, root)
            if dir_path.is_symlink():
                exclusions.append({"path": rel, "kind": "symlink_directory"})
                summary["dirs_skipped"] += 1
                continue
            skip, reason = should_skip_dir(dirname, include_hidden_known)
            if skip:
                exclusions.append({"path": rel, "kind": reason})
                summary["dirs_skipped"] += 1
                continue
            kept_dirs.append(dirname)
        dirnames[:] = kept_dirs

        for filename in filenames:
            path = current_path / filename
            rel = relpath(path, root)
            summary["files_seen"] += 1
            if path.is_symlink():
                exclusions.append({"path": rel, "kind": "symlink_file"})
                summary["files_skipped"] += 1
                continue
            skip, reason = should_skip_file(path)
            if skip:
                exclusions.append({"path": rel, "kind": reason})
                summary["files_skipped"] += 1
                continue
            if not is_text_candidate(path):
                exclusions.append({"path": rel, "kind": "non_text_candidate"})
                summary["files_skipped"] += 1
                continue
            if len(files) >= max_files:
                exclusions.append({"path": rel, "kind": "max_files_reached"})
                summary["files_skipped"] += 1
                continue
            files.append(path)

    return files, exclusions, summary


def add_surface(surfaces: dict[str, list[dict[str, Any]]], group: str, path: str, **extra: Any) -> None:
    item = {"path": path}
    item.update(extra)
    surfaces.setdefault(group, []).append(item)


def add_unique_surface(
    surfaces: dict[str, list[dict[str, Any]]], group: str, path: str, **extra: Any
) -> None:
    candidate = {"path": path, **extra}
    items = surfaces.setdefault(group, [])
    if candidate not in items:
        items.append(candidate)


def classify_knowledge_areas(path: Path, root: Path) -> set[str]:
    rel = relpath(path, root)
    lower = rel.lower()
    name = path.name.lower()
    parts = {part.lower() for part in path.relative_to(root).parts}
    is_agent_tool = bool(parts & AGENT_TOOL_DIRS)
    areas: set[str] = set()

    if name in {
        "package.json", "pyproject.toml", "requirements.txt", "go.mod", "cargo.toml",
        "pom.xml", "build.gradle", "settings.gradle", "makefile", "tsconfig.json",
    } or name.endswith((".config.js", ".config.ts", ".config.mjs", ".config.cjs")):
        areas.add("engineering")
    if name in {
        "vite.config.js", "vite.config.ts", "webpack.config.js", "rollup.config.js",
        "gulpfile.js", "makefile", "dockerfile",
    } or "build" in parts:
        areas.add("build")
    if name in {"jenkinsfile", "dockerfile", "docker-compose.yml", "docker-compose.yaml"} \
            or {"deploy", "deployment", "release", "workflows"} & parts \
            or lower.startswith((".github/workflows/", ".gitlab/")):
        areas.add("deployment")
    if {"config", "configs", "configuration", "settings", "environments"} & parts \
            or name.startswith("application.") \
            or name in {"application.yml", "application.yaml", "application.properties"}:
        areas.add("environment")
    if {"test", "tests", "__tests__", "spec", "specs", "e2e"} & parts \
            or re.search(r"(^|[._-])(test|spec)\.", name) \
            or name.startswith(("jest.config", "vitest.config", "pytest.ini")):
        areas.add("testing")
    if parts & {"docs", "openspec", "lite-spec", "litespec", "plan", "plans"} \
            or (path.suffix.lower() in {".md", ".mdx"} and not is_agent_tool):
        areas.add("docs_specs")
    if is_agent_tool:
        areas.add("agent_infrastructure")
    if SOURCE_ENTRY.search(lower) or name in {"manage.py", "main.go", "main.rs"}:
        areas.add("source_entry")

    return areas


def build_coverage(
    surfaces: dict[str, list[dict[str, Any]]], root_markers: dict[str, Any]
) -> tuple[dict[str, dict[str, Any]], list[dict[str, str]]]:
    coverage: dict[str, dict[str, Any]] = {}
    gaps: list[dict[str, str]] = []
    for area, label in KNOWLEDGE_AREA_LABELS.items():
        paths = sample_paths(surfaces.get(area, []), limit=12)
        if area == "environment":
            paths.extend(root_markers.get("environment_files", []))
            paths = list(dict.fromkeys(paths))
        status = "found" if paths else "not_found"
        coverage[area] = {"label": label, "status": status, "paths": paths}
        if not paths:
            gaps.append({
                "area": area,
                "label": label,
                "reason": "扫描范围内未发现候选证据；需要人工确认该知识面是否不存在或尚未覆盖。",
            })
    return coverage, gaps


def sample_paths(items: list[dict[str, Any]], limit: int = 8) -> list[str]:
    return [str(item.get("path", "")) for item in items[:limit] if item.get("path")]


def summarize_package_managers(package_markers: dict[str, Any]) -> list[str]:
    summary: list[str] = []
    if package_markers.get("package_json"):
        summary.append("package.json")
    if package_markers.get("package_manager_field"):
        summary.append(f"packageManager:{package_markers['package_manager_field']}")
    if package_markers.get("nvmrc"):
        summary.append(".nvmrc")
    for name in package_markers.get("lockfile_names", []):
        summary.append(f"lockfile:{name}")
    if package_markers.get("multiple_js_lockfiles"):
        summary.append("multiple_js_lockfiles")
    for marker, label in (
        ("poetry_lock", "poetry.lock"),
        ("cargo_lock", "Cargo.lock"),
        ("go_mod", "go.mod"),
    ):
        if package_markers.get(marker):
            summary.append(label)
    return summary


def uni_module_root(path: Path, root: Path) -> Path | None:
    rel = path.relative_to(root)
    parts = rel.parts
    lowered = [part.lower() for part in parts]
    if "uni_modules" not in lowered:
        return None
    index = lowered.index("uni_modules")
    if index + 1 >= len(parts):
        return None
    return root.joinpath(*parts[:index + 2])


def is_uni_module_doc(path: Path) -> bool:
    return path.suffix.lower() in {".md", ".mdx"} or path.name.lower() in {
        "readme",
        "readme.md",
        "changelog.md",
        "license.md",
    }


def classify_uni_module_ownership(path: Path, root: Path, text: str, max_file_bytes: int) -> str | None:
    module_root = uni_module_root(path, root)
    if not module_root:
        return None
    if PROJECT_OWNED_DOC_HINT.search(text):
        return "project_owned_uni_module"

    doc_texts = []
    for name in ("README.md", "readme.md", "changelog.md", "CHANGELOG.md", "license.md", "LICENSE.md"):
        doc_path = module_root / name
        if not doc_path.exists() or not doc_path.is_file():
            continue
        try:
            doc_text, _ = read_limited(doc_path, max_file_bytes)
        except OSError:
            continue
        doc_texts.append(doc_text)
    combined = "\n".join(doc_texts)
    if PROJECT_OWNED_DOC_HINT.search(combined):
        return "project_owned_uni_module"
    if VENDORED_DOC_HINT.search(combined):
        return "third_party_uni_module"
    if is_uni_module_doc(path):
        return "unclear_uni_module_ownership"
    return None


def build_human_summary(root_markers: dict[str, Any], surfaces: dict[str, list[dict[str, Any]]],
                        exclusions: list[dict[str, Any]]) -> dict[str, Any]:
    """Return a compact, non-judgmental summary for agents to skim before evidence details."""
    present_root_markers = [
        name for name in ("has_readme", "has_agents", "has_claude", "has_docs",
                          "has_openspec", "has_lite_spec", "has_dot_agents", "has_dot_codex")
        if root_markers.get(name)
    ]
    package_managers = summarize_package_managers(root_markers.get("package_managers", {}))
    tool_dirs = [
        name for name, present in root_markers.get("tool_dirs", {}).items()
        if present
    ]
    surface_counts = {
        group: len(items)
        for group, items in surfaces.items()
        if items
    }
    surface_samples = {
        group: sample_paths(items)
        for group, items in surfaces.items()
        if items
    }
    exclusion_counts: dict[str, int] = {}
    for item in exclusions:
        kind = str(item.get("kind", "unknown"))
        exclusion_counts[kind] = exclusion_counts.get(kind, 0) + 1

    return {
        "present_root_markers": present_root_markers,
        "package_managers": package_managers,
        "tool_dirs": tool_dirs,
        "knowledge_surface_counts": surface_counts,
        "knowledge_surface_samples": surface_samples,
        "exclusion_counts": exclusion_counts,
    }


def scan(root: Path, include_hidden_known: bool, max_file_bytes: int, max_files: int,
         snippets: bool) -> dict[str, Any]:
    root = root.resolve()
    files, exclusions, summary = collect_paths(root, include_hidden_known, max_files)
    environment_files, environment_key_index, environment_warnings = collect_environment_metadata(
        root, max_file_bytes
    )
    lockfiles = {
        name: (root / name).exists()
        for name in ("pnpm-lock.yaml", "package-lock.json", "yarn.lock", "bun.lockb")
    }
    package_manager_field = None
    package_json = root / "package.json"
    if package_json.exists():
        try:
            package_text, _ = read_limited(package_json, max_file_bytes)
            package_manager_field = json.loads(package_text).get("packageManager")
        except (json.JSONDecodeError, AttributeError, OSError):
            package_manager_field = None

    root_markers = {
        "has_readme": (root / "README.md").exists(),
        "has_agents": (root / "AGENTS.md").exists(),
        "has_claude": (root / "CLAUDE.md").exists(),
        "has_docs": (root / "docs").exists(),
        "has_openspec": (root / "openspec").exists(),
        "has_lite_spec": (root / "lite-spec").exists() or (root / "litespec").exists(),
        "has_dot_agents": (root / ".agents").exists(),
        "has_dot_codex": (root / ".codex").exists(),
        "environment_files": environment_files,
        "environment_key_index": environment_key_index,
        "package_managers": {
            "package_json": (root / "package.json").exists(),
            "package_manager_field": package_manager_field,
            "nvmrc": (root / ".nvmrc").exists(),
            "pnpm_lock": lockfiles["pnpm-lock.yaml"],
            "package_lock": lockfiles["package-lock.json"],
            "yarn_lock": lockfiles["yarn.lock"],
            "bun_lock": lockfiles["bun.lockb"],
            "lockfile_names": [name for name, exists in lockfiles.items() if exists],
            "multiple_js_lockfiles": sum(1 for exists in lockfiles.values() if exists) > 1,
            "poetry_lock": (root / "poetry.lock").exists(),
            "cargo_lock": (root / "Cargo.lock").exists(),
            "go_mod": (root / "go.mod").exists(),
        },
        "tool_dirs": {
            ".claude": (root / ".claude").exists(),
            ".codex": (root / ".codex").exists(),
            ".cursor": (root / ".cursor").exists(),
            ".windsurf": (root / ".windsurf").exists(),
            ".github": (root / ".github").exists(),
            ".gitlab": (root / ".gitlab").exists(),
        },
    }

    surfaces: dict[str, list[dict[str, Any]]] = {
        "root_docs": [],
        "docs_tree": [],
        "openspec_tree": [],
        "lite_spec_tree": [],
        "agent_materials": [],
        "tool_specific_dirs": [],
        "module_readmes": [],
        "module_agents": [],
        "markdown_links": [],
        "command_lines": [],
        "headings": [],
        "engineering": [],
        "build": [],
        "deployment": [],
        "environment": [],
        "testing": [],
        "docs_specs": [],
        "agent_infrastructure": [],
        "source_entry": [],
        "risk_signals": [],
        "business_priority_signals": [],
        "deemphasis_signals": [],
    }
    evidence_items: list[dict[str, Any]] = []
    warnings: list[dict[str, str]] = environment_warnings

    for marker in ["README.md", "AGENTS.md", "CLAUDE.md", "package.json"]:
        path = root / marker
        if path.exists():
            add_surface(surfaces, "root_docs", marker)
            add_evidence(evidence_items, "root_marker", "file_exists", marker, source="filesystem")

    for dirname in [".claude", ".codex", ".cursor", ".windsurf", ".github", ".gitlab"]:
        if (root / dirname).exists():
            add_surface(surfaces, "tool_specific_dirs", dirname)
            add_evidence(evidence_items, "tool_directory", "directory_exists", dirname, source="filesystem")

    for path in files:
        rel = relpath(path, root)
        parts = path.relative_to(root).parts

        try:
            text, truncated = read_limited(path, max_file_bytes)
        except OSError as exc:
            warnings.append({"path": rel, "kind": "read_error", "detail": str(exc)})
            continue
        if truncated:
            summary["truncated_files"] += 1
            warnings.append({"path": rel, "kind": "truncated"})

        summary["files_scanned"] += 1

        uni_module_ownership = classify_uni_module_ownership(path, root, text, max_file_bytes)
        if uni_module_ownership and is_uni_module_doc(path):
            signal_kind = (
                "third_party_uni_module_doc"
                if uni_module_ownership == "third_party_uni_module"
                else uni_module_ownership
            )
            add_unique_surface(surfaces, "deemphasis_signals", rel, kind=signal_kind)
            add_evidence(
                evidence_items,
                "deemphasis_signal",
                signal_kind,
                rel,
                source="path_content_regex",
                confidence="heuristic",
            )
        if uni_module_ownership == "third_party_uni_module":
            continue

        for area in classify_knowledge_areas(path, root):
            add_unique_surface(surfaces, area, rel)

        if parts[0] == "docs":
            add_surface(surfaces, "docs_tree", rel)
        if parts[0] == "openspec":
            add_surface(surfaces, "openspec_tree", rel)
        if parts[0] in {"lite-spec", "litespec"}:
            add_surface(surfaces, "lite_spec_tree", rel)
        if parts[0] in {".agents", ".codex"}:
            add_surface(surfaces, "agent_materials", rel)
        if path.name == "README.md" and rel != "README.md":
            add_surface(surfaces, "module_readmes", rel)
        if path.name == "AGENTS.md" and rel != "AGENTS.md":
            add_surface(surfaces, "module_agents", rel)

        if path.suffix.lower() in {".md", ".mdx"} or path.name in {"README.md", "AGENTS.md", "CLAUDE.md"}:
            for lineno, line in enumerate(text.splitlines(), start=1):
                heading = HEADING.match(line)
                if heading:
                    add_surface(surfaces, "headings", rel, line=lineno, value=heading.group(2))
                    add_evidence(
                        evidence_items,
                        "markdown_heading",
                        "heading",
                        rel,
                        line=lineno,
                        value=heading.group(2) if snippets else None,
                        source="markdown_regex",
                    )
                for match in MARKDOWN_LINK.finditer(line):
                    link = match.group(2)
                    add_surface(surfaces, "markdown_links", rel, line=lineno, value=link)
                    add_evidence(
                        evidence_items,
                        "markdown_link",
                        "link",
                        rel,
                        line=lineno,
                        value=link if snippets else None,
                        source="markdown_regex",
                    )
                if COMMAND_LINE.search(line):
                    value = line.strip()
                    add_surface(surfaces, "command_lines", rel, line=lineno, value=value if snippets else "")
                    add_evidence(
                        evidence_items,
                        "command_line",
                        "shell_command_text",
                        rel,
                        line=lineno,
                        value=value if snippets else None,
                        source="command_regex",
                        confidence="heuristic",
                    )

        if path.name == "package.json":
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                warnings.append({"path": rel, "kind": "json_parse_error"})
            else:
                scripts = data.get("scripts", {})
                if isinstance(scripts, dict):
                    for script_name in sorted(scripts):
                        add_evidence(
                            evidence_items,
                            "package_script",
                            "script_name",
                            rel,
                            value=script_name if snippets else None,
                            source="package_json",
                        )
                        normalized = script_name.lower()
                        if normalized in {"build", "compile", "bundle"} or normalized.startswith("build:"):
                            add_unique_surface(surfaces, "build", rel, value=f"script:{script_name}")
                        if normalized in {"test", "lint", "check", "verify"} \
                                or normalized.startswith(("test:", "lint:", "check:")):
                            add_unique_surface(surfaces, "testing", rel, value=f"script:{script_name}")
                        if normalized in {"deploy", "release", "publish"} \
                                or normalized.startswith(("deploy:", "release:", "publish:")):
                            add_unique_surface(surfaces, "deployment", rel, value=f"script:{script_name}")

        if {part.lower() for part in parts} & AGENT_TOOL_DIRS:
            continue

        signal_input = f"{rel}\n{text}"
        for signal, pattern in RISK_SIGNAL_RULES.items():
            if pattern.search(signal_input):
                add_unique_surface(surfaces, "risk_signals", rel, signal=signal)
                add_evidence(
                    evidence_items,
                    "risk_signal",
                    signal,
                    rel,
                    source="path_content_regex",
                    confidence="heuristic",
                )

        for surface, pattern in BUSINESS_PRIORITY_SURFACE_RULES.items():
            if pattern.search(signal_input):
                add_unique_surface(surfaces, "business_priority_signals", rel, surface=surface)
                add_evidence(
                    evidence_items,
                    "business_priority_signal",
                    surface,
                    rel,
                    source="path_content_regex",
                    confidence="heuristic",
                )

    coverage, gaps = build_coverage(surfaces, root_markers)

    return {
        "schema_version": SCHEMA_VERSION,
        "project_root": str(root),
        "summary": summary,
        "human_summary": build_human_summary(root_markers, surfaces, exclusions),
        "root_markers": root_markers,
        "coverage": coverage,
        "risk_signals": {
            signal: sorted({
                item["path"]
                for item in surfaces["risk_signals"]
                if item.get("signal") == signal
            })[:20]
            for signal in RISK_SIGNAL_RULES
        },
        "business_priority_signals": {
            surface: {
                "label": BUSINESS_PRIORITY_LABELS[surface],
                "paths": sorted({
                    item["path"]
                    for item in surfaces["business_priority_signals"]
                    if item.get("surface") == surface
                })[:20],
            }
            for surface in BUSINESS_PRIORITY_SURFACE_RULES
        },
        "deemphasis_signals": {
            "third_party_uni_module_doc": sorted({
                item["path"]
                for item in surfaces["deemphasis_signals"]
                if item.get("kind") == "third_party_uni_module_doc"
            })[:20],
            "project_owned_uni_module": sorted({
                item["path"]
                for item in surfaces["deemphasis_signals"]
                if item.get("kind") == "project_owned_uni_module"
            })[:20],
            "unclear_uni_module_ownership": sorted({
                item["path"]
                for item in surfaces["deemphasis_signals"]
                if item.get("kind") == "unclear_uni_module_ownership"
            })[:20],
        },
        "coverage_gaps": gaps,
        "knowledge_surfaces": surfaces,
        "evidence_items": evidence_items,
        "exclusions": exclusions,
        "warnings": warnings,
    }


def render_text(result: dict[str, Any]) -> str:
    summary = result["summary"]
    markers = result["human_summary"]["present_root_markers"]
    lines = [
        "项目知识证据地图",
        f"项目根：{result['project_root']}",
        f"扫描文件：{summary['files_scanned']} / 已见 {summary['files_seen']}",
        f"根入口标记：{', '.join(markers) if markers else '未发现'}",
        "",
        "知识面覆盖：",
    ]
    for area in KNOWLEDGE_AREA_LABELS:
        item = result["coverage"][area]
        samples = "、".join(item["paths"][:5]) or "未发现候选"
        lines.append(f"- {item['label']}：{item['status']}；{samples}")

    env_keys = result["root_markers"].get("environment_key_index", {})
    if env_keys:
        lines.extend(["", "环境配置 key（不含 value）："])
        for filename, keys in env_keys.items():
            sample = "、".join(keys[:12]) or "未发现 key"
            lines.append(f"- {filename}：{sample}")

    package_managers = result["root_markers"].get("package_managers", {})
    if package_managers:
        lockfiles = package_managers.get("lockfile_names", [])
        manager_field = package_managers.get("package_manager_field")
        lines.extend(["", "Node / 包管理器证据："])
        lines.append(f"- .nvmrc：{'存在' if package_managers.get('nvmrc') else '未发现'}")
        lines.append(f"- packageManager：{manager_field or '未声明'}")
        lines.append(f"- JS lock 文件：{'、'.join(lockfiles) if lockfiles else '未发现'}")
        if package_managers.get("multiple_js_lockfiles"):
            lines.append("- 提示：发现多个 JS lock 文件，需核验当前主用包管理器。")

    lines.extend(["", "风险信号（启发式候选）："])
    observed = False
    for signal, paths in result["risk_signals"].items():
        if paths:
            observed = True
            lines.append(f"- {signal}：{'、'.join(paths[:5])}")
    if not observed:
        lines.append("- 扫描范围内未发现候选信号")

    lines.extend(["", "业务优先审查面（启发式证据）："])
    for surface in BUSINESS_PRIORITY_SURFACE_RULES:
        item = result["business_priority_signals"][surface]
        paths = item["paths"]
        if paths:
            lines.append(f"- {item['label']}：{'、'.join(paths[:5])}")
        else:
            lines.append(f"- {item['label']}：未发现明确证据")

    deemphasis = result.get("deemphasis_signals", {})
    if deemphasis:
        lines.extend(["", "降噪 / 归属提示："])
        third_party = deemphasis.get("third_party_uni_module_doc", [])
        project_owned = deemphasis.get("project_owned_uni_module", [])
        unclear = deemphasis.get("unclear_uni_module_ownership", [])
        if third_party:
            lines.append(f"- 疑似第三方 uni_modules 文档：{'、'.join(third_party[:5])}")
        if project_owned:
            lines.append(f"- 疑似项目维护 uni_modules 组件：{'、'.join(project_owned[:5])}")
        if unclear:
            lines.append(f"- uni_modules 归属不明，需确认权重：{'、'.join(unclear[:5])}")

    lines.extend(["", "尚未覆盖："])
    if result["coverage_gaps"]:
        for gap in result["coverage_gaps"]:
            lines.append(f"- {gap['label']}：{gap['reason']}")
    else:
        lines.append("- 所有预设知识面均发现了候选证据；仍需人工完成语义闭合。")

    if result["warnings"]:
        lines.extend(["", f"扫描警告：{len(result['warnings'])} 项，JSON 输出包含明细。"])
    lines.extend([
        "",
        "说明：扫描结果只用于防漏和定位候选，不能替代风险、长期价值、证据闭合或文档归位判断。",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect a neutral project knowledge evidence map.")
    parser.add_argument("project", nargs="?", default=".", help="Project root to scan.")
    parser.add_argument("--json", dest="json_output", action="store_true", help="Print structured JSON instead of text.")
    parser.add_argument("--compact", action="store_true", help="Print compact JSON (also enables --json).")
    parser.add_argument("--max-file-bytes", type=int, default=200_000, help="Maximum bytes read from one file.")
    parser.add_argument("--max-files", type=int, default=5_000, help="Maximum text files scanned.")
    hidden_group = parser.add_mutually_exclusive_group()
    hidden_group.add_argument(
        "--include-hidden-known",
        dest="include_hidden_known",
        action="store_true",
        default=True,
        help="Scan known hidden project knowledge/tool directories such as .agents and .github.",
    )
    hidden_group.add_argument(
        "--no-include-hidden-known",
        dest="include_hidden_known",
        action="store_false",
        help="Skip known hidden project knowledge/tool directories.",
    )
    parser.add_argument("--no-snippets", action="store_true", help="Omit matched text values where possible.")
    args = parser.parse_args()

    root = Path(args.project).resolve()
    if not root.exists() or not root.is_dir():
        raise SystemExit(f"Project root does not exist or is not a directory: {root}")

    result = scan(
        root,
        include_hidden_known=args.include_hidden_known,
        max_file_bytes=args.max_file_bytes,
        max_files=args.max_files,
        snippets=not args.no_snippets,
    )
    if args.json_output or args.compact:
        if args.compact:
            print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render_text(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
