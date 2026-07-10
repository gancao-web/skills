#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path


ALLOWED_TOP_LEVEL = {
    ".git",
    ".gancao-public-skills-root",
    ".github",
    ".source-revision",
    "CONTRIBUTING.md",
    "README.md",
    "SECURITY.md",
    "scripts",
    "skills",
}
LICENSE_FILE_NAMES = ("LICENSE", "LICENSE.txt", "LICENSE.md")
SOURCE_REVISION_RE = re.compile(r"^[0-9a-f]{40}\n?$")


def validate_public_repo(repo_root: Path) -> list[str]:
    errors: list[str] = []
    actual_top_level = {path.name for path in repo_root.iterdir()}
    for name in sorted(actual_top_level - ALLOWED_TOP_LEVEL):
        errors.append(f"unexpected top-level entry: {name}")

    marker = repo_root / ".gancao-public-skills-root"
    if not marker.is_file() or marker.read_text(encoding="utf-8") != (
        "managed-by: gancao-private-skills\n"
    ):
        errors.append("managed public repository marker is missing or invalid")

    revision = repo_root / ".source-revision"
    if not revision.is_file() or not SOURCE_REVISION_RE.fullmatch(
        revision.read_text(encoding="utf-8")
    ):
        errors.append(".source-revision must contain one full Git SHA")

    for path in sorted(repo_root.rglob("*")):
        if path.relative_to(repo_root).parts[0] == ".git":
            continue
        if path.is_symlink():
            errors.append(
                f"symlink is not allowed: {path.relative_to(repo_root).as_posix()}"
            )

    skills_dir = repo_root / "skills"
    if skills_dir.exists() and not skills_dir.is_dir():
        errors.append("skills must be a directory")
        return errors
    if not skills_dir.exists():
        return errors

    for skill_dir in sorted(skills_dir.iterdir()):
        if not skill_dir.is_dir() or skill_dir.is_symlink():
            errors.append(f"unexpected skills entry: {skill_dir.name}")
            continue
        if not (skill_dir / "SKILL.md").is_file():
            errors.append(f"{skill_dir.name}: SKILL.md is required")
        licenses = [
            skill_dir / name
            for name in LICENSE_FILE_NAMES
            if (skill_dir / name).is_file()
        ]
        if len(licenses) != 1:
            errors.append(
                f"{skill_dir.name}: exactly one license file is required"
            )
    return errors


def main() -> int:
    errors = validate_public_repo(Path.cwd())
    if errors:
        for error in errors:
            print(f"public-repo: {error}", file=sys.stderr)
        return 2
    print("public-repo: validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
