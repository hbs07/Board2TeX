# -*- coding: utf-8 -*-
"""tools/make_code_zip.py —— 生成课程提交用的代码 zip(维护: A 胡秉善)

用法:
    python tools/make_code_zip.py [输出路径]

默认产物:
    final/02_code/Board2TeX_code.zip

打包原则:
    只放"能复现项目"的源码/测试/工具/样例, 不放虚拟环境、运行产物、
    本地密钥(vlm.local.json)。解压后按 README 装依赖即可跑。

AI 辅助说明: 见 README「诚信声明」。
"""

from __future__ import annotations

import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(ROOT, "final", "02_code", "Board2TeX_code.zip")

INCLUDE_DIRS = ["preprocess", "layout", "recog", "compose", "gui",
                "vault", "eval", "tests", "tools", "assets"]
INCLUDE_FILES = ["main.py", "config.py", "requirements.txt", "README.md",
                 "pytest.ini", ".gitignore",
                 "final/04_member_guides/代码归属与互审表.md"]

EXCLUDE_DIRS = {"__pycache__", ".pytest_cache", ".venv_b2t", ".venv",
                "data", "example", "final"}
EXCLUDE_SUFFIX = {".pyc", ".pyo", ".db", ".sqlite", ".zip", ".exe"}
EXCLUDE_NAMES = {"vlm.local.json", "board2tex.db"}


def _should_skip(path: str) -> bool:
    name = os.path.basename(path)
    if name in EXCLUDE_NAMES:
        return True
    if os.path.splitext(name)[1].lower() in EXCLUDE_SUFFIX:
        return True
    return False


def _iter_files():
    for name in INCLUDE_FILES:
        path = os.path.join(ROOT, name)
        if os.path.isfile(path):
            yield path
    for directory in INCLUDE_DIRS:
        base = os.path.join(ROOT, directory)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
            for filename in filenames:
                path = os.path.join(dirpath, filename)
                if not _should_skip(path):
                    yield path


def main() -> int:
    out = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out):
        os.remove(out)

    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in _iter_files():
            arcname = os.path.relpath(path, ROOT).replace("\\", "/")
            zf.write(path, arcname)
            count += 1

    size_mb = os.path.getsize(out) / 1024 / 1024
    print(f"已生成 {out}")
    print(f"{count} 个文件, {size_mb:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
