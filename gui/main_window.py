# -*- coding: utf-8 -*-
"""gui/main_window.py —— 主窗口框架(主责: A 胡秉善;控件逻辑: D 李若宸)

验证命令(会弹出窗口,人工确认):
    python -m gui.main_window
期望结果:
    窗口打开:左侧"识别结果"编辑区 + 右侧"编译预览"实时预览;
    顶部按钮: 导入图片 / 追加图片 / 查看原图 / 调整顺序 / 再次识别 /
    导出 .tex / 导出 PDF / 存入笔记 / 笔记。

布局(2026-11-21 调整):
    - 主区域两栏各占一半: 左=编辑区,右=实时预览;
    - 原图不常驻,点「查看原图」弹窗查看(可缩放);
    - self.editor_area / self.editor_layout : 编辑区容器,show_blocks() 往里加行;
    - self.doc / self.pre / self.regions : 识别结果(数据结构见冻结接口)。

编辑区实现:
    1. show_blocks(): 把 self.doc["blocks"] 渲染成一行一个输入框,低置信度标红;
    2. _on_block_edited(): 输入框改动实时写回 block["latex"],并触发右侧预览;
    3. 导出前统一 _rebuild_tex(),保证导出的是改过的版本;
    4. 笔记: 存入/新建/追加/预览/删除,数据库在 vault/board2tex.db。
"""

from __future__ import annotations

import os
import re
import threading
import time

import numpy as np

# 必须先于 PyQt5 导入(原因见 gui/torch_preload.py 的说明与实测记录)
from gui import torch_preload  # noqa: F401

# PaddleX 的全局上下文必须在主线程、且在 PyQt5 之前初始化。
# 否则在 QThread 里首次创建 TextRecognition 会报
# "PDX has already been initialized. Reinitialization is not supported."
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
try:
    import paddleocr  # noqa: F401
except Exception:
    pass

from PyQt5.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QIcon, QImage, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QScrollArea, QSplitter, QVBoxLayout, QWidget,
)

from config import TEXT_CONF_THRESHOLD
from gui.exporter import compile_pdf, has_xelatex
from gui.preview_pane import PreviewPane
from main import pipeline
from preprocess.pipeline import load_image


