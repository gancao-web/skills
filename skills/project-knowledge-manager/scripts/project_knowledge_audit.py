#!/usr/bin/env python3
"""Heuristic project knowledge structure audit.

This script intentionally checks only deterministic or low-risk heuristics.
Semantic truthfulness still needs human/agent review against project reality.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, asdict
from datetime import date
from pathlib import Path
from typing import Iterable
from urllib.parse import unquote, urlsplit


IGNORED_FILES = {".DS_Store"}
HARD_IGNORED_DIR_PARTS = {
    ".git",
    "node_modules",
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
}
SOFT_VENDOR_DIR_PARTS = {"vendor", "vendors", "third_party", "third-party"}
OPTIONAL_DIRS = ["docs", ".agents", "openspec"]
DOCS_SUBDIRS = ["context", "standards", "runbooks", "adr"]
TOOL_SPECIFIC_DIRS = [".cursor", ".windsurf", ".claude", ".codex"]
PROTECTED_TOP_LEVEL_FILES = {"DESIGN.md"}
PROTECTED_DIR_PARTS = {
    ".agents",
    ".claude",
    ".codex",
    ".cursor",
    ".qoder",
    "openspec",
    "openapi",
    "archive",
    "archives",
    "plans",
}
PROTECTED_NAME_HINT = re.compile(
    r"(design|设计|adr|architecture|架构|decision|决策|spec|规范|standard|"
    r"validation|验收|acceptance|record|记录|execution|执行|archive|归档|plan|计划)",
    re.I,
)
HIGH_RISK_HINTS = re.compile(r"(auth|permission|role|pay|payment|approval|route|config|security|权限|支付|审批|路由|配置|安全)")
COMMAND_LINE = re.compile(r"^\s*(npm|pnpm|yarn|bun|npx|cargo|go|python|pytest|make)\b")
MARKDOWN_LINK = re.compile(r"(?<!!)\[[^\]]*\]\((<[^>]+>|[^)\s]+)(?:\s+\"[^\"]*\")?\)")
LOCAL_ABSOLUTE_LINK = re.compile(
    r"^(?:file://|[A-Za-z]:[\\/]|/(?:Users|home|private|var|tmp|opt|mnt|Volumes)/)"
)
FUTURE_PLACEHOLDER = re.compile(r"(\.agents/?.*(未来|后续|预留|占位|空目录)|"
                                r"(未来|后续|预留|占位|空目录).*.agents/?)")
PENDING_CONFIRMATION = re.compile(r"(待确认|待决|需要.*确认|需.*确认|pending confirmation)", re.I)
UNVERIFIED_FACT = re.compile(r"(未验证|待验证|推断|疑似|可能|不确定)")
OVER_PROCEDURAL_RISK = re.compile(
    r"(修改|改动).{0,24}(前|时).{0,16}(必须|需|需要|先).{0,24}(说明|列出).{0,16}(影响范围|验证方式)"
)
ENUM_DOC_HINT = re.compile(r"(页面|路由|模块|脚本|环境变量|配置项|高风险路径|pages|routes|modules|scripts|env)", re.I)
ENUM_CLOSURE_TERMS = ("来源", "更新触发", "验证方式")
ROOT_README_DETAIL_HINT = re.compile(
    r"(cookbook|示例|升级指南|组件用法|字段|参数|API|api|弹窗|上传|表单|表格|枚举|Base[A-Z][A-Za-z]+)"
)
TEMPLATE_RESIDUAL_HINT = re.compile(
    r"(TBD|待补充|默认模板|模板项目|脚手架|示例项目|your project|project name|"
    r"TODO[:：]?\s*(replace|补充|填写|完善|项目|说明|这里)|"
    r"admin-template|base-element-react\s+template)",
    re.I,
)
STALE_DATE_HINT = re.compile(
    r"(最后更新|更新时间|维护时间|last\s+updated|updated|maintained).{0,24}((?:19|20)\d{2})",
    re.I,
)
README_NODE_LINE = re.compile(r"node(?:\.js)?", re.I)
NODE_EXACT_VERSION = re.compile(r"\b[vV]?(\d{1,2})\.(\d+)\.(\d+)\b")
NODE_MAJOR_VERSION = re.compile(r"\b(?:node(?:\.js)?\s*[:：]?\s*|Node\s+)[vV]?(\d{1,2})(?:\b|[^\d.])", re.I)
PNPM_TEXT = re.compile(r"\bpnpm\b", re.I)
FRONTEND_SCAFFOLD_README = re.compile(
    r"(Vue\s+3\s+\+\s+TypeScript\s+\+\s+Vite|"
    r"This template should help get you started|"
    r"Recommended IDE Setup|"
    r"Type Support For `?\.vue`? Imports in TS|"
    r"Volar'?s Take Over mode|"
    r"create-vite)",
    re.I,
)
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
PACKAGE_SCRIPT_COMMAND = re.compile(
    r"\b(?:(?:npm|yarn|bun)\s+run|pnpm)\s+([A-Za-z0-9:_-]+)\b"
)
PACKAGE_MANAGER_BUILTINS = {
    "add",
    "audit",
    "ci",
    "create",
    "dlx",
    "exec",
    "i",
    "init",
    "install",
    "link",
    "remove",
    "run",
    "test",
    "uninstall",
    "update",
}
COMPONENT_NAME = re.compile(r"\b[A-Z][A-Za-z0-9]{2,}\b")
COMMON_COMPONENT_WORDS = {
    "API",
    "CSS",
    "HTML",
    "JavaScript",
    "Markdown",
    "README",
    "React",
    "TypeScript",
    "Vue",
}


@dataclass
class Finding:
    severity: str
    path: str
    issue: str
    evidence: str
    recommendation: str


def finding_matches(findings: list[Finding], *issues: str) -> list[Finding]:
    issue_set = set(issues)
    return [finding for finding in findings if finding.issue in issue_set]


def build_route_gate_hints(findings: list[Finding]) -> list[dict[str, str]]:
    """Return machine-readable hints for PKM route gates without deciding the route."""
    hints: list[dict[str, str]] = []

    protected_findings = [
        finding for finding in findings
        if finding.severity in {"P1", "P2"} and finding.path == "protected materials"
    ]
    if protected_findings:
        hints.append({
            "id": "protected_lifecycle_drift_cluster",
            "gate": "knowledge_topology_trust",
            "evidence": "; ".join(finding.issue for finding in protected_findings[:4]),
            "suggested_gate_state": "review_before_preserve",
        })

    source_truth_findings = finding_matches(
        findings,
        "AGENTS.md appears to duplicate README command details.",
        "CLAUDE.md may be maintaining a second rule set.",
        "docs may duplicate behavior/specification content while openspec exists.",
        "README.md Node major may not match .nvmrc.",
        "README.md mentions pnpm without matching pnpm evidence.",
        "Multiple JavaScript lock files found.",
        "Markdown references package scripts that do not exist.",
    )
    if source_truth_findings:
        hints.append({
            "id": "source_of_truth_conflict",
            "gate": "source_truth_clarity",
            "evidence": "; ".join(f"{finding.path}: {finding.issue}" for finding in source_truth_findings[:4]),
            "suggested_gate_state": "review_before_preserve",
        })

    entry_findings = finding_matches(
        findings,
        "Missing human project entry.",
        "Missing agent project entry.",
        "Root README may be carrying module cookbook or implementation detail.",
        "Existing knowledge may contain template residue or stale content.",
        "README.md appears to retain frontend scaffold template content.",
        "Module README may be copied from another component.",
    )
    if entry_findings:
        hints.append({
            "id": "entry_layer_untrusted",
            "gate": "entry_layer_trust",
            "evidence": "; ".join(f"{finding.path}: {finding.issue}" for finding in entry_findings[:4]),
            "suggested_gate_state": "review_before_preserve",
        })

    maintenance_findings = finding_matches(
        findings,
        "Existing inventory or index documents may lack maintenance closure.",
        "Protected lifecycle inventories may lack maintenance closure.",
    )
    if maintenance_findings:
        hints.append({
            "id": "maintenance_closure_cluster",
            "gate": "discovery_and_validation_closure",
            "evidence": "; ".join(finding.issue for finding in maintenance_findings[:4]),
            "suggested_gate_state": "review_before_preserve",
        })

    return hints


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def has_real_files(path: Path) -> bool:
    if not path.exists():
        return False
    for child in path.rglob("*"):
        if child.is_file() and child.name not in IGNORED_FILES:
            return True
    return False


def is_empty_dir(path: Path) -> bool:
    return path.exists() and path.is_dir() and not has_real_files(path)


def nonempty_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def command_lines(text: str) -> set[str]:
    return {line.strip() for line in text.splitlines() if COMMAND_LINE.search(line)}


def markdown_links(text: str) -> list[str]:
    return [match.group(1).strip().strip("<>") for match in MARKDOWN_LINK.finditer(text)]


def has_local_absolute_link(link: str) -> bool:
    return bool(LOCAL_ABSOLUTE_LINK.search(link))


def markdown_files(root: Path, base: str) -> Iterable[Path]:
    start = root / base
    if not start.exists():
        return []
    return start.rglob("*.md")


def all_project_markdown_files(root: Path) -> Iterable[Path]:
    return (
        path for path in root.rglob("*.md")
        if is_project_markdown(path, root)
    )


def hard_noise_path(path: Path) -> bool:
    return bool({part.lower() for part in path.parts} & HARD_IGNORED_DIR_PARTS)


def looks_like_vendored_markdown(path: Path, text: str) -> bool:
    parts = {part.lower() for part in path.parts}
    if parts & SOFT_VENDOR_DIR_PARTS:
        return True

    if "uni_modules" in parts:
        if PROJECT_OWNED_DOC_HINT.search(text):
            return False
        if path.name.lower() in {"changelog.md", "license.md"}:
            return True
        return path.name.lower() == "readme.md" and bool(VENDORED_DOC_HINT.search(text))

    return False


def is_project_markdown(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    if hard_noise_path(rel):
        return False
    return not looks_like_vendored_markdown(rel, read_text(path))


def deemphasized_markdown(root: Path) -> list[str]:
    notes: list[str] = []
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        if hard_noise_path(rel):
            continue
        text = read_text(path)
        if looks_like_vendored_markdown(rel, text):
            if "uni_modules" in {part.lower() for part in rel.parts}:
                reason = "probable third-party uni_modules document"
            else:
                reason = "probable vendored or third-party document"
            notes.append(f"{rel}: {reason}")
    return notes


def is_protected_lifecycle_material(path: Path) -> bool:
    parts = set(path.parts)
    if parts & PROTECTED_DIR_PARTS:
        return True
    if path.name in PROTECTED_TOP_LEVEL_FILES:
        return True
    return bool(PROTECTED_NAME_HINT.search(path.name))


def protected_recommendation(owner: str = "the owning maintenance flow") -> str:
    return (
        f"Report the issue and hand it off to {owner}. "
        "Do not treat this audit finding as default authorization to edit the protected document body; "
        "PKM may add README/AGENTS routing only when that scope is explicitly authorized."
    )


def resolve_project_link(root: Path, source: Path, link: str) -> tuple[Path | None, str | None]:
    """Resolve a relative project link and return its target plus any error."""
    if not link or link.startswith("#"):
        return None, None

    parsed = urlsplit(link)
    if parsed.scheme or parsed.netloc or parsed.path.startswith("/"):
        return None, None

    raw_path = unquote(parsed.path)
    if not raw_path:
        return None, None

    root = root.resolve()
    target = (source.parent / raw_path).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return target, "target escapes the project root"

    if raw_path.endswith("/") or target.is_dir():
        readme_target = target / "README.md"
        if readme_target.exists():
            target = readme_target
        elif target.exists() and target.is_dir():
            return target, None
    elif not target.exists() and not target.suffix:
        markdown_candidate = target.with_suffix(".md")
        if markdown_candidate.exists():
            target = markdown_candidate

    if not target.exists():
        return target, "target does not exist"
    return target, None


def markdown_link_graph(root: Path) -> tuple[dict[Path, set[Path]], list[str]]:
    """Build a graph between project Markdown files and collect broken links."""
    markdown_paths = {path.resolve() for path in all_project_markdown_files(root)}
    graph = {path: set() for path in markdown_paths}
    broken: list[str] = []

    for source in sorted(markdown_paths):
        for link in markdown_links(read_text(source)):
            target, error = resolve_project_link(root, source, link)
            if target is None:
                continue
            if error:
                broken.append(f"{source.relative_to(root)} -> {link} ({error})")
                continue
            target = target.resolve()
            if target in markdown_paths:
                graph[source].add(target)
    return graph, broken


def reachable_markdown(graph: dict[Path, set[Path]], roots: Iterable[Path]) -> set[Path]:
    pending = [path.resolve() for path in roots if path.resolve() in graph]
    reachable: set[Path] = set()
    while pending:
        current = pending.pop()
        if current in reachable:
            continue
        reachable.add(current)
        pending.extend(graph.get(current, set()) - reachable)
    return reachable


def looks_like_enum_doc(path: Path, text: str) -> bool:
    rel = str(path).lower()
    if any(name in rel for name in ("pages", "routes", "modules", "scripts", "env")):
        return True
    return bool(ENUM_DOC_HINT.search(text)) and ("|---" in text or len(re.findall(r"^\s*[-*]\s+`?[^`\n]+`?", text, re.M)) >= 6)


def missing_enum_closure(text: str) -> list[str]:
    return [term for term in ENUM_CLOSURE_TERMS if term not in text]


def root_readme_detail_signal(text: str) -> tuple[bool, str]:
    lines = nonempty_lines(text)
    code_fences = len(re.findall(r"^```", text, re.M))
    headings = re.findall(r"^#{2,6}\s+(.+)$", text, re.M)
    detail_headings = [heading for heading in headings if ROOT_README_DETAIL_HINT.search(heading)]
    if len(lines) >= 260 and (code_fences >= 6 or len(detail_headings) >= 2):
        evidence = f"{len(lines)} non-empty lines, {code_fences} code fences"
        if detail_headings:
            evidence += f", detail headings: {', '.join(detail_headings[:4])}"
        return True, evidence
    return False, ""


def template_residual_signal(text: str) -> tuple[bool, str]:
    matches = []
    for line in nonempty_lines(text):
        if TEMPLATE_RESIDUAL_HINT.search(line):
            matches.append(line[:120])
        if len(matches) >= 4:
            break
    if matches:
        return True, "; ".join(matches)
    return False, ""


def stale_update_signal(text: str, *, current_year: int | None = None) -> tuple[bool, str]:
    current_year = current_year or date.today().year
    stale_matches: list[str] = []
    for match in STALE_DATE_HINT.finditer(text):
        year = int(match.group(2))
        if current_year - year >= 2:
            stale_matches.append(match.group(0).strip())
        if len(stale_matches) >= 4:
            break
    if stale_matches:
        return True, "; ".join(stale_matches)
    return False, ""


def read_nvmrc_major(root: Path) -> str | None:
    path = root / ".nvmrc"
    if not path.exists():
        return None
    text = read_text(path).strip()
    match = re.search(r"(\d{1,2})", text)
    return match.group(1) if match else None


def read_package_manager_field(root: Path) -> str | None:
    path = root / "package.json"
    if not path.exists():
        return None
    try:
        data = json.loads(read_text(path))
    except json.JSONDecodeError:
        return None
    value = data.get("packageManager")
    return value if isinstance(value, str) else None


def read_package_scripts(root: Path) -> set[str]:
    path = root / "package.json"
    if not path.exists():
        return set()
    try:
        data = json.loads(read_text(path))
    except json.JSONDecodeError:
        return set()
    scripts = data.get("scripts")
    if not isinstance(scripts, dict):
        return set()
    return {key for key, value in scripts.items() if isinstance(key, str) and isinstance(value, str)}


def readme_node_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if README_NODE_LINE.search(line)]


def explicit_readme_node_majors(text: str) -> list[str]:
    majors: list[str] = []
    seen: set[str] = set()
    for line in readme_node_lines(text):
        if ">=" in line or "<=" in line or "engines" in line.lower() or "兼容" in line:
            continue
        for match in NODE_MAJOR_VERSION.finditer(line):
            major = match.group(1)
            if major not in seen:
                majors.append(major)
                seen.add(major)
    return majors


def readme_exact_node_versions(text: str) -> list[str]:
    versions: list[str] = []
    seen: set[str] = set()
    for line in readme_node_lines(text):
        for match in NODE_EXACT_VERSION.finditer(line):
            version = ".".join(match.groups())
            if version not in seen:
                versions.append(version)
                seen.add(version)
    return versions


def frontend_scaffold_readme_signal(text: str) -> tuple[bool, str]:
    matches = []
    for line in nonempty_lines(text):
        if FRONTEND_SCAFFOLD_README.search(line):
            matches.append(line[:120])
        if len(matches) >= 4:
            break
    has_template_sentence = any(
        re.search(r"(This template should help get you started|Recommended IDE Setup|Volar'?s Take Over mode|create-vite)", line, re.I)
        for line in matches
    )
    has_template_title = any(
        re.fullmatch(r"#\s*Vue\s+3\s+\+\s+TypeScript\s+\+\s+Vite", line, re.I)
        for line in matches
    )
    if len(matches) >= 2 or has_template_sentence or has_template_title:
        return True, "; ".join(matches)
    return False, ""


def markdown_package_script_refs(text: str) -> set[str]:
    refs: set[str] = set()
    for match in PACKAGE_SCRIPT_COMMAND.finditer(text):
        script = match.group(1)
        if script[0].isdigit():
            continue
        if script not in PACKAGE_MANAGER_BUILTINS:
            refs.add(script)
    return refs


def module_readme_copy_signal(path: Path, text: str) -> tuple[bool, str]:
    module_name = path.parent.name
    if not COMPONENT_NAME.fullmatch(module_name):
        return False, ""

    sample = "\n".join(text.splitlines()[:80])
    names = [
        name for name in COMPONENT_NAME.findall(sample)
        if name not in COMMON_COMPONENT_WORDS and not name.startswith("README")
    ]
    other_names = [name for name in names if name != module_name]
    if module_name in names or len(other_names) < 2:
        return False, ""

    counts: dict[str, int] = {}
    for name in other_names:
        counts[name] = counts.get(name, 0) + 1
    likely_source, count = max(counts.items(), key=lambda item: item[1])
    if count >= 2:
        return True, f"directory {module_name}, README repeatedly mentions {likely_source}"
    return False, ""


def audit(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    root = root.resolve()

    readme = root / "README.md"
    agents = root / "AGENTS.md"
    claude = root / "CLAUDE.md"

    if not readme.exists():
        findings.append(Finding(
            "P1",
            "README.md",
            "Missing human project entry.",
            "No root README.md found.",
            "Create a short README with project purpose, setup, commands, and key links.",
        ))

    if not agents.exists():
        findings.append(Finding(
            "P1",
            "AGENTS.md",
            "Missing agent project entry.",
            "No root AGENTS.md found.",
            "Create a concise AGENTS.md with project-specific constraints, risks, and verification expectations.",
        ))

    if not claude.exists():
        findings.append(Finding(
            "P2",
            "CLAUDE.md",
            "Missing Claude Code adapter.",
            "No root CLAUDE.md found.",
            "Create a thin CLAUDE.md containing @AGENTS.md when Claude Code compatibility is required.",
        ))
    else:
        claude_lines = nonempty_lines(read_text(claude))
        first = claude_lines[0] if claude_lines else ""
        if "@AGENTS.md" not in first:
            findings.append(Finding(
                "P1",
                "CLAUDE.md",
                "CLAUDE.md does not thinly reference AGENTS.md first.",
                f"First non-empty line is: {first!r}.",
                "Make CLAUDE.md a thin adapter that starts with @AGENTS.md.",
            ))
        if len(claude_lines) > 12:
            findings.append(Finding(
                "P2",
                "CLAUDE.md",
                "CLAUDE.md may be maintaining a second rule set.",
                f"Found {len(claude_lines)} non-empty lines.",
                "Move project rules to AGENTS.md and keep only Claude Code-specific additions here.",
            ))

    for name in OPTIONAL_DIRS:
        path = root / name
        if is_empty_dir(path):
            findings.append(Finding(
                "P2",
                name,
                "Optional knowledge directory exists without real content.",
                f"{name}/ exists but contains no non-ignored files.",
                "Remove it until there is real information density, or add an entry document explaining its purpose.",
            ))

    graph, broken_links = markdown_link_graph(root)
    if broken_links:
        findings.append(Finding(
            "P1",
            "*.md",
            "Project Markdown contains unresolved relative links.",
            "; ".join(broken_links[:8]),
            "Fix the relative targets or remove stale links, then rerun the audit.",
        ))

    docs = root / "docs"
    if docs.exists():
        docs_files = sorted(path.resolve() for path in docs.rglob("*.md"))
        reachable = reachable_markdown(graph, (readme, agents))
        unreachable_docs = [path for path in docs_files if path not in reachable]
        if unreachable_docs:
            findings.append(Finding(
                "P2",
                "docs/",
                "Long-term docs are not reachable from README.md or AGENTS.md.",
                ", ".join(str(path.relative_to(root)) for path in unreachable_docs[:8]),
                "Link a single document directly from a root entry, or use an existing stable index when several documents need navigation. A docs/README.md is not required by itself.",
            ))
        for subdir in DOCS_SUBDIRS:
            path = docs / subdir
            if is_empty_dir(path):
                findings.append(Finding(
                    "P3",
                    f"docs/{subdir}/",
                    "Empty docs subdirectory.",
                    f"docs/{subdir}/ has no real files.",
                    "Avoid placeholder directories unless the team has agreed to keep the structure visible.",
                ))

    readme_text = read_text(readme) if readme.exists() else ""
    agents_text = read_text(agents) if agents.exists() else ""

    if readme.exists():
        has_detail_signal, evidence = root_readme_detail_signal(readme_text)
        if has_detail_signal:
            findings.append(Finding(
                "P2",
                "README.md",
                "Root README may be carrying module cookbook or implementation detail.",
                evidence,
                "Keep the root README as the human project entry. Move long examples, API details, upgrade guides, and local component usage to module README, docs/, or .agents references; if preserving them, report the remaining README quality issue explicitly.",
            ))

        has_scaffold_signal, scaffold_evidence = frontend_scaffold_readme_signal(readme_text)
        if has_scaffold_signal:
            findings.append(Finding(
                "P2",
                "README.md",
                "README.md appears to retain frontend scaffold template content.",
                scaffold_evidence,
                "Verify whether README.md is still the project entry. Replace scaffold template sections with project identity, setup, key paths, and verification guidance before treating the entry layer as trusted.",
            ))

        nvmrc_major = read_nvmrc_major(root)
        exact_node_versions = readme_exact_node_versions(readme_text)
        if nvmrc_major and exact_node_versions:
            findings.append(Finding(
                "P3",
                "README.md",
                "README.md may be maintaining exact Node patch versions.",
                f".nvmrc declares Node {nvmrc_major}; README mentions {', '.join(exact_node_versions[:4])}.",
                "Prefer documenting the Node major version or saying Node follows .nvmrc. Keep exact patch versions in .nvmrc, CI, or the team toolchain source of truth when required.",
            ))

        explicit_node_majors = explicit_readme_node_majors(readme_text)
        if nvmrc_major and explicit_node_majors and nvmrc_major not in explicit_node_majors:
            findings.append(Finding(
                "P2",
                "README.md",
                "README.md Node major may not match .nvmrc.",
                f".nvmrc declares Node {nvmrc_major}; README explicitly mentions Node {', '.join(explicit_node_majors)}.",
                "Treat .nvmrc as the project runtime version evidence. Update README to reference .nvmrc or document only the confirmed major-version policy.",
            ))

        package_manager = read_package_manager_field(root) or ""
        has_pnpm_lock = (root / "pnpm-lock.yaml").exists()
        has_package_lock = (root / "package-lock.json").exists()
        has_yarn_lock = (root / "yarn.lock").exists()
        has_bun_lock = (root / "bun.lockb").exists()
        js_lockfiles = [
            name for name, exists in (
                ("pnpm-lock.yaml", has_pnpm_lock),
                ("package-lock.json", has_package_lock),
                ("yarn.lock", has_yarn_lock),
                ("bun.lockb", has_bun_lock),
            )
            if exists
        ]
        if PNPM_TEXT.search(readme_text) and not has_pnpm_lock and not package_manager.startswith("pnpm@"):
            evidence_parts = []
            if has_package_lock:
                evidence_parts.append("package-lock.json exists")
            if package_manager:
                evidence_parts.append(f"packageManager={package_manager}")
            if not evidence_parts:
                evidence_parts.append("no pnpm-lock.yaml or packageManager pnpm declaration found")
            findings.append(Finding(
                "P2",
                "README.md",
                "README.md mentions pnpm without matching pnpm evidence.",
                "; ".join(evidence_parts),
                "Do not assume a pnpm migration from team preference alone. Verify the active package manager through lock files, packageManager, scripts, CI, or user confirmation.",
            ))
        if len(js_lockfiles) > 1:
            findings.append(Finding(
                "P2",
                "package manager locks",
                "Multiple JavaScript lock files found.",
                ", ".join(js_lockfiles),
                "Confirm the current package manager source of truth before documenting npm/pnpm/yarn commands or environment requirements.",
            ))

    package_scripts = read_package_scripts(root)
    if package_scripts:
        missing_script_refs: list[str] = []
        for path in all_project_markdown_files(root):
            text = read_text(path)
            missing = sorted(markdown_package_script_refs(text) - package_scripts)
            if missing:
                missing_script_refs.append(f"{path.relative_to(root)} -> {', '.join(missing[:4])}")
        if missing_script_refs:
            findings.append(Finding(
                "P2",
                "*.md",
                "Markdown references package scripts that do not exist.",
                "; ".join(missing_script_refs[:6]),
                "Compare documented commands with package.json scripts. Remove stale commands or update the script source of truth before preserving the document.",
            ))

    knowledge_quality_hits = []
    protected_quality_hits = []
    for path in all_project_markdown_files(root):
        if "node_modules" in path.parts or ".git" in path.parts:
            continue
        text = read_text(path)
        has_template_signal, template_evidence = template_residual_signal(text)
        has_stale_signal, stale_evidence = stale_update_signal(text)
        rel = str(path.relative_to(root))
        target = protected_quality_hits if is_protected_lifecycle_material(path.relative_to(root)) else knowledge_quality_hits
        if has_template_signal:
            target.append(f"{rel}: template residue ({template_evidence})")
        if has_stale_signal:
            target.append(f"{rel}: stale update marker ({stale_evidence})")
    if knowledge_quality_hits:
        findings.append(Finding(
            "P2",
            "*.md",
            "Existing knowledge may contain template residue or stale content.",
            "; ".join(knowledge_quality_hits[:6]),
            "Verify these documents against current code, config, scripts, and project identity. Do not treat preserved existing content as acceptable until freshness and ownership are checked.",
        ))
    if protected_quality_hits:
        findings.append(Finding(
            "P2",
            "protected materials",
            "Protected lifecycle materials may contain stale or template content.",
            "; ".join(protected_quality_hits[:6]),
            protected_recommendation("the relevant design, spec, archive, validation, plan, or tool-maintenance flow"),
        ))

    if agents.exists():
        agent_lines = nonempty_lines(agents_text)
        if len(agent_lines) > 220:
            findings.append(Finding(
                "P2",
                "AGENTS.md",
                "AGENTS.md looks too long for an agent entry file.",
                f"Found {len(agent_lines)} non-empty lines.",
                "Move long background, tutorials, and standards into README, docs/, the project's specification system, or .agents/ as appropriate.",
            ))

        duplicated_commands = sorted(command_lines(readme_text) & command_lines(agents_text))
        if len(duplicated_commands) >= 2:
            evidence = "; ".join(duplicated_commands[:5])
            findings.append(Finding(
                "P2",
                "AGENTS.md",
                "AGENTS.md appears to duplicate README command details.",
                evidence,
                "Keep command truth in README.md and mention only agent-specific verification strategy in AGENTS.md.",
            ))

        if re.search(r"(团队通用|全团队|统一 Git|commit 信息|提交信息)", agents_text):
            findings.append(Finding(
                "P2",
                "AGENTS.md",
                "AGENTS.md may contain team-wide rules.",
                "Found terms associated with team-wide process or Git rules.",
                "Move team-wide rules to the team public layer unless this project has a specific exception.",
            ))

        if FUTURE_PLACEHOLDER.search(agents_text):
            findings.append(Finding(
                "P2",
                "AGENTS.md",
                "AGENTS.md may contain future placeholder instructions for .agents/.",
                "Found wording that combines .agents/ with future, placeholder, or empty-directory language.",
                "Only document the .agents/ aggregate entry when .agents/ really exists; do not document future placeholder structures.",
            ))

        if PENDING_CONFIRMATION.search(agents_text):
            findings.append(Finding(
                "P2",
                "AGENTS.md",
                "AGENTS.md may contain pending confirmations or temporary decision items.",
                "Found wording such as 待确认, 待决, or 需要确认.",
                "Keep pending confirmations in conversation, plans, issues, MRs, or the specification workflow. AGENTS.md should contain only confirmed project-specific modification rules.",
            ))

        if UNVERIFIED_FACT.search(agents_text):
            findings.append(Finding(
                "P2",
                "AGENTS.md",
                "AGENTS.md may contain unverified project facts.",
                "Found wording such as 未验证, 待验证, 推断, 疑似, 可能, or 不确定.",
                "Move unverified claims to an init or audit report until they are backed by code, config, docs, command output, specs, or user confirmation.",
            ))

        if OVER_PROCEDURAL_RISK.search(agents_text):
            findings.append(Finding(
                "P3",
                "AGENTS.md",
                "AGENTS.md may over-prescribe procedural wording for risky changes.",
                "Found wording requiring agents to explain impact scope or verification before edits.",
                "Prefer a concise high-risk area table with key paths, risk points, and verification methods. Keep heavy process requirements only when the project explicitly needs them.",
            ))

        local_skill_links = sorted(set(re.findall(r"\.agents/skills/[A-Za-z0-9_.-]+/?", agents_text)))
        if local_skill_links:
            findings.append(Finding(
                "P2",
                "AGENTS.md",
                "AGENTS.md may be routing to specific local skills by default.",
                "; ".join(local_skill_links[:5]),
                "Keep root AGENTS.md to a unified .agents/ pointer by default. Only add a specific skill route when the user or project explicitly requires it as an entry rule.",
            ))

    enum_closure_hits = []
    protected_enum_closure_hits = []
    for path in all_project_markdown_files(root):
        if path.name in {"AGENTS.md", "CLAUDE.md", "README.md"}:
            continue
        text = read_text(path)
        if looks_like_enum_doc(path.relative_to(root), text):
            missing = missing_enum_closure(text)
            if missing:
                hit = f"{path.relative_to(root)} missing {', '.join(missing)}"
                if is_protected_lifecycle_material(path.relative_to(root)):
                    protected_enum_closure_hits.append(hit)
                else:
                    enum_closure_hits.append(hit)
    if enum_closure_hits:
        findings.append(Finding(
            "P2",
            "*.md",
            "Existing inventory or index documents may lack maintenance closure.",
            "; ".join(enum_closure_hits[:6]),
            "Do not create inventories for completeness. For existing page, route, module, script, environment, directory, or high-risk-path indexes, add source, update trigger, and verification method, or downgrade the document from long-term knowledge.",
        ))
    if protected_enum_closure_hits:
        findings.append(Finding(
            "P2",
            "protected materials",
            "Protected lifecycle inventories may lack maintenance closure.",
            "; ".join(protected_enum_closure_hits[:6]),
            protected_recommendation("the owning design, spec, archive, validation, plan, or tool-maintenance flow"),
        ))

    absolute_link_hits = []
    for path in all_project_markdown_files(root):
        text = read_text(path)
        for link in markdown_links(text):
            if has_local_absolute_link(link):
                absolute_link_hits.append(f"{path.relative_to(root)} -> {link}")
    if absolute_link_hits:
        findings.append(Finding(
            "P1",
            "*.md",
            "Project Markdown contains local absolute-path links.",
            "; ".join(absolute_link_hits[:6]),
            "Rewrite project-internal links as relative paths or remove machine-specific paths before committing documentation.",
        ))

    if (root / "openspec").exists() and docs.exists():
        spec_terms = []
        for path in markdown_files(root, "docs"):
            text = read_text(path)
            if re.search(r"(验收标准|需求规格|系统行为|业务规则 delta|acceptance criteria|requirement)", text, re.I):
                spec_terms.append(str(path.relative_to(root)))
        if spec_terms:
            findings.append(Finding(
                "P2",
                "docs/",
                "docs may duplicate behavior/specification content while openspec exists.",
                ", ".join(spec_terms[:6]),
                protected_recommendation("the active specification system"),
            ))

    for tool_dir in TOOL_SPECIFIC_DIRS:
        path = root / tool_dir
        if path.exists() and has_real_files(path) and not (root / ".agents").exists():
            findings.append(Finding(
                "P2",
                tool_dir,
                "Tool-specific directory exists without a neutral .agents source.",
                f"{tool_dir}/ contains files.",
                protected_recommendation("the tool adapter maintenance flow"),
            ))

    module_agents = [
        path for path in root.rglob("AGENTS.md")
        if path != agents and is_project_markdown(path, root)
    ]
    if len(module_agents) > 5:
        findings.append(Finding(
            "P2",
            "*/AGENTS.md",
            "Many local AGENTS.md files found.",
            f"Found {len(module_agents)} non-root AGENTS.md files.",
            "Keep local AGENTS.md only for high-risk modules; use module README for normal module knowledge.",
        ))
    for path in module_agents:
        rel = path.relative_to(root)
        if not HIGH_RISK_HINTS.search(str(rel)):
            findings.append(Finding(
                "P3",
                str(rel),
                "Local AGENTS.md may need justification.",
                "Path does not contain obvious high-risk module hints.",
                "Confirm the module is high risk; otherwise move durable knowledge to module README.md.",
            ))

    module_readmes = [
        path for path in root.rglob("README.md")
        if path != readme and is_project_markdown(path, root)
    ]
    for path in module_readmes:
        text = read_text(path)
        has_copy_signal, copy_evidence = module_readme_copy_signal(path, text)
        if has_copy_signal:
            findings.append(Finding(
                "P2",
                str(path.relative_to(root)),
                "Module README may be copied from another component.",
                copy_evidence,
                "Verify the module README against its directory and implementation. Replace copied examples or hand the fix to the module owner before treating the module entry as trusted.",
            ))

        if re.search(r"```.*\b(interface|type|class)\b|字段列表|参数列表|类型定义", text, re.S):
            findings.append(Finding(
                "P3",
                str(path.relative_to(root)),
                "Module README may be copying code-level details.",
                "Found type/signature/list wording.",
                "Keep type signatures and field details in code; use README for responsibility, flow, rationale, pitfalls, and verification.",
            ))

    return findings


def render_markdown(root: Path, findings: list[Finding], deemphasized: list[str] | None = None) -> str:
    route_gate_hints = build_route_gate_hints(findings)
    deemphasized = deemphasized or []
    if not findings:
        lines = [
            "# Project Knowledge Audit",
            "",
            f"Project root: `{root}`",
            "",
            "No structural findings from deterministic checks. Still review semantic accuracy and source-of-truth ownership manually.",
        ]
        if deemphasized:
            lines.extend([
                "",
                "## De-emphasized Materials",
                "",
                "These Markdown files look like third-party, vendored, generated, or upstream-facing materials. They were not used for primary findings; review them only when the current task explicitly targets them or their ownership is unclear.",
                "",
            ])
            lines.extend(f"- `{item}`" for item in deemphasized[:12])
        return "\n".join(lines) + "\n"

    lines = [
        "# Project Knowledge Audit",
        "",
        f"Project root: `{root}`",
        "",
        "## Findings",
        "",
        "| Severity | Path | Issue | Evidence | Recommended action |",
        "|---|---|---|---|---|",
    ]
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    for finding in sorted(findings, key=lambda item: (order.get(item.severity, 9), item.path)):
        lines.append(
            "| {severity} | `{path}` | {issue} | {evidence} | {recommendation} |".format(
                severity=finding.severity,
                path=finding.path.replace("|", "\\|"),
                issue=finding.issue.replace("|", "\\|"),
                evidence=finding.evidence.replace("|", "\\|"),
                recommendation=finding.recommendation.replace("|", "\\|"),
            )
        )
    if route_gate_hints:
        lines.extend([
            "",
            "## Route Gate Hints",
            "",
            "| Hint | Gate | Evidence | Suggested gate state |",
            "|---|---|---|---|",
        ])
        for hint in route_gate_hints:
            lines.append(
                "| {id} | {gate} | {evidence} | {state} |".format(
                    id=hint["id"].replace("|", "\\|"),
                    gate=hint["gate"].replace("|", "\\|"),
                    evidence=hint["evidence"].replace("|", "\\|"),
                    state=hint["suggested_gate_state"].replace("|", "\\|"),
                )
            )
    if deemphasized:
        lines.extend([
            "",
            "## De-emphasized Materials",
            "",
            "These Markdown files look like third-party, vendored, generated, or upstream-facing materials. They were not used for primary findings; review them only when the current task explicitly targets them or their ownership is unclear.",
            "",
        ])
        lines.extend(f"- `{item}`" for item in deemphasized[:12])
    lines.extend([
        "",
        "## Manual Review Still Needed",
        "",
        "- Check whether documented claims are still true against code, scripts, CI, and recent incidents.",
        "- Check whether behavior specs live in the active specification system when one is used.",
        "- Check whether team-wide rules are referenced from public sources instead of copied locally.",
        "- Check whether root `AGENTS.md` stays concise and avoids README duplication, future placeholders, and one-to-one local skill indexes.",
        "- Check whether pending confirmations stay in plans/issues/MRs/spec workflows instead of AGENTS.md.",
        "- Check whether existing inventory/index docs define source, update trigger, and verification method.",
        "- Check whether project Markdown uses relative links instead of local absolute paths.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit project knowledge directory structure.")
    parser.add_argument("project", nargs="?", default=".", help="Project root to audit.")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of Markdown.")
    args = parser.parse_args()

    root = Path(args.project).resolve()
    if not root.exists() or not root.is_dir():
        raise SystemExit(f"Project root does not exist or is not a directory: {root}")

    findings = audit(root)
    deemphasized = deemphasized_markdown(root)
    if args.json:
        print(json.dumps({
            "project_root": str(root),
            "findings": [asdict(item) for item in findings],
            "route_gate_hints": build_route_gate_hints(findings),
            "deemphasized_markdown": deemphasized,
        }, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(root, findings, deemphasized))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
