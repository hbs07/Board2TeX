# -*- coding: utf-8 -*-
"""gui/preview_pane.py —— 主界面里的实时编译预览(维护: A 胡秉善)

为什么单独一个文件:
    "编辑一下就重编一次 PDF"既慢又容易卡界面,所以这里做三件事:
      1. 防抖: 停止输入 0.9s 后才编译(不是每敲一个键就编);
      2. 后台线程: 编译在 QThreadPool 里跑,主界面不冻结;
      3. 只显示最新一次: 新的编辑会作废旧结果,避免"旧图闪一下"。

依赖: xelatex + pdftoppm(与「预览」按钮相同);缺了就只显示提示,不影响主流程。

"""

from __future__ import annotations

import glob
import os
import shutil

# 必须先于 PyQt5 导入(原因见 gui/torch_preload.py)
from gui import torch_preload  # noqa: F401

from PyQt5.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, pyqtSignal
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from gui.exporter import has_xelatex
from gui.preview import export_preview_pdf, render_pdf_pages

LIVE_DIR = os.path.join("data", "preview")
DEBOUNCE_MS = 300        # 停手 0.3s 就重编(预览用 pdflatex 约 0.6s,接近即时)
MIN_PANE_WIDTH = 260


class _Signals(QObject):
    done = pyqtSignal(int, list, int)   # 代号, 页面 PNG 列表, 渲染宽度
    failed = pyqtSignal(int, str)       # 代号, 错误信息


class _CompileTask(QRunnable):
    """后台任务: tex -> PDF -> 逐页 PNG。"""

    def __init__(self, generation: int, tex_source: str, out_dir: str,
                 width_px: int, signals: _Signals):
        super().__init__()
        self.generation = generation
        self.doc = {"tex_source": tex_source}
        self.out_dir = out_dir
        self.width_px = width_px
        self.signals = signals

    def run(self) -> None:                      # 在子线程执行
        try:
            pdf_path = export_preview_pdf(self.doc, self.out_dir)
            pages = render_pdf_pages(pdf_path, self.out_dir, width_px=self.width_px)
        except Exception as exc:                # 编译失败不该让程序崩
            self.signals.failed.emit(self.generation, str(exc))
            return
        self.signals.done.emit(self.generation, pages, self.width_px)


