# -*- coding: utf-8 -*-
"""全局常量:路径、阈值集中于此,全组只改这里。"""

import os

MAX_SIDE = 1600          # 图片缩放长边
TEXT_CONF_THRESHOLD = 0.85   # 文字低置信度标红阈值

# 本地文字识别模型(只做识别,不做检测:版面模块已经切好行了)。
# en_* 是英文 mobile 模型,CPU 上约 0.7s/行;server 模型在 CPU 上约 50s/行。
OCR_MODEL = os.environ.get("B2T_OCR_MODEL", "en_PP-OCRv5_mobile_rec")

DATA_DIR = "data"
RAW_DIR = "data/raw"
LAYOUT_DIR = "data/layout"
