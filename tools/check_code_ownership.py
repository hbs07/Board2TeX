# -*- coding: utf-8 -*-
"""tools/check_code_ownership.py —— 检查每个代码文件是否都有主讲+互审

用法:
    python tools/check_code_ownership.py

规则:
    1. `docs/03-report/member-guides/代码归属与互审表.md` 必须覆盖仓库里所有 .py 文件;
    2. 主讲/互审必须是 A/B/C/D,且不能是同一人;
    3. 存在未覆盖文件、无效角色、或表中残留已删除文件时返回非零退出码。

有 git 时以 `git ls-files '*.py'` 为准;解压后的代码包没有 .git,
则遍历代码目录(此时不检查"残留条目")。

AI 辅助说明: 见 README「诚信声明」。
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs", "03-report", "member-guides", "代码归属与互审表.md")
ROLES = {"A", "B", "C", "D"}
CODE_DIRS = ["preprocess", "layout", "recog", "compose", "gui",
             "vault", "eval", "tests", "tools"]
TOP_FILES = ["main.py", "config.py"]


def parse_mapping(path: str = DOC) -> dict[str, tuple[str, str]]:
    """从 Markdown 表格解析 {路径: (主讲, 互审)}。"""
    mapping: dict[str, tuple[str, str]] = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) < 3:
                continue
            match = re.match(r"`([^`]+\.py)`", cells[0])
            if not match:
                continue
            mapping[match.group(1)] = (cells[1].upper(), cells[2].upper())
    return mapping


def _has_git() -> bool:
    return os.path.isdir(os.path.join(ROOT, ".git"))


def _git_files() -> list[str]:
    if not _has_git():
        return []
    files: list[str] = []
    for args in (["git", "ls-files", "*.py"],
                 ["git", "ls-files", "--others", "--exclude-standard", "*.py"]):
        try:
            out = subprocess.run(
                args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8"
            ).stdout
        except Exception:
            continue
        files.extend(line for line in out.splitlines() if line.endswith(".py"))
    return files


def _walk_files() -> list[str]:
    files: list[str] = list(TOP_FILES)
    for base in CODE_DIRS:
        for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, base)):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for name in filenames:
                if name.endswith(".py"):
                    files.append(
                        os.path.relpath(os.path.join(dirpath, name), ROOT)
                        .replace("\\", "/")
                    )
    return files


def list_code_files() -> list[str]:
    return sorted(_git_files() or _walk_files())


def check() -> dict:
    mapping = parse_mapping()
    files = list_code_files()
    missing = [f for f in files if f not in mapping]
    stale = [p for p in mapping if p not in files] if _has_git() else []
    invalid = [
        (path, owner, reviewer)
        for path, (owner, reviewer) in mapping.items()
        if owner not in ROLES or reviewer not in ROLES or owner == reviewer
    ]
    return {
        "total": len(files),
        "mapped": len(mapping),
        "missing": sorted(missing),
        "stale": sorted(stale),
        "invalid": sorted(invalid),
    }


def main() -> int:
    result = check()
    print(f"代码文件: {result['total']} | 表中条目: {result['mapped']}")

    if result["missing"]:
        print("\n[FAIL] 未分配主讲/互审的文件:")
        for path in result["missing"]:
            print("  -", path)
    if result["stale"]:
        print("\n[FAIL] 表中存在但仓库里已没有的文件:")
        for path in result["stale"]:
            print("  -", path)
    if result["invalid"]:
        print("\n[FAIL] 角色无效(必须是 A/B/C/D 且主讲≠互审):")
        for path, owner, reviewer in result["invalid"]:
            print(f"  - {path}: {owner} / {reviewer}")

    if result["missing"] or result["stale"] or result["invalid"]:
        return 1
    print("[OK] 每个代码文件都有主讲和互审")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