class PreviewPane(QFrame):
    """主界面右侧/底部的"实时预览"卡片。"""

    def __init__(self, parent=None, on_open=None):
        super().__init__(parent)
        self.setObjectName("card")
        self._on_open = on_open
        self._tex: str | None = None
        self._last_compiled: str | None = None   # 已成功编译的 tex(相同的就不再编)
        self._generation = 0
        self._busy = False
        self._pending = False
        self._pixmaps: list[QPixmap] = []
        self._pdf_path: str | None = None
        self._page_dir: str | None = None
        self._rendered_width = 0          # 当前 pixmap 是按多少像素宽渲染的

        self._signals = _Signals()
        self._signals.done.connect(self._on_done)
        self._signals.failed.connect(self._on_failed)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(DEBOUNCE_MS)
        self._timer.timeout.connect(self._compile_latest)

        # 拖动分隔条时先快速缩放(便宜),停手后再按新宽度重渲染(清晰)
        self._scale_timer = QTimer(self)
        self._scale_timer.setSingleShot(True)
        self._scale_timer.setInterval(60)
        self._scale_timer.timeout.connect(self._render_pages)

        self._sharpen_timer = QTimer(self)
        self._sharpen_timer.setSingleShot(True)
        self._sharpen_timer.setInterval(350)
        self._sharpen_timer.timeout.connect(self._sharpen)

        self._build_ui()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 14)
        layout.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("Live Preview")
        title.setObjectName("cardTitle")
        self._status = QLabel("Waiting for recognition")
        self._status.setObjectName("previewStatus")

        self._zoom = 1.0
        self._zoom_label = QLabel("100%")
        self._zoom_label.setObjectName("zoomLabel")
        self._zoom_label.setToolTip("Zoom relative to fit-width / 相对适应宽度")
        zoom_out = QPushButton("−")
        zoom_out.setObjectName("zoomBtn")
        zoom_out.setCursor(Qt.PointingHandCursor)
        zoom_out.setToolTip("Zoom out / 缩小")
        zoom_out.clicked.connect(lambda: self._set_zoom(self._zoom / 1.25))
        zoom_in = QPushButton("+")
        zoom_in.setObjectName("zoomBtn")
        zoom_in.setCursor(Qt.PointingHandCursor)
        zoom_in.setToolTip("Zoom in (scroll horizontally when enlarged) / 放大")
        zoom_in.clicked.connect(lambda: self._set_zoom(self._zoom * 1.25))

        self._zoom_btn = QPushButton("Expand")
        self._zoom_btn.setCursor(Qt.PointingHandCursor)
        self._zoom_btn.setToolTip("Open the full preview in a new window / 放大")
        self._zoom_btn.clicked.connect(self._open_large)
        self._zoom_btn.setEnabled(False)

        head.addWidget(title)
        head.addSpacing(8)
        head.addWidget(self._status)
        head.addStretch()
        head.addWidget(zoom_out)
        head.addWidget(self._zoom_label)
        head.addWidget(zoom_in)
        head.addSpacing(6)
        head.addWidget(self._zoom_btn)
        layout.addLayout(head)

        self._scroll = QScrollArea()
        self._scroll.setObjectName("previewScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setMinimumWidth(MIN_PANE_WIDTH)

        self._host = QWidget()
        self._host.setObjectName("previewHost")
        self._host_layout = QVBoxLayout(self._host)
        self._host_layout.setContentsMargins(0, 0, 0, 0)
        self._host_layout.setSpacing(10)
        self._host_layout.addStretch()
        self._scroll.setWidget(self._host)
        layout.addWidget(self._scroll, 1)

    # -------------------------------------------------------------- 对外 API
    def clear(self):
        """清空预览(还没识别 / 换了图片时)。"""
        self._timer.stop()
        self._scale_timer.stop()
        self._sharpen_timer.stop()
        self._tex = None
        self._last_compiled = None
        self._pixmaps = []
        self._pdf_path = None
        self._page_dir = None
        self._rendered_width = 0
        self._clear_pages()
        self._status.setText("Waiting for recognition")
        self._zoom_btn.setEnabled(False)

    def schedule(self, tex_source: str):
        """编辑后调用: 防抖,停止输入后自动重编。"""
        self._tex = tex_source
        if not has_xelatex():
            self._status.setText("xelatex not installed")
            return
        self._status.setText("Editing…")
        self._timer.start()

    def compile_now(self, tex_source: str):
        """立刻编译(识别完成后调用,不等防抖)。"""
        self._tex = tex_source
        self._timer.stop()
        self._compile_latest()

    def shutdown(self) -> None:
        """关窗时等待后台编译结束,避免 Qt 销毁运行中的任务导致崩溃。"""
        self._timer.stop()
        self._scale_timer.stop()
        self._sharpen_timer.stop()
        QThreadPool.globalInstance().waitForDone(5000)

    # -------------------------------------------------------------- 内部逻辑
    def _compile_latest(self):
        if not self._tex:
            return
        if self._busy:                 # 正在编译: 记一笔, 完成后再编最新的
            self._pending = True
            return
        if self._tex == self._last_compiled:
            return                     # 内容没变(比如光标移了一下), 不重复编
        if not has_xelatex():
            self._status.setText("xelatex not installed — preview unavailable")
            return

        self._busy = True
        self._generation += 1
        self._status.setText("Compiling…")
        out_dir = os.path.join(LIVE_DIR, f"live_{self._generation}")
        self._clean_old_dirs(out_dir)

        QThreadPool.globalInstance().start(
            _CompileTask(self._generation, self._tex, out_dir,
                         self._target_pixel_width(), self._signals)
        )

    def _clean_old_dirs(self, keep: str) -> None:
        os.makedirs(keep, exist_ok=True)
        for path in glob.glob(os.path.join(LIVE_DIR, "live_*")):
            if os.path.abspath(path) == os.path.abspath(keep):
                continue
            shutil.rmtree(path, ignore_errors=True)

    def _on_done(self, generation: int, pages: list, width: int):
        self._busy = False
        if generation != self._generation:
            return
        if self._pending:              # 编译期间又改过: 直接重编,不闪旧图
            self._pending = False
            self._compile_latest()
            return

        self._page_dir = os.path.dirname(pages[0]) if pages else None
        self._pdf_path = (
            os.path.join(self._page_dir, "preview.pdf") if self._page_dir else None
        )
        self._rendered_width = width
        self._pixmaps = [QPixmap(p) for p in pages]
        self._render_pages()
        self._last_compiled = self._tex
        self._status.setText(f"Page 1 / {len(pages)}")
        self._zoom_btn.setEnabled(True)

    def _on_failed(self, generation: int, message: str):
        self._busy = False
        if generation != self._generation:
            return
        if self._pending:
            self._pending = False
            self._compile_latest()
            return
        self._clear_pages()
        self._status.setText("Compile failed")
        error = QLabel(message.splitlines()[0][:120])
        error.setObjectName("previewError")
        error.setWordWrap(True)
        self._host_layout.insertWidget(0, error)
        self._zoom_btn.setEnabled(False)

    def _clear_pages(self):
        while self._host_layout.count():
            item = self._host_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._host_layout.addStretch()

    def _target_width(self) -> int:
        """当前应该按多少"逻辑像素"宽显示(栏宽 × 缩放)。"""
        fit_width = max(self._scroll.viewport().width() - 30, MIN_PANE_WIDTH)
        return max(int(fit_width * self._zoom), 50)

    def _dpr(self) -> float:
        """屏幕缩放比(Windows 125%/150%/200% 时 >1)。"""
        return float(self.devicePixelRatioF() or 1.0)

    def _target_pixel_width(self) -> int:
        """实际渲染用的物理像素宽 = 逻辑宽 × DPR,否则高分屏会被放大而发糊。"""
        return max(int(self._target_width() * self._dpr()), 50)

    def _render_pages(self):
        self._clear_pages()
        dpr = self._dpr()
        target_px = self._target_pixel_width()
        for pixmap in self._pixmaps:
            if pixmap.width() == target_px:
                pm = pixmap                      # 1:1,最清晰
            else:
                pm = pixmap.scaledToWidth(target_px, Qt.SmoothTransformation)
            pm.setDevicePixelRatio(dpr)          # 逻辑尺寸 = 物理宽 / dpr
            label = QLabel()
            label.setObjectName("livePage")
            label.setAlignment(Qt.AlignCenter)
            label.setPixmap(pm)
            self._host_layout.insertWidget(self._host_layout.count() - 1, label)

        # 尺寸变了: 先缩放顶上,停手后再按目标宽度重渲染(1:1 最清晰)
        if self._pdf_path and abs(self._rendered_width - target_px) > int(8 * dpr):
            self._sharpen_timer.start()

    def _sharpen(self):
        """按当前显示宽度重新渲染 PDF 页面,消除二次缩放造成的发虚。"""
        if not self._pdf_path or not self._page_dir:
            return
        target = self._target_pixel_width()
        if abs(self._rendered_width - target) <= int(8 * self._dpr()):
            return
        try:
            pages = render_pdf_pages(
                self._pdf_path, self._page_dir, width_px=target
            )
        except Exception:
            return
        self._pixmaps = [QPixmap(p) for p in pages]
        self._rendered_width = target
        self._render_pages()

    def _set_zoom(self, value: float):
        """缩放预览: 1.0 = 适应栏宽;放大后横向滚动查看。"""
        self._zoom = max(0.6, min(3.0, value))
        self._zoom_label.setText(f"{self._zoom * 100:.0f}%")
        if self._pixmaps:
            self._render_pages()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._pixmaps:
            self._scale_timer.start()

    def _open_large(self):
        if self._on_open is not None and self._pixmaps:
            self._on_open()
