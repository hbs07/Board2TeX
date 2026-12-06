# -*- coding: utf-8 -*-
"""tests/test_contracts.py —— 冻结接口的契约测试(维护: A 胡秉善)

跑法:
    python -m pytest -q

这些测试只回答一个问题:**改实现时,有没有把冻结接口改坏?**
所以只查字段名、类型、取值边界,不查算法效果(效果由各人的单测和
tests/test_acceptance.py 管)。

红了怎么办:
    1. 看断言信息里是哪个接口;
    2. 对照《分工_X_….md》的"冻结接口"一节;
    3. 确实需要改接口时,由 A 统一改「生产代码 + 分工文档 + 本文件」三处,
       并在群里通知全组,不允许单人直接改。

"""

from __future__ import annotations

import os

import numpy as np
import pytest

from compose.builder import build_body, compose_document, merge_documents
from config import MAX_SIDE
from layout.pipeline import analyze_layout
from main import pipeline
from preprocess.pipeline import load_image, preprocess

SAMPLE = os.path.join("assets", "test_text.png")

REGION_KEYS = {"bbox", "type", "order", "image", "confidence"}
BLOCK_KEYS = {"order", "type", "content", "latex", "confidence", "bbox"}


# ---------------------------------------------------------------- 公共断言


def _assert_region(r: dict) -> None:
    """校验一个 Region 是否满足冻结结构。"""
    assert isinstance(r, dict), "Region 必须是 dict"
    assert set(r) == REGION_KEYS, f"Region 字段不对: {sorted(r)}"
    x, y, w, h = r["bbox"]
    assert all(isinstance(v, (int, np.integer)) for v in (x, y, w, h)), "bbox 必须是 4 个整数"
    assert w > 0 and h > 0, f"bbox 宽高必须为正: {r['bbox']}"
    assert r["type"] in ("text", "formula"), f"type 只能是 text/formula: {r['type']}"
    assert isinstance(r["order"], (int, np.integer)), "order 必须是整数"
    assert isinstance(r["image"], np.ndarray), "image 必须是 ndarray"
    assert 0.0 <= float(r["confidence"]) <= 1.0, "confidence 必须在 0~1"


def _assert_block(b: dict) -> None:
    """校验一个 Block 是否满足冻结结构。"""
    assert isinstance(b, dict), "Block 必须是 dict"
    assert set(b) == BLOCK_KEYS, f"Block 字段不对: {sorted(b)}"
    assert b["type"] in ("text", "formula"), f"type 只能是 text/formula: {b['type']}"
    assert isinstance(b["order"], (int, np.integer)), "order 必须是整数"
    assert isinstance(b["content"], str), "content 必须是 str"
    assert isinstance(b["latex"], str), "latex 必须是 str"
    assert 0.0 <= float(b["confidence"]) <= 1.0, "confidence 必须在 0~1"
    x, y, w, h = b["bbox"]
    assert all(isinstance(v, (int, np.integer)) for v in (x, y, w, h)), "bbox 必须是 4 个整数"


def _two_line_binary() -> np.ndarray:
    """人造二值图:两条白色横带(字=白),不依赖任何模型。"""
    img = np.zeros((120, 300), np.uint8)
    img[20:50, 30:270] = 255
    img[80:110, 30:270] = 255
    return img


def _fake_regions() -> list[dict]:
    """人造 Region 列表,用来单独测 compose,不经过 B。"""
    return [
        {"bbox": (10, 10, 100, 30), "type": "text", "order": 0,
         "image": np.zeros((30, 100), np.uint8), "confidence": 0.9},
        {"bbox": (10, 50, 100, 40), "type": "formula", "order": 1,
         "image": np.zeros((40, 100), np.uint8), "confidence": 0.8},
    ]


# ---------------------------------------------------------------- 图像入口(A)


def test_load_image_returns_bgr_and_respects_max_side() -> None:
    img = load_image(SAMPLE)
    assert isinstance(img, np.ndarray)
    assert img.dtype == np.uint8
    assert img.ndim == 3 and img.shape[2] == 3, "必须是 BGR 三通道"
    assert max(img.shape[:2]) <= MAX_SIDE, f"长边超过 MAX_SIDE={MAX_SIDE}"


def test_load_image_raises_on_missing_file() -> None:
    with pytest.raises(FileNotFoundError):
        load_image(os.path.join("assets", "__不存在__.png"))


