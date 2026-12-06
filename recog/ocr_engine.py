# -*- coding: utf-8 -*-
"""recog/ocr_engine.py —— 文字行识别封装(主责: C 陶谱州)

验证命令(第一次运行同时就是"暖机",会下载模型,可能较慢,属正常):
    python -m recog.ocr_engine assets/test_text.png
期望结果:
    第一次: 下载英文 mobile 识别模型(约 8 MB),然后打印文字与置信度;
    第二次起: 模型走本地缓存,约 8~10 秒加载,单行约 0.7 秒。
    **demo 现场绝不第一次跑。**

数据流(冻结接口):
    B 的 Region["image"](一行图) -> recognize_text(img) -> (文字, 置信度)

为什么默认只做"识别"而不做"检测":
    layout 已经把板书切成一行一行,再跑检测模型纯属浪费。
    PaddleOCR 默认的 server 检测+识别模型在 CPU 上约 50 秒/行;
    TextRecognition + en mobile 模型约 0.7 秒/行。模型名可用
    B2T_OCR_MODEL 覆盖(例如 PP-OCRv5_mobile_rec 支持中英混排)。

版本兼容(联调关键,别删这段逻辑):
    PaddleOCR 3.x TextRecognition: predict -> [{"rec_text":..., "rec_score":...}]
    PaddleOCR 3.x PaddleOCR:      predict -> [{"rec_texts":[...], "rec_scores":[...]}]
    PaddleOCR 2.x PaddleOCR:      ocr(cls=False) -> [[[box, (text, score)], ...]]
"""

from __future__ import annotations

import time

# 模块级单例: 模型加载要几秒~几十秒,整个进程只加载一次
_ocr = None
_ocr_kind = None       # "rec" = 只识别; "paddle" = 完整检测+识别(旧版回退)


def get_ocr():
    """返回文字识别单例(第一次调用会触发模型下载/加载)。

    版面模块已经切好每一行,所以默认用 ``TextRecognition`` 只做识别,
    不再跑检测模型。PaddleOCR 默认的 server 检测+识别模型在 CPU 上
    约 50 秒/行;英文 mobile 识别模型约 0.7 秒/行,更适合本项目的
    行级输入和现场演示。模型可用 ``B2T_OCR_MODEL`` 覆盖。
    """
    global _ocr, _ocr_kind
    if _ocr is None:
        import os

        from config import OCR_MODEL

        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
        model_name = os.environ.get("B2T_OCR_MODEL", OCR_MODEL)
        try:
            # PaddleOCR 3.x: 行图 -> 文字,跳过检测
            from paddleocr import TextRecognition

            _ocr = TextRecognition(model_name=model_name)
            _ocr_kind = "rec"
        except Exception:
            # 旧版没有 TextRecognition,或模型下载失败:回退完整 OCR
            from paddleocr import PaddleOCR

            try:
                # PaddleOCR 3.x 新参数
                _ocr = PaddleOCR(
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=False,
                    enable_mkldnn=False,
                    lang="ch",
                )
            except TypeError:
                # 回退:PaddleOCR 2.x 参数
                _ocr = PaddleOCR(lang="ch", use_angle_cls=False)
            _ocr_kind = "paddle"
    return _ocr


def _parse_3x(out):
    """解析 PaddleOCR 3.x 的 predict 结果 -> (texts, scores)。"""
    texts, scores = [], []
    for item in (out or []):
        rt = None
        rs = None
        try:                       # Result 支持下标访问
            rt, rs = item["rec_texts"], item["rec_scores"]
        except Exception:
            rt = getattr(item, "rec_texts", None)
            rs = getattr(item, "rec_scores", None)
        if rt is None:
            continue
        texts.extend(str(t) for t in rt)
        if rs is not None:
            scores.extend(float(s) for s in rs)
    return texts, scores


def _parse_rec(out):
    """解析 TextRecognition.predict 的结果 -> (texts, scores)。

    3.x 的 TextRecognition 返回 ``[{"rec_text": ..., "rec_score": ...}]``,
    与完整 PaddleOCR 的 ``rec_texts/rec_scores`` 不同。
    """
    texts, scores = [], []
    if isinstance(out, dict):
        out = [out]
    for item in (out or []):
        if isinstance(item, dict):
            text = item.get("rec_text")
            score = item.get("rec_score")
        else:
            text = getattr(item, "rec_text", None)
            score = getattr(item, "rec_score", None)
        if text:
            texts.append(str(text))
            scores.append(float(score) if score is not None else 0.0)
    return texts, scores


def _parse_2x(out):
    """解析 PaddleOCR 2.x 的 ocr 结果 -> (texts, scores)。"""
    texts, scores = [], []
    for line in (out or []):
        for seg in (line or []):
            try:
                texts.append(str(seg[1][0]))
                scores.append(float(seg[1][1]))
            except Exception:
                continue
    return texts, scores


def _run_ocr(ocr, img):
    """统一调用: 有 predict 就用 3.x 的接口,没有 predict 才回退 2.x 的 ocr。

    踩坑记录(2026-11-21,A 评审时发现):
        PaddleOCR 3.x 里 .ocr() 只是 predict 的兼容壳,不接受 cls 参数;
        原先"没识别到文字就回退 2.x"的写法,在空图/空白行上会抛
        TypeError: predict() got an unexpected keyword argument 'cls'。
        空结果是正常情况(blank 行),必须安静返回空列表,不能当成版本问题。
    """
    if _ocr_kind == "rec" and hasattr(ocr, "predict"):
        out = ocr.predict(img)
        # 兼容测试里的假引擎:返回 rec_texts 时仍走完整 OCR 解析
        if out and isinstance(out[0], dict) and "rec_text" in out[0]:
            return _parse_rec(out)
        return _parse_3x(out)
    if hasattr(ocr, "predict"):
        return _parse_3x(ocr.predict(img))
    return _parse_2x(ocr.ocr(img, cls=False))


def recognize_text(img):
    """输入一行图, 返回 (文字, 置信度)。

    img 为 numpy 数组(BGR 或灰度) 或图片路径。TextRecognition 的
    预处理要求三通道,所以灰度图先转 BGR;没有识别到文字返回 ("", 0.0)。
    """
    if getattr(img, "ndim", 3) == 2:
        import cv2

        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    ocr = get_ocr()
    texts, scores = _run_ocr(ocr, img)
    if not texts:
        return "", 0.0
    text = " ".join(t.strip() for t in texts if t.strip())
    conf = sum(scores) / len(scores) if scores else 0.0
    return text, conf


def warm_up() -> float:
    """加载模型并用一张极小图跑一次完整识别,返回耗时(秒)。

    用途: 开发机提前把模型下载/加载完,demo 现场只吃缓存。
    """
    import numpy as np

    t0 = time.time()
    get_ocr()
    dummy = np.full((32, 128, 3), 255, dtype=np.uint8)  # 全白小图
    recognize_text(dummy)
    return time.time() - t0


if __name__ == "__main__":
    import sys

    import cv2

    path = sys.argv[1] if len(sys.argv) > 1 else "assets/test_text.png"
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(path)

    print("正在加载 PaddleOCR 模型(第一次会下载,请耐心)...")
    t0 = time.time()
    get_ocr()
    print(f"模型就绪,加载耗时 {time.time() - t0:.1f}s")

    t0 = time.time()
    text, conf = recognize_text(img)
    print(f"识别耗时 {time.time() - t0:.1f}s")
    print(f"文字: {text}")
    print(f"置信度: {conf:.3f}")