def _icon_path() -> str:
    """项目图标(窗口/快捷方式共用)。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "assets", "board2tex.ico")


def _natural_key(path: str):
    """按文件名自然排序: board_2 排在 board_10 前面(Windows 多选顺序不可靠)。"""
    name = os.path.basename(path).lower()
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", name)]


def ndarray_to_qpixmap(img):
    """numpy 图(2D 灰度或 3D BGR) -> QPixmap。

    注意 .copy():QImage 只引用 numpy 内存,数组被回收就会花屏,
    必须 copy() 拷贝一份——这是分工文档反复强调的坑,别删。
    """
    if img.ndim == 2:
        h, w = img.shape
        qimg = QImage(img.data, w, h, w, QImage.Format_Grayscale8)
    else:
        rgb = np.ascontiguousarray(img[:, :, ::-1])  # BGR -> RGB 且保证内存连续
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


class _LocalRecognitionWorker(QObject):
    """后台跑本地流水线,避免模型加载/推理卡住 Qt 主线程。

    用普通 Python 线程而不是 QThread:QThread 对象在模型(Paddle/Torch)
    加载后销毁会导致 Windows 进程退出时 0xC0000409;普通线程实测正常。
    """

    progress = pyqtSignal(str)
    succeeded = pyqtSignal(object)      # (pres, regions_all, docs)
    failed = pyqtSignal(str, str)       # (图片名, 错误信息)
    done = pyqtSignal()

    def __init__(self, paths: list[str], parent=None):
        super().__init__(parent)
        self._paths = list(paths)
        self._thread = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def join(self, timeout: float = 1.0) -> None:
        if self._thread is not None:
            self._thread.join(timeout=timeout)

    def _run(self) -> None:
        pres, regions_all, docs = [], [], []
        total = len(self._paths)
        try:
            for index, path in enumerate(self._paths, 1):
                self.progress.emit(
                    f"Recognizing {index}/{total}: {os.path.basename(path)} "
                    f"(first run can take ~1 min; UI stays responsive)…"
                )
                try:
                    pre, regions, doc = pipeline(path)
                except Exception as exc:
                    self.failed.emit(
                        os.path.basename(path),
                        f"{type(exc).__name__}: {exc}",
                    )
                    return
                pres.append(pre)
                regions_all.extend(regions)
                docs.append(doc)
            self.succeeded.emit((pres, regions_all, docs))
        finally:
            self.done.emit()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Board2TeX · Whiteboard to LaTeX")
        self.setWindowIcon(QIcon(_icon_path()))
        self.resize(1440, 860)
        self.setMinimumSize(1200, 680)

        # ---- 识别结果状态(冻结接口的数据在这里流转) ----
        self.image_paths: list[str] = []   # 导入的多张板书(已按文件名排序)
        self.pre: dict | None = None       # 第一张的 {"binary", "bgr"}
        self.regions: list[dict] = []      # 所有图的 layout 输出(合并)
        self.doc: dict | None = None       # 合并后的 {"blocks", "tex_source"}
        self._page_sizes: list[int] = []   # 每页贡献多少 Block(分页依据)
        self._page_labels: list[str] = []  # 每页的名字(合并页后可能是 "a + b")
        self._undo_stack: list[tuple] = [] # 合并/分页前的快照
        self._undo_btn = None
        self.block_edits: dict[int, QLineEdit] = {}   # order -> 编辑框
        self._db = None                    # 笔记库连接(懒加载)
        self._image_pixmaps: list[QPixmap] = []       # 原图,供「查看原图」使用
        self._recognition_worker = None     # 本地识别后台线程
        self._pending_append = False
        self._pending_paths: list[str] = []
        self._pending_before = 0

        self._build_ui()

    # ------------------------------------------------------------------
    # 界面搭建(A)
    # ------------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(22, 16, 22, 10)
        root.setSpacing(14)

        # ---- 顶部标题区 ----
        header = QHBoxLayout()
        header.setSpacing(8)

        title = QLabel("Board2TeX")
        title.setObjectName("appTitle")
        badge = QLabel("MVP")
        badge.setObjectName("badge")
        subtitle = QLabel("Whiteboard photos → compilable LaTeX · 板书照片 → LaTeX")
        subtitle.setObjectName("appSubtitle")

        header.addWidget(title)
        header.addWidget(badge)
        header.addSpacing(10)
        header.addWidget(subtitle)
        header.addStretch()

        engine_label = QLabel("Engine")
        engine_label.setObjectName("engineLabel")
        self.engine_combo = QComboBox()
        self.engine_combo.addItems(["Auto", "Local", "AI"])
        self.engine_combo.setCurrentIndex(0)
        self.engine_combo.setFixedWidth(88)
        self.engine_combo.setCursor(Qt.PointingHandCursor)
        self.engine_combo.setToolTip(
            "Auto: AI if API is configured, else local / 自动\n"
            "Local: PaddleOCR + pix2tex, offline and faster / 本地\n"
            "AI: vision model, needs API and takes longer / AI"
        )
        header.addWidget(engine_label)
        header.addWidget(self.engine_combo)
        root.addLayout(header)

        # ---- 按钮行 ----
        # 每种按钮的"角色": primary=主操作, accent=次强调, 空=普通
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        for text, slot, role, tip in [
            ("Import", self.on_import, "", "Import images (replace current) / 重新导入"),
            ("Add Images", self.on_add_images, "", "Append photos; only new ones are recognized / 追加图片"),
            ("View Source", self.on_view_image, "", "View original photo(s), zoomable / 查看原图"),
            ("Crop", self.on_crop, "", "Crop / correct perspective of a page / 裁剪并矫正"),
            ("Reorder", self.on_reorder_images, "", "Reorder pages / 调整页顺序"),
            ("Undo", self._undo, "", "Undo last merge / page break / delete / 撤销"),
            ("Recognize", self.on_recognize, "primary", "Recognize with the selected engine / 按所选引擎识别"),
            ("Export .tex", self.on_export_tex, "", "Export LaTeX source / 导出 .tex"),
            ("Export PDF", self.on_export_pdf, "accent", "Compile with xelatex / 导出 PDF"),
            ("Save to Note", self.on_save_note, "", "Append current document to a note / 存入笔记"),
            ("Notes", self.on_show_notes, "", "Create / preview / delete notes / 笔记"),
        ]:
            btn = QPushButton(text)
            if role:
                btn.setProperty("class", role)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(tip)
            if text == "Undo":
                self._undo_btn = btn
                btn.setEnabled(False)
            btn.clicked.connect(slot)
            btn_row.addWidget(btn)
        btn_row.addStretch()
        root.addLayout(btn_row)

        # ---- 左卡片: 编辑区(占一半) ----
        right_card = QFrame()
        right_card.setObjectName("card")
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(14, 12, 14, 14)
        right_layout.setSpacing(8)

        right_title = QLabel("Recognition · editable")
        right_title.setObjectName("cardTitle")
        self.right_title = right_title
        right_layout.addWidget(right_title)

        self.editor_area = QScrollArea()
        self.editor_area.setObjectName("editorScroll")
        self.editor_area.setWidgetResizable(True)
        self.editor_area.setFrameShape(QFrame.NoFrame)

        editor_host = QWidget()
        editor_host.setObjectName("editorHost")
        self.editor_layout = QVBoxLayout(editor_host)
        self.editor_layout.setContentsMargins(0, 0, 6, 0)
        self.editor_layout.setSpacing(8)
        self.editor_layout.setAlignment(Qt.AlignTop)

        self._editor_hint = QLabel(
            "Recognition results appear here, one row per line.\n"
            "Edit freely — preview updates automatically.\n"
            "识别结果会显示在这里,一行一个输入框。"
        )
        self._editor_hint.setObjectName("legend")
        self._editor_hint.setWordWrap(True)
        self.editor_layout.addWidget(self._editor_hint)
        self.editor_area.setWidget(editor_host)
        right_layout.addWidget(self.editor_area, 1)

        # ---- 右卡片: 实时编译预览(占一半) ----
        self.preview_pane = PreviewPane(self, on_open=self.on_preview)
        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(10)
        splitter.addWidget(right_card)
        splitter.addWidget(self.preview_pane)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([700, 700])
        root.addWidget(splitter, 1)

        self._add_card_shadow(right_card)

        self.statusBar().showMessage("Ready")

        # 状态栏右侧常驻: 本机能不能编 PDF,一眼就能看到
        tex_ok = has_xelatex()
        tex_status = QLabel("xelatex ready" if tex_ok else "xelatex not found — .tex only")
        tex_status.setObjectName("statusBadge")
        self.statusBar().addPermanentWidget(tex_status)

        # 主题必须在控件建好之后、显示之前应用(属性选择器依赖 setProperty)
        from gui.style import apply_theme

        app = QApplication.instance()
        if app is not None:
            apply_theme(app)

    @staticmethod
    def _add_card_shadow(card: QFrame) -> None:
        """给卡片加一层很淡的投影,让白色卡片从背景里"浮"起来。"""
        from PyQt5.QtGui import QColor
        from PyQt5.QtWidgets import QGraphicsDropShadowEffect

        effect = QGraphicsDropShadowEffect(card)
        effect.setBlurRadius(26)
        effect.setOffset(0, 5)
        effect.setColor(QColor(15, 23, 42, 26))
        card.setGraphicsEffect(effect)

    # ------------------------------------------------------------------
    # 编辑区
    # ------------------------------------------------------------------
    def show_blocks(self):
        """把 doc["blocks"] 渲染成"一行一个输入框",改哪个就写回哪个 Block。"""
        self._clear_editor()

        if not self.doc:
            hint = QLabel(
                "Recognition results appear here, one row per line.\n"
            "Edit freely — preview updates automatically.\n"
            "识别结果会显示在这里,一行一个输入框。"
            )
            hint.setObjectName("legend")
            hint.setWordWrap(True)
            self.editor_layout.addWidget(hint)
            return

        # 计算"每张图第一行"的 order,用于插分页标题
        blocks = self.doc["blocks"]
        sizes = self._page_sizes or ([len(blocks)] if blocks else [])
        self._page_headers: dict[int, int] = {}
        acc = 0
        for idx, size in enumerate(sizes):
            if size > 0:
                self._page_headers[acc] = idx
            acc += size

        for b in self.doc["blocks"]:
            # 每张图的第一行前插一条分页标题(多图时用来区分第几张)
            if b["order"] in self._page_headers:
                page_idx = self._page_headers[b["order"]]
                name = (
                    self._page_labels[page_idx]
                    if page_idx < len(self._page_labels) else ""
                )
                header_row = QWidget()
                hlay = QHBoxLayout(header_row)
                hlay.setContentsMargins(2, 8, 2, 2)
                hlay.setSpacing(8)
                header = QLabel(f"Page {page_idx + 1} · {name}")
                header.setObjectName("pageHeader")
                hlay.addWidget(header)
                hlay.addStretch()
                if page_idx > 0:
                    merge_btn = QPushButton("Merge into previous")
                    merge_btn.setObjectName("pageMergeBtn")
                    merge_btn.setCursor(Qt.PointingHandCursor)
                    merge_btn.setToolTip("Merge this page into the previous one / 并入上一页")
                    merge_btn.clicked.connect(
                        lambda _=False, p=page_idx: self._merge_page(p)
                    )
                    hlay.addWidget(merge_btn)
                self.editor_layout.addWidget(header_row)

            order = b["order"]
            conf = float(b["confidence"])

            # 红色 = "建议人工核对",但两种行的判据不同:
            #   文字行: 看置信度(< TEXT_CONF_THRESHOLD);
            #   公式行: pix2tex 不给真实置信度(固定 0.8),拿 0.8 当低置信度
            #           会让每条公式都变红,所以改看"花括号是否配对 / 是否为空"。
            if b["type"] == "formula":
                from recog.postprocess import braces_balanced

                risky = (not b["latex"].strip()) or (not braces_balanced(b["latex"]))
                tip = "Formula: empty or unbalanced braces — please review / 建议核对"
            else:
                risky = 0.0 < conf < TEXT_CONF_THRESHOLD
                tip = f"Text: confidence {conf:.2f} < {TEXT_CONF_THRESHOLD} — please review"

            row = QFrame()
            row.setObjectName("blockRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(10, 9, 10, 9)
            row_layout.setSpacing(8)

            order_label = QLabel(f"#{order}")
            order_label.setObjectName("orderLabel")
            order_label.setFixedWidth(30)

            chip = QLabel("FORMULA" if b["type"] == "formula" else "TEXT")
            chip.setObjectName(
                "chipFormula" if b["type"] == "formula" else "chipText"
            )
            chip.setAlignment(Qt.AlignCenter)
            chip.setFixedWidth(66)

            conf_label = QLabel(f"{conf:.2f}")
            conf_label.setObjectName("confLabel")
            conf_label.setProperty("risky", "true" if risky else "false")
            conf_label.setFixedWidth(40)
            conf_label.setToolTip(tip if risky else "Confidence")

            edit = QLineEdit(b["latex"])
            edit.setObjectName("blockEdit")
            edit.setPlaceholderText("(empty)")
            edit.setCursorPosition(0)          # 默认滚到末尾会看不到行首,拉回开头
            edit.setProperty("risky", "true" if risky else "false")
            edit.setToolTip(tip if risky else f"Full content:\n{b['latex']}")
            edit.textChanged.connect(
                lambda text, o=order: self._on_block_edited(o, text)
            )

            row_layout.addWidget(order_label)
            row_layout.addWidget(chip)
            row_layout.addWidget(conf_label)
            row_layout.addWidget(edit, 1)

            # 行内上移/下移(可跨页),用于修正识别顺序或重排内容
            up = QPushButton("↑")
            down = QPushButton("↓")
            up.setObjectName("rowBtn")
            down.setObjectName("rowBtn")
            for btn, tip in ((up, "Move up one row / 上移"), (down, "Move down one row / 下移")):
                btn.setFixedWidth(26)
                btn.setCursor(Qt.PointingHandCursor)
                btn.setToolTip(tip)
            up.setEnabled(order > 0)
            down.setEnabled(order < len(self.doc["blocks"]) - 1)
            up.clicked.connect(lambda _=False, o=order: self._move_block(o, -1))
            down.clicked.connect(lambda _=False, o=order: self._move_block(o, 1))
            row_layout.addWidget(up)
            row_layout.addWidget(down)

            merge = QPushButton("M")
            merge.setObjectName("rowBtn")
            merge.setFixedWidth(26)
            merge.setCursor(Qt.PointingHandCursor)
            merge.setToolTip("Merge with previous row / 与上一行合并")
            merge.setEnabled(order > 0)
            merge.clicked.connect(lambda _=False, o=order: self._merge_row(o))
            row_layout.addWidget(merge)

            split = QPushButton("P")
            split.setObjectName("rowBtn")
            split.setFixedWidth(26)
            split.setCursor(Qt.PointingHandCursor)
            split.setToolTip("Page break before this row / 在此行前分页")
            split.setEnabled(order not in self._page_headers)
            split.clicked.connect(lambda _=False, o=order: self._split_page(o))
            row_layout.addWidget(split)

            delete = QPushButton("×")
            delete.setObjectName("rowDeleteBtn")
            delete.setFixedWidth(26)
            delete.setCursor(Qt.PointingHandCursor)
            delete.setToolTip("Delete this row / 删除整行")
            delete.clicked.connect(lambda _=False, o=order: self._delete_block(o))
            row_layout.addWidget(delete)

            self.editor_layout.addWidget(row)
            self.block_edits[order] = edit

        legend = QLabel("Red = needs review (text confidence < 0.85; formula empty/unbalanced braces) · 红框=建议核对")
        legend.setObjectName("legend")
        legend.setWordWrap(True)
        self.editor_layout.addWidget(legend)

    def _clear_editor(self):
        """清空右侧所有编辑行(换图/重新识别/无结果时用)。"""
        while self.editor_layout.count():
            item = self.editor_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)     # 先从界面摘掉,避免和新建的行重叠
                widget.deleteLater()
        self.block_edits.clear()

    def _move_block(self, order: int, delta: int) -> None:
        """把某一行上移/下移(delta=±1),可跨页;不重新识别。"""
        if not self.doc:
            return
        if order + delta < 0 or order + delta >= len(self.doc["blocks"]):
            return

        from compose.builder import move_block

        self._clear_undo()
        self.doc["blocks"], self._page_sizes = move_block(
            self.doc["blocks"], self._page_sizes, order, delta
        )
        self._rebuild_tex()

        scroll = self.editor_area.verticalScrollBar().value()
        self.show_blocks()
        QTimer.singleShot(
            0, lambda: self.editor_area.verticalScrollBar().setValue(scroll)
        )
        self.preview_pane.compile_now(self.doc["tex_source"])
        self.statusBar().showMessage(
            f"Moved row {order} {'up' if delta < 0 else 'down'} — preview updated"
        )

    def _push_undo(self) -> None:
        """记录一次结构操作(合并/分页)前的状态,供「撤销」恢复。"""
        if not self.doc:
            return
        self._undo_stack.append((
            [dict(b) for b in self.doc["blocks"]],
            list(self._page_sizes),
            list(self._page_labels),
        ))
        if len(self._undo_stack) > 20:
            self._undo_stack.pop(0)
        self._update_undo_btn()

    def _clear_undo(self) -> None:
        self._undo_stack.clear()
        self._update_undo_btn()

    def _update_undo_btn(self) -> None:
        if self._undo_btn is not None:
            self._undo_btn.setEnabled(bool(self._undo_stack))

    def _undo(self) -> None:
        if not self.doc or not self._undo_stack:
            return
        blocks, sizes, labels = self._undo_stack.pop()
        self.doc["blocks"] = blocks
        self._page_sizes = sizes
        self._page_labels = labels
        self._rebuild_tex()
        self.show_blocks()
        self.preview_pane.compile_now(self.doc["tex_source"])
        self._update_undo_btn()
        self.statusBar().showMessage("Undone last structural change")

    def _merge_row(self, order: int) -> None:
        """把第 order 行并入上一行(可跨页)。"""
        if not self.doc or order <= 0:
            return
        from compose.builder import merge_row

        self._push_undo()
        self.doc["blocks"], self._page_sizes = merge_row(
            self.doc["blocks"], self._page_sizes, order
        )
        # 跨页合并可能把源页并空: 去掉空页,标签同步
        for i, size in enumerate(list(self._page_sizes)):
            if size == 0:
                del self._page_sizes[i]
                if i < len(self._page_labels):
                    del self._page_labels[i]
                break
        self._rebuild_tex()
        self.show_blocks()
        self.preview_pane.compile_now(self.doc["tex_source"])
        self.statusBar().showMessage(f"Merged row {order} into previous")

    def _delete_block(self, order: int) -> None:
        """删除整行(可撤销);页被删空时同步移除页标题。"""
        if not self.doc:
            return
        if order < 0 or order >= len(self.doc["blocks"]):
            return

        from compose.builder import delete_block

        if not self._page_sizes:
            self._page_sizes = [len(self.doc["blocks"])]

        page, acc = None, 0
        for p, size in enumerate(self._page_sizes):
            acc += size
            if order < acc:
                page = p
                break
        old_pages = len(self._page_sizes)

        self._push_undo()
        self.doc["blocks"], self._page_sizes = delete_block(
            self.doc["blocks"], self._page_sizes, order
        )
        if (len(self._page_sizes) < old_pages
                and page is not None and page < len(self._page_labels)):
            del self._page_labels[page]

        self._rebuild_tex()
        self.show_blocks()
        self.preview_pane.compile_now(self.doc["tex_source"])
        self.statusBar().showMessage(f"Deleted row {order} — undo available")

    def _merge_page(self, page_index: int) -> None:
        """把第 page_index 页并入上一页(去掉 \newpage)。"""
        if not self.doc or page_index <= 0:
            return
        from compose.builder import merge_page

        self._push_undo()
        self.doc["blocks"], self._page_sizes = merge_page(
            self.doc["blocks"], self._page_sizes, page_index
        )
        if page_index < len(self._page_labels):
            self._page_labels[page_index - 1] = (
                f"{self._page_labels[page_index - 1]} + "
                f"{self._page_labels[page_index]}"
            )
            del self._page_labels[page_index]
        self._rebuild_tex()
        self.show_blocks()
        self.preview_pane.compile_now(self.doc["tex_source"])
        self.statusBar().showMessage(f"Merged page {page_index + 1} into previous")

    def _split_page(self, order: int) -> None:
        """在第 order 行之前插入分页符。"""
        if not self.doc:
            return
        from compose.builder import split_page_at

        start, page, offset = 0, None, 0
        for p, size in enumerate(self._page_sizes):
            if order < start + size:
                page, offset = p, order - start
                break
            start += size
        if page is None or offset <= 0:
            return

        self._push_undo()
        self.doc["blocks"], self._page_sizes = split_page_at(
            self.doc["blocks"], self._page_sizes, order
        )
        if page < len(self._page_labels):
            base = self._page_labels[page]
            self._page_labels[page:page + 1] = [f"{base} · 上", f"{base} · 下"]
        self._rebuild_tex()
        self.show_blocks()
        self.preview_pane.compile_now(self.doc["tex_source"])
        self.statusBar().showMessage(f"Page break inserted before row {order}")

    def _on_block_edited(self, order: int, text: str):
        """编辑框一改: 写回 block,重建 tex,并触发实时预览(防抖)。"""
        if not self.doc:
            return
        self._clear_undo()             # 文本改动后,旧的合并快照不再安全
        for b in self.doc["blocks"]:
            if b["order"] == order:
                b["latex"] = text
                break
        self._rebuild_tex()
        self.preview_pane.schedule(self.doc["tex_source"])

    def _current_body(self) -> str:
        """当前编辑结果的 LaTeX 正文(多图按页用 \\newpage 分隔)。"""
        if not self.doc:
            return ""
        from compose.builder import build_body

        blocks = self.doc["blocks"]
        sizes = self._page_sizes or ([len(blocks)] if blocks else [])
        pages: list[str] = []
        start = 0
        for size in sizes:
            part = blocks[start:start + size]
            start += size
            if part:
                pages.append(build_body(part))
        return "\n\n\\newpage\n\n".join(p for p in pages if p.strip())

    def _rebuild_tex(self):
        """用当前(可能已被人工修改的)blocks 重建 tex_source。"""
        if not self.doc:
            return
        from compose.template import TEMPLATE

        self.doc["tex_source"] = TEMPLATE.replace("% BODY", self._current_body())

    def _get_db(self):
        """懒加载笔记库连接(第一次使用时才建库)。"""
        if self._db is None:
            from vault.db import init_db

            os.makedirs("vault", exist_ok=True)
            self._db = init_db(os.path.join("vault", "board2tex.db"))
        return self._db

    def closeEvent(self, event):
        if self._db is not None:
            self._db.close()
            self._db = None
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # 按钮槽函数
    # ------------------------------------------------------------------
    def on_import(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Select whiteboard photo(s)", "",
            "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if not paths:
            return

        # 多选返回顺序不保证按文件名;按自然序排(第2张排在第10张前面)
        paths = sorted(paths, key=_natural_key)
        self.image_paths = paths

        # 换图后旧结果全部作废,避免"图是新的、编辑区还是上一张"的错位
        self.pre = None
        self.regions = []
        self.doc = None
        self._page_sizes = []
        self._page_labels = []
        self._clear_undo()
        self.show_blocks()
        self.preview_pane.clear()
        self.right_title.setText("Recognition · editable")

        # 原图只在弹窗里看,这里保存 QPixmap 供「查看原图」使用
        self._image_pixmaps = []
        self._load_pixmaps(paths)
        self.statusBar().showMessage(
            f"Imported {len(paths)} image(s); recognizing…"
        )
        self.on_recognize()

    def _load_pixmaps(self, paths: list[str]) -> None:
        for path in paths:
            try:
                self._image_pixmaps.append(ndarray_to_qpixmap(load_image(path)))
            except Exception:
                self._image_pixmaps.append(QPixmap())   # 坏图占位,保证索引对齐

    def on_add_images(self):
        """追加导入: 只识别新图片,已有内容(含手工修改)保持不变。"""
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Add whiteboard photos", "",
            "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if not paths:
            return
        new_paths = sorted(paths, key=_natural_key)

        if not self.image_paths:       # 还没有任何图: 等同于首次导入
            self.image_paths = new_paths
            self._load_pixmaps(new_paths)
            self.doc = None
            self._page_sizes = []
            self._page_labels = []
            self.show_blocks()
            self.preview_pane.clear()
            self.on_recognize()
            return

        before = len(self.image_paths)
        self.image_paths.extend(new_paths)
        self._load_pixmaps(new_paths)

        from recog import vlm

        mode = self._engine_mode()
        use_ai = (mode == "ai") or (mode == "auto" and vlm.is_configured())
        if use_ai:
            if not vlm.is_configured():
                QMessageBox.warning(
                    self, "AI recognition not configured",
                    "Set B2T_VLM_API_KEY (or WESTLAKE_API_KEY) to use AI, "
                    "or switch Engine to Local.",
                )
                del self.image_paths[before:]
                del self._image_pixmaps[before:]
                return
            docs = self._ai_recognize_paths(new_paths)
            if docs is None:            # 失败则回滚,保持状态一致
                del self.image_paths[before:]
                del self._image_pixmaps[before:]
                return
        else:
            self._start_local_recognition(new_paths, append=True)
            return

        if self.doc is None:
            from compose.builder import merge_documents

            self.doc, self._page_sizes = merge_documents(docs)
            self._page_labels = [os.path.basename(p) for p in new_paths]
        else:
            from compose.builder import append_documents

            self.doc["blocks"], self._page_sizes = append_documents(
                self.doc["blocks"], self._page_sizes, docs
            )
            self._page_labels.extend(os.path.basename(p) for p in new_paths)

        self._clear_undo()
        self._rebuild_tex()
        self.show_blocks()
        self._update_result_title()
        self.preview_pane.compile_now(self.doc["tex_source"])
        self.statusBar().showMessage(
            f"Added {len(new_paths)} image(s), total {len(self.image_paths)}"
        )

    def on_reorder_images(self):
        if len(self._page_sizes) < 2:
            QMessageBox.information(self, "Notice", "Need at least two pages to reorder")
            return

        from gui.order_dialog import OrderDialog

        titles = self._page_labels or [
            f"Page {i + 1}" for i in range(len(self._page_sizes))
        ]
        dialog = OrderDialog(self, titles, None)
        if dialog.exec_() != QDialog.Accepted:
            return

        order = dialog.order()
        if order == list(range(len(order))):
            return
        self._apply_page_order(order)
        self.statusBar().showMessage("Page order updated — preview refreshed")

    def _apply_page_order(self, order: list[int]) -> None:
        """按新顺序重排页(不重新识别)。"""
        if not self.doc:
            return

        from compose.builder import reorder_pages

        self._clear_undo()
        self.doc["blocks"], self._page_sizes = reorder_pages(
            self.doc["blocks"], self._page_sizes, order
        )
        if len(self._page_labels) == len(order):
            self._page_labels = [self._page_labels[i] for i in order]
        self._rebuild_tex()
        self.show_blocks()
        self.preview_pane.compile_now(self.doc["tex_source"])

    def on_view_image(self):
        if not self._image_pixmaps:
            QMessageBox.information(self, "Notice", "Import images first")
            return
        from gui.image_view import show_image_dialog

        titles = [os.path.basename(p) for p in self.image_paths]
        show_image_dialog(self, self._image_pixmaps, titles)

    def on_crop(self):
        """框选屏幕四角,做透视矫正并重新识别(会清空当前编辑)。"""
        if not self.image_paths:
            QMessageBox.information(self, "Notice", "Import images first")
            return

        page = 0
        if len(self.image_paths) > 1:
            labels = [
                f"{i + 1}. {os.path.basename(p)}"
                for i, p in enumerate(self.image_paths)
            ]
            choice, ok = QInputDialog.getItem(
                self, "Crop image", "Which page?", labels, 0, False
            )
            if not ok:
                return
            page = labels.index(choice)

        if self.doc and self.doc.get("blocks"):
            answer = QMessageBox.question(
                self, "Crop image",
                "Cropping will re-recognize all images and replace current "
                "edits. Continue?\n\n裁剪后会重新识别全部图片，当前编辑会被替换。",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return

        from gui.crop_dialog import CropDialog

        dialog = CropDialog(self.image_paths[page], self)
        if dialog.exec_() != QDialog.Accepted:
            return
        cropped = dialog.cropped()
        if cropped is None or cropped.size == 0:
            QMessageBox.warning(self, "Crop failed", "The selected area is too small.")
            return

        import cv2

        out_dir = os.path.join("data", "crops")
        os.makedirs(out_dir, exist_ok=True)
        stem = os.path.splitext(os.path.basename(self.image_paths[page]))[0]
        out_path = os.path.join(
            out_dir, f"{stem}_crop_{int(time.time() * 1000)}.png"
        )
        ok, encoded = cv2.imencode(".png", cropped)
        if not ok:
            QMessageBox.warning(self, "Crop failed", "Cannot encode the cropped image.")
            return
        encoded.tofile(out_path)       # 兼容中文路径

        self.image_paths[page] = out_path
        self._image_pixmaps[page] = ndarray_to_qpixmap(cropped)
        self._page_labels = [os.path.basename(p) for p in self.image_paths]
        self.doc = None
        self.regions = []
        self._page_sizes = []
        self._clear_undo()
        self.show_blocks()
        self.preview_pane.clear()
        self.statusBar().showMessage("Cropped image — re-recognizing…")
        self.on_recognize()

    def _engine_mode(self) -> str:
        """当前选择的识别引擎: auto / local / ai。"""
        return self.engine_combo.currentText().strip().lower()

    def on_recognize(self):
        """按 Engine 选择重新识别: Auto / Local / AI。"""
        if not self.image_paths:
            QMessageBox.information(self, "Notice", "Import images first")
            return

        mode = self._engine_mode()
        if mode == "local":
            self.on_run()
            return
        if mode == "ai":
            self.on_ai_recognize()
            return

        from recog import vlm

        if vlm.is_configured():
            self.on_ai_recognize()
        else:
            self.on_run()

    def on_run(self):
        if not self.image_paths:
            QMessageBox.information(self, "Notice", "Import images first")
            return
        self._start_local_recognition(self.image_paths, append=False)

    def _start_local_recognition(self, paths: list[str], append: bool) -> None:
        """启动后台识别;模型加载/CPU 推理不再阻塞主线程。"""
        if self._recognition_worker is not None:
            return

        self._pending_append = append
        self._pending_paths = list(paths)
        self._pending_before = (
            len(self.image_paths) - len(paths) if append else 0
        )

        worker = _LocalRecognitionWorker(paths, self)
        worker.progress.connect(self.statusBar().showMessage)
        worker.succeeded.connect(self._on_local_succeeded)
        worker.failed.connect(self._on_local_failed)
        worker.done.connect(self._on_local_finished)
        self._recognition_worker = worker
        self.setEnabled(False)      # 只禁止操作,事件循环仍在跑,窗口不会假死
        worker.start()

    def _on_local_succeeded(self, result) -> None:
        pres, regions_all, docs = result
        paths = self._pending_paths

        if self._pending_append:
            from compose.builder import append_documents, merge_documents

            self.regions.extend(regions_all)
            if self.doc is None:
                self.pre = pres[0] if pres else None
                self.doc, self._page_sizes = merge_documents(docs)
                self._page_labels = [os.path.basename(p) for p in paths]
            else:
                self.doc["blocks"], self._page_sizes = append_documents(
                    self.doc["blocks"], self._page_sizes, docs
                )
                self._page_labels.extend(os.path.basename(p) for p in paths)

            self._clear_undo()
            self._rebuild_tex()
            self.show_blocks()
            self._update_result_title()
            self.preview_pane.compile_now(self.doc["tex_source"])
            self.statusBar().showMessage(
                f"Added {len(paths)} image(s), total {len(self.image_paths)}"
            )
            return

        from compose.builder import merge_documents

        self.pre = pres[0] if pres else None
        self.regions = regions_all
        self.doc, self._page_sizes = merge_documents(docs)
        self._page_labels = [os.path.basename(p) for p in paths]

        self._clear_undo()
        self.show_blocks()
        self._update_result_title()
        self.statusBar().showMessage(
            f"识别完成: {len(self.image_paths)} 张 / "
            f"{len(self.doc['blocks'])} 块,可直接修改"
        )
        self.preview_pane.compile_now(self.doc["tex_source"])

    def _on_local_failed(self, name: str, message: str) -> None:
        if self._pending_append:
            del self.image_paths[self._pending_before:]
            del self._image_pixmaps[self._pending_before:]
        QMessageBox.critical(
            self, "Recognition failed", f"{name}\n{message}"
        )

    def _on_local_finished(self) -> None:
        worker = self._recognition_worker
        self._recognition_worker = None
        self.setEnabled(True)
        if worker is not None:
            worker.join(timeout=1.0)

    def closeEvent(self, event) -> None:
        """等预览/识别线程收尾,避免退出时 QThreadPool 崩溃。"""
        if self._recognition_worker is not None:
            self._recognition_worker.join(timeout=2.0)
        self.preview_pane.shutdown()
        super().closeEvent(event)

    def on_ai_recognize(self):
        """调用视觉大模型识别(手写/双栏),上传的是预处理后的图。"""
        if not self.image_paths:
            QMessageBox.information(self, "Notice", "Import images first")
            return

        from recog import vlm

        if not vlm.is_configured():
            QMessageBox.warning(
                self, "AI recognition not configured",
                "A vision-model API is required. Set these environment variables and restart:\n\n"
                "  B2T_VLM_API_KEY=your-key\n"
                "  B2T_VLM_BASE_URL=https://hpc-api.westlake.edu.cn/v1\n"
                "  B2T_VLM_MODEL=Qwen\n\n"
                "(falls back to WESTLAKE_API_KEY if B2T_VLM_API_KEY is unset)",
            )
            return

        docs = self._ai_recognize_paths(self.image_paths)
        if docs is None:
            return

        from compose.builder import merge_documents

        self.doc, self._page_sizes = merge_documents(docs)
        self._page_labels = [os.path.basename(p) for p in self.image_paths]
        self.regions = []
        self._clear_undo()
        self.show_blocks()
        self._update_result_title()
        self.statusBar().showMessage(
            f"AI 识别完成: {len(self.image_paths)} 张 / "
            f"{len(self.doc['blocks'])} 块"
        )
        self.preview_pane.compile_now(self.doc["tex_source"])

    def _ai_recognize_paths(self, paths: list[str]) -> list[dict] | None:
        """逐张 预处理 -> 上传视觉模型 -> Document 列表;失败返回 None。"""
        from compose.builder import build_body
        from compose.template import TEMPLATE
        from preprocess.pipeline import preprocess
        from recog import vlm

        docs: list[dict] = []
        total = len(paths)
        self.setEnabled(False)
        try:
            for index, path in enumerate(paths, 1):
                self.statusBar().showMessage(
                    f"Preprocess + AI recognition {index}/{total}: "
                    f"{os.path.basename(path)}…"
                )
                QApplication.processEvents()
                try:
                    pre = preprocess(path)
                    image = vlm.prepare_for_vlm(pre["binary"])
                    blocks = vlm.transcribe_array(image)
                except Exception as exc:        # 预处理/网络/解析错误都提示清楚
                    QMessageBox.critical(
                        self, "AI recognition failed",
                        f"{os.path.basename(path)}\n{exc}",
                    )
                    return None
                body = build_body(blocks)
                docs.append({
                    "blocks": blocks,
                    "tex_source": TEMPLATE.replace("% BODY", body),
                })
        finally:
            self.setEnabled(True)
        return docs

    def _update_result_title(self) -> None:
        blocks = self.doc["blocks"] if self.doc else []
        n_formula = sum(1 for b in blocks if b["type"] == "formula")
        self.right_title.setText(
            f"Recognition · {len(blocks)} line(s)"
            f" (formula {n_formula}, {len(self.image_paths)} image(s))"
        )

    def on_preview(self):
        if not self.doc:
            QMessageBox.information(self, "Notice", "Run recognition first")
            return
        self._rebuild_tex()

        # 预览的是"编译后的样子": xelatex 编译 -> PDF 逐页转图 -> 弹窗显示
        from gui.preview import show_compiled_preview

        show_compiled_preview(self, self.doc)

    def on_export_tex(self):
        if not self.doc:
            QMessageBox.information(self, "Notice", "Run recognition first")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export .tex", "result.tex", "LaTeX (*.tex)"
        )
        if not path:
            return
        self._rebuild_tex()          # 先写回人工修改,再导出
        from gui.exporter import export_tex
        export_tex(self.doc, path)
        self.statusBar().showMessage(f"Exported: {path}")

    def on_export_pdf(self):
        if not self.doc:
            QMessageBox.information(self, "Notice", "Run recognition first")
            return
        if not has_xelatex():
            QMessageBox.warning(
                self, "Cannot export PDF",
                "xelatex is not installed.\nInstall TeX Live or MiKTeX, "
                "or export .tex only."
            )
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export PDF (also saves .tex)", "result.tex", "LaTeX (*.tex)"
        )
        if not path:
            return
        self._rebuild_tex()          # 先写回人工修改,再导出
        from gui.exporter import export_tex
        export_tex(self.doc, path)
        out_dir = os.path.dirname(os.path.abspath(path)) or "."
        try:
            pdf = compile_pdf(path, out_dir)
        except RuntimeError as e:
            QMessageBox.critical(self, "Compilation failed", str(e))
            return
        self.statusBar().showMessage(f"Exported: {pdf}")

    # ------------------------------------------------------------------
    # 笔记(D)
    # ------------------------------------------------------------------
    def on_save_note(self):
        if not self.doc:
            QMessageBox.information(self, "Notice", "Run recognition first")
            return
        body = self._current_body()
        if not body.strip():
            QMessageBox.information(self, "Notice", "Nothing to save")
            return

        try:
            from vault.db import append_to_note, create_note, list_notes

            con = self._get_db()
            notes = list_notes(con)
        except Exception as exc:
            QMessageBox.critical(self, "Cannot read notes", str(exc))
            return

        labels = [f"{title}    ({updated})" for _, title, updated in notes]
        new_label = "＋ New note…"
        choice, ok = QInputDialog.getItem(
            self, "Save to Note", "Append to which note?:",
            labels + [new_label], 0, False,
        )
        if not ok:
            return

        if choice == new_label:
            title, ok = QInputDialog.getText(self, "New Note", "Note name:")
            if not ok:
                return
            note_id = create_note(con, title)
            note_title = title.strip() or "Untitled note"
        else:
            index = labels.index(choice)
            note_id, note_title, _ = notes[index]

        try:
            append_to_note(con, note_id, body)
        except Exception as exc:
            QMessageBox.critical(self, "Save failed", str(exc))
            return
        self.statusBar().showMessage(f'Appended to note "{note_title}"')

    def on_show_notes(self):
        try:
            con = self._get_db()
        except Exception as exc:
            QMessageBox.critical(self, "Cannot open notes", str(exc))
            return

        from gui.notes_dialog import NotesDialog

        NotesDialog(self, con).exec_()


if __name__ == "__main__":
    # 高 DPI 缩放: 笔记本 125%/150% 缩放时字体和控件不再模糊
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication([])
    app.setApplicationName("Board2TeX")
    app.setWindowIcon(QIcon(_icon_path()))
    window = MainWindow()
    window.show()
    app.exec_()