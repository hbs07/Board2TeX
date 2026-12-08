# -*- coding: utf-8 -*-
"""tools/make_code_zip.py —— 生成课程提交用的核心代码 zip（维护: A 胡秉善）

用法:
    python tools/make_code_zip.py [输出路径]

默认产物:
    final/02_Source_Code/Team01_Source_Code.zip

课程要求（Team Project Criteria）:
    "Only need to submit the core code, no dataset, results..."
    因此只打包源码与运行说明，不放 assets/、data/、docs/、tests/、tools/。

解压后按 README.md 安装依赖并运行。

"""

from __future__ import annotations

import ast
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(ROOT, "final", "02_Source_Code",
                           "Team01_Source_Code.zip")

# 核心代码目录（不含 tests/tools/assets/docs）
INCLUDE_DIRS = ["preprocess", "layout", "recog", "compose", "gui",
                "vault", "eval"]
INCLUDE_FILES = ["main.py", "config.py", "requirements.txt"]
EXAMPLE_FILES = [
    "example/test_local.png",
    "example/test_ai1.jpg",
    "example/test_ai2.jpg",
]

EXCLUDE_DIRS = {"__pycache__", ".pytest_cache", ".venv_b2t", ".venv",
                "data", "example", "final"}
EXCLUDE_SUFFIX = {".pyc", ".pyo", ".db", ".sqlite", ".zip", ".exe", ".csv"}
EXCLUDE_NAMES = {"vlm.local.json", "board2tex.db"}

ZIP_README = """# Board2TeX — core source code

Whiteboard photo → compilable LaTeX (image preprocessing, layout analysis,
OCR/formula recognition, LaTeX composition, desktop GUI, notes, evaluation).

## Structure

    main.py            pipeline() and CLI
    config.py          global constants
    preprocess/        image loading, CLAHE, Otsu, cropping
    layout/            line segmentation and text/formula classification
    recog/             PaddleOCR / pix2tex wrappers, LaTeX escaping, optional VLM
    compose/           template and Block -> LaTeX
    gui/               PyQt5 GUI, live preview, export, notes dialog
    vault/             SQLite notes
    eval/              metrics and evaluation entry
    example/           sample images for local / AI recognition

## Requirements

Python 3.12; install dependencies:

    pip install -r requirements.txt

PDF export needs xelatex (TeX Live / MiKTeX); live preview also uses pdftoppm
(usually included with TeX Live).

## Run

    python main.py example/test_local.png data/exports
    # result.tex, and result.pdf if xelatex is available

    python -m gui.main_window
    # For AI recognition, import example/test_ai1.jpg and example/test_ai2.jpg
    # and choose Engine = AI (or Auto with an API key).

## Notes

- Per course requirement, this package contains core code only:
  no evaluation datasets, results, tests or documentation. The three small
  demo images under `example/` are included so the run instructions work.
- For submission readability, inline comments and module/class docstrings are
  removed; each function keeps a one-line docstring describing its purpose.
- The GUI toolbar has an Engine selector: Auto / Local / AI.
  Auto uses AI when an API key is configured, otherwise local; Local forces
  PaddleOCR + pix2tex; AI forces the vision model.
- Local recognition runs in a background thread, so the window stays responsive
  while models load. Text uses the English mobile OCR model (about 0.7 s/line);
  the pix2tex formula model may take about 1 min on its first cold start, then
  about 2 s. Override the OCR model with B2T_OCR_MODEL if needed.
- AI recognition (handwriting / two-column) is optional and needs:
      B2T_VLM_API_KEY, B2T_VLM_BASE_URL, B2T_VLM_MODEL
  A school API key can be requested at:
      https://hpc.westlake.edu.cn/#/ai-campus
  It uploads each page and adds remote-inference latency (about 10 s for an
  11-line board); choose Local for printed boards or offline demos.
- Never commit API keys; keep them in environment variables.
"""


def _should_skip(path: str) -> bool:
    name = os.path.basename(path)
    if name in EXCLUDE_NAMES:
        return True
    if os.path.splitext(name)[1].lower() in EXCLUDE_SUFFIX:
        return True
    return False


def _iter_files():
    for name in INCLUDE_FILES + EXAMPLE_FILES:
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


def _first_doc_line(value: str) -> str:
    """取 docstring 的第一行非空文字，作为函数作用说明。"""
    for line in value.splitlines():
        line = line.strip()
        if line:
            return line
    return ""


def _strip_docstring(node: ast.AST, keep_first_line: bool) -> None:
    """删除类/模块 docstring；函数只保留第一行作用说明。"""
    body = getattr(node, "body", None)
    if not body:
        return
    first = body[0]
    if not (isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)):
        return

    if keep_first_line:
        line = _first_doc_line(first.value.value)
        if line:
            first.value.value = line
        else:
            del body[0]
    else:
        del body[0]

    if not body:
        body.append(ast.Pass())


def _compact_python(source: str, filename: str) -> str:
    """去掉注释和大部分 docstring，只保留函数首行作用说明。"""
    tree = ast.parse(source, filename=filename)
    _strip_docstring(tree, keep_first_line=False)       # 模块说明删掉

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            _strip_docstring(node, keep_first_line=True)
        elif isinstance(node, ast.ClassDef):
            _strip_docstring(node, keep_first_line=False)

    ast.fix_missing_locations(tree)
    return ast.unparse(tree) + "\n"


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
            if path.endswith(".py"):
                with open(path, encoding="utf-8") as fh:
                    source = fh.read()
                zf.writestr(arcname, _compact_python(source, path))
            else:
                zf.write(path, arcname)
            count += 1
        zf.writestr("README.md", ZIP_README)
        count += 1

    size_mb = os.path.getsize(out) / 1024 / 1024
    print(f"已生成 {out}")
    print(f"{count} 个文件, {size_mb:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