def test_preprocess_returns_binary_and_bgr() -> None:
    pre = preprocess(SAMPLE)
    assert set(pre) == {"binary", "bgr"}, f"pre 字段不对: {sorted(pre)}"
    # 冻结契约: binary 必须是单通道(H, W);三通道会让 layout 的投影计算出错
    assert pre["binary"].ndim == 2, f"binary 应为 (H, W),实际 {pre['binary'].shape}"
    assert pre["binary"].dtype == np.uint8
    assert pre["bgr"].ndim == 3 and pre["bgr"].shape[2] == 3


# ---------------------------------------------------------------- 版面(B)


def test_analyze_layout_returns_valid_regions() -> None:
    regions = analyze_layout(_two_line_binary())
    assert isinstance(regions, list), "analyze_layout 必须返回 list"
    for r in regions:
        _assert_region(r)
    assert [r["order"] for r in regions] == list(range(len(regions))), \
        "order 必须是从 0 开始连续递增"


def test_split_lines_keeps_dense_document_rows() -> None:
    """打印文档的行高可能只有 20px,不能按大板书的 28px 阈值整行丢掉。"""
    from layout.segment import split_lines

    img = np.zeros((90, 240), np.uint8)
    img[10:30, 20:220] = 255
    img[50:70, 20:220] = 255
    assert split_lines(img) == [(10, 30), (50, 70)]


# ---------------------------------------------------------------- 合成(C)


def test_compose_document_returns_blocks_and_tex_source(monkeypatch) -> None:
    # 不加载识别模型:把 recognize 换成假函数,只测"Region -> Block -> tex"的拼装
    import recog.engine as engine

    def fake_recognize(region):
        return {
            "order": region["order"],
            "type": region["type"],
            "content": "x",
            "latex": "x",
            "confidence": 0.9,
            "bbox": region["bbox"],
        }

    monkeypatch.setattr(engine, "recognize", fake_recognize)

    doc = compose_document(_fake_regions())
    assert set(doc) == {"blocks", "tex_source"}, f"Document 字段不对: {sorted(doc)}"
    assert len(doc["blocks"]) == 2, "一个 Region 必须对应一个 Block"
    for b in doc["blocks"]:
        _assert_block(b)
    assert [b["order"] for b in doc["blocks"]] == [0, 1], "blocks 必须保持 Region 的顺序"

    tex = doc["tex_source"]
    assert r"\documentclass" in tex, "tex_source 必须包含完整模板头"
    assert r"\begin{document}" in tex and r"\end{document}" in tex
    assert "% BODY" not in tex, "模板占位符 % BODY 必须被替换掉"


def test_build_body_returns_string() -> None:
    assert isinstance(build_body([]), str)


def test_merge_documents_orders_and_page_breaks() -> None:
    """多张图合并: order 连续重编号,非空页之间插一张 \\newpage。"""
    def make_doc(n: int) -> dict:
        return {
            "blocks": [
                {"order": i, "type": "text", "content": f"t{i}",
                 "latex": f"t{i}", "confidence": 0.9, "bbox": (0, 0, 1, 1)}
                for i in range(n)
            ],
            "tex_source": "",
        }

    merged, sizes = merge_documents([make_doc(2), make_doc(1), make_doc(0)])

    assert sizes == [2, 1, 0], "每张图贡献的 Block 数要保留(含 0)"
    assert [b["order"] for b in merged["blocks"]] == [0, 1, 2]
    assert merged["tex_source"].count("\\newpage") == 1, "两个非空页之间应只有一个分页符"
    assert r"\begin{document}" in merged["tex_source"]


def test_reorder_pages_renumbers_blocks() -> None:
    """调整页顺序: 页大小跟着走,block 的 order 重新从 0 连续编号。"""
    from compose.builder import reorder_pages

    blocks = [
        {"order": i, "type": "text", "content": f"t{i}",
         "latex": f"t{i}", "confidence": 0.9, "bbox": (0, 0, 1, 1)}
        for i in range(3)                    # 页1: t0,t1;页2: t2
    ]
    new_blocks, new_sizes = reorder_pages(blocks, [2, 1], [1, 0])

    assert new_sizes == [1, 2]
    assert [b["order"] for b in new_blocks] == [0, 1, 2]
    assert [b["content"] for b in new_blocks] == ["t2", "t0", "t1"]


def test_append_documents_keeps_existing_blocks() -> None:
    """追加导入: 已有 blocks 原样保留(含手工改动),新页接在末尾。"""
    from compose.builder import append_documents

    existing = [
        {"order": i, "type": "text", "content": f"t{i}",
         "latex": f"edited{i}", "confidence": 0.9, "bbox": (0, 0, 1, 1)}
        for i in range(2)
    ]
    new_doc = {
        "blocks": [{"order": 0, "type": "text", "content": "t2",
                    "latex": "t2", "confidence": 0.9, "bbox": (0, 0, 1, 1)}],
        "tex_source": "",
    }
    blocks, sizes = append_documents(existing, [2], [new_doc])

    assert sizes == [2, 1]
    assert [b["order"] for b in blocks] == [0, 1, 2]
    assert blocks[0]["latex"] == "edited0", "已有内容不能被覆盖"
    assert blocks[2]["content"] == "t2"


def test_move_block_within_and_across_pages() -> None:
    """行内上移/下移: 页内移动不改页大小;跨页移动要把计数挪过去。"""
    from compose.builder import move_block

    blocks = [
        {"order": i, "type": "text", "content": f"t{i}",
         "latex": f"t{i}", "confidence": 0.9, "bbox": (0, 0, 1, 1)}
        for i in range(3)                    # 页1: t0,t1;页2: t2
    ]

    # 页内: t0 与 t1 交换,页大小不变
    moved, sizes = move_block(blocks, [2, 1], 0, 1)
    assert [b["content"] for b in moved] == ["t1", "t0", "t2"]
    assert sizes == [2, 1]

    # 跨页: t1 下移到页2,页大小变成 [1, 2]
    moved, sizes = move_block(blocks, [2, 1], 1, 1)
    assert [b["content"] for b in moved] == ["t0", "t2", "t1"]
    assert sizes == [1, 2]
    assert [b["order"] for b in moved] == [0, 1, 2]

    # 边界: 第一行上移是无效操作
    same, sizes = move_block(blocks, [2, 1], 0, -1)
    assert [b["content"] for b in same] == ["t0", "t1", "t2"]
    assert sizes == [2, 1]


def test_delete_block_updates_orders_and_pages() -> None:
    """删除整行: order 连续重排;页大小减一;空页从多页文档移除。"""
    from compose.builder import delete_block

    def make():
        return [
            {"order": i, "type": "text", "content": f"t{i}",
             "latex": f"t{i}", "confidence": 0.9, "bbox": (0, 0, 1, 1)}
            for i in range(3)                 # 页1: t0,t1;页2: t2
        ]

    blocks, sizes = delete_block(make(), [2, 1], 1)
    assert [b["content"] for b in blocks] == ["t0", "t2"]
    assert [b["order"] for b in blocks] == [0, 1]
    assert sizes == [1, 1]

    # 删掉页2唯一一行: 空页被移除
    blocks, sizes = delete_block(make(), [2, 1], 2)
    assert [b["content"] for b in blocks] == ["t0", "t1"]
    assert sizes == [2]


def test_merge_row_same_page_and_cross_page() -> None:
    """两行合并: 同页页大小 -1;跨页只让源页 -1。"""
    from compose.builder import merge_row

    def make():
        return [
            {"order": i, "type": "text", "content": f"t{i}",
             "latex": f"t{i}", "confidence": 0.9, "bbox": (0, 0, 1, 1)}
            for i in range(3)                 # 页1: t0,t1;页2: t2
        ]

    merged, sizes = merge_row(make(), [2, 1], 1)      # t1 并入 t0
    assert sizes == [1, 1]
    assert [b["latex"] for b in merged] == ["t0 t1", "t2"]
    assert [b["order"] for b in merged] == [0, 1]

    merged, sizes = merge_row(make(), [2, 1], 2)      # t2 跨页并入 t1
    assert sizes == [2, 0], "跨页合并后,源页被清空"
    assert [b["latex"] for b in merged] == ["t0", "t1 t2"]


def test_merge_row_mixed_types_becomes_text() -> None:
    """文字 + 公式合并: 统一成 text,公式用行内 $...$ 包起来。"""
    from compose.builder import merge_row

    blocks = [
        {"order": 0, "type": "formula", "content": "x", "latex": "x",
         "confidence": 0.8, "bbox": (0, 0, 1, 1)},
        {"order": 1, "type": "text", "content": "is one", "latex": "is one",
         "confidence": 0.9, "bbox": (0, 0, 1, 1)},
    ]
    merged, _sizes = merge_row(blocks, [2], 1)
    assert merged[0]["type"] == "text"
    assert merged[0]["latex"] == "$x$ is one"


def test_merge_page_removes_break() -> None:
    """两页合并: 页大小相加,只剩一页。"""
    from compose.builder import merge_page

    blocks = [
        {"order": i, "type": "text", "content": f"t{i}",
         "latex": f"t{i}", "confidence": 0.9, "bbox": (0, 0, 1, 1)}
        for i in range(3)
    ]
    merged, sizes = merge_page(blocks, [2, 1], 1)
    assert sizes == [3]
    assert [b["content"] for b in merged] == ["t0", "t1", "t2"]
    assert [b["order"] for b in merged] == [0, 1, 2]


def test_split_page_at_arbitrary_row() -> None:
    """任意行前分页: 页大小在该行处一分为二;页首分页是无效操作。"""
    from compose.builder import split_page_at

    blocks = [
        {"order": i, "type": "text", "content": f"t{i}",
         "latex": f"t{i}", "confidence": 0.9, "bbox": (0, 0, 1, 1)}
        for i in range(4)
    ]

    _blocks, sizes = split_page_at(blocks, [4], 2)
    assert sizes == [2, 2]

    _blocks, sizes = split_page_at(blocks, [2, 2], 3)
    assert sizes == [2, 1, 1]

    _blocks, sizes = split_page_at(blocks, [4], 0)
    assert sizes == [4], "页首分页没有意义"


# ---------------------------------------------------------------- 识别(C)


class _FakeOcr3:
    """假 3.x 引擎: predict 返回空结果,且 .ocr() 一旦被调用就抛错。

    用来复现"空图被误判成 2.x 版本"的坑,不需要真的加载模型(快)。
    """

    def predict(self, img):
        return [{"rec_texts": [], "rec_scores": []}]

    def ocr(self, img, cls=False):
        raise TypeError("predict() got an unexpected keyword argument 'cls'")


def test_blank_region_returns_empty_text(monkeypatch) -> None:
    from recog import ocr_engine

    monkeypatch.setattr(ocr_engine, "_ocr", _FakeOcr3())
    text, conf = ocr_engine.recognize_text(np.zeros((20, 100, 3), np.uint8))
    assert (text, conf) == ("", 0.0), "空白行必须安静返回空结果,不能回退 2.x 而崩"


def test_parse_text_recognition_result() -> None:
    """TextRecognition 返回 rec_text/rec_score(不是 rec_texts)。"""
    from recog.ocr_engine import _parse_rec

    texts, scores = _parse_rec([
        {"rec_text": "Derivative Rules", "rec_score": 0.99},
        {"rec_text": "", "rec_score": 0.0},
    ])
    assert texts == ["Derivative Rules"]
    assert scores == [0.99]


# ---------------------------------------------------------------- 导出(A)


def test_export_tex_writes_utf8(tmp_path) -> None:
    from gui.exporter import export_tex

    doc = compose_document([])
    doc["tex_source"] += "\n% 中文注释: 编码测试\n"
    path = tmp_path / "out.tex"
    export_tex(doc, str(path))

    text = path.read_text(encoding="utf-8")
    assert text.startswith("\\documentclass")
    assert "中文注释" in text, "必须用 UTF-8 写入,否则中文/公式会乱码"


def test_compile_pdf_fails_fast_without_xelatex(monkeypatch) -> None:
    from gui import exporter

    monkeypatch.setattr(exporter, "has_xelatex", lambda: False)
    with pytest.raises(RuntimeError, match="xelatex"):
        exporter.compile_pdf("whatever.tex", ".")


def test_exporter_does_not_import_pyqt() -> None:
    """exporter 必须能被纯命令行环境 import(设计约束,见文件头)。"""
    import subprocess
    import sys

    code = "import sys, gui.exporter; assert 'PyQt5' not in sys.modules"
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc = subprocess.run([sys.executable, "-c", code],
                          capture_output=True, text=True, cwd=root)
    assert proc.returncode == 0, proc.stderr


# ---------------------------------------------------------------- 一条龙(A)


@pytest.mark.slow
def test_pipeline_end_to_end_types() -> None:
    """真跑一条龙(会加载两个模型,默认跳过)。"""
    pre, regions, doc = pipeline(SAMPLE)
    assert set(pre) == {"binary", "bgr"}
    assert isinstance(regions, list)
    assert set(doc) == {"blocks", "tex_source"}
    assert len(doc["blocks"]) == len(regions), "blocks 与 regions 必须一一对应"
