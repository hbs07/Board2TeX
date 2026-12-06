# -*- coding: utf-8 -*-
"""gui/crop_dialog.py —— 四角裁剪 + 透视矫正(维护: D 李若宸)

用途:
    投影幕布/实拍照片里常有墙、人、桌子;本地 layout 需要一张正对的
    屏幕图。这里让用户拖四个角到屏幕四角,再用透视变换拉正、裁剪。

验证:
    python -m gui.crop_dialog assets/test_text.png
"""

from __future__ import annotations

# 必须先于 PyQt5 导入(原因见 gui/torch_preload.py)
from gui import torch_preload  # noqa: F401

import cv2
import numpy as np
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout,
    QWidget,
)


def order_points(points) -> np.ndarray:
    """把任意顺序的 4 个点排成 左上/右上/右下/左下。"""
    pts = np.asarray(points, dtype=np.float32)
    if pts.shape != (4, 2):
        raise ValueError("need four points")

    ordered = np.zeros((4, 2), dtype=np.float32)
    sums = pts.sum(axis=1)
    ordered[0] = pts[np.argmin(sums)]          # top-left
    ordered[2] = pts[np.argmax(sums)]          # bottom-right
    diffs = np.diff(pts, axis=1).ravel()
    ordered[1] = pts[np.argmin(diffs)]         # top-right
    ordered[3] = pts[np.argmax(diffs)]         # bottom-left
    return ordered


def _pixmap_from_bgr(bgr: np.ndarray) -> QPixmap:
    rgb = np.ascontiguousarray(bgr[:, :, ::-1])
    h, w, ch = rgb.shape
    qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


class _CropCanvas(QWidget):
    """显示图片并画一个可拖拽的四角多边形。"""

    HANDLE_R = 7

    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self._pixmap = pixmap
        self._points = self._default_points()
        self._drag = -1
        self._scale = 1.0
        self._off = QPointF(0, 0)
        self.setMinimumSize(640, 420)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)

    def _default_points(self) -> list[QPointF]:
        w, h = self._pixmap.width(), self._pixmap.height()
        mx, my = w * 0.06, h * 0.06
        return [
            QPointF(mx, my), QPointF(w - mx, my),
            QPointF(w - mx, h - my), QPointF(mx, h - my),
        ]

    def reset(self) -> None:
        self._points = self._default_points()
        self.update()

    def points(self) -> list[QPointF]:
        return list(self._points)

    def _update_transform(self) -> None:
        w, h = max(self.width(), 1), max(self.height(), 1)
        pw, ph = max(self._pixmap.width(), 1), max(self._pixmap.height(), 1)
        margin = 12
        self._scale = min((w - 2 * margin) / pw, (h - 2 * margin) / ph)
        self._scale = max(self._scale, 0.001)
        self._off = QPointF(
            (w - pw * self._scale) / 2,
            (h - ph * self._scale) / 2,
        )

    def _to_widget(self, p: QPointF) -> QPointF:
        return QPointF(
            self._off.x() + p.x() * self._scale,
            self._off.y() + p.y() * self._scale,
        )

    def _to_image(self, p: QPointF) -> QPointF:
        return QPointF(
            (p.x() - self._off.x()) / self._scale,
            (p.y() - self._off.y()) / self._scale,
        )

    def paintEvent(self, _event) -> None:
        self._update_transform()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor("#F1F5F9"))

        target = QRectF(
            self._off,
            QPointF(
                self._off.x() + self._pixmap.width() * self._scale,
                self._off.y() + self._pixmap.height() * self._scale,
            ),
        )
        painter.drawPixmap(target, self._pixmap, QRectF(self._pixmap.rect()))

        poly = [self._to_widget(p) for p in self._points]
        painter.setPen(QPen(QColor("#2563EB"), 2))
        painter.setBrush(QColor(37, 99, 235, 35))
        painter.drawPolygon(QPolygonF(poly))
        for point in poly:
            painter.setBrush(QColor("#FFFFFF"))
            painter.setPen(QPen(QColor("#2563EB"), 2))
            painter.drawEllipse(point, self.HANDLE_R, self.HANDLE_R)

    def mousePressEvent(self, event) -> None:
        pos = QPointF(event.pos())
        for i, p in enumerate(self._points):
            if (self._to_widget(p) - pos).manhattanLength() <= 18:
                self._drag = i
                break
        if self._drag >= 0:
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:
        if self._drag < 0:
            return
        self._update_transform()
        p = self._to_image(QPointF(event.pos()))
        p.setX(min(max(p.x(), 0.0), float(self._pixmap.width())))
        p.setY(min(max(p.y(), 0.0), float(self._pixmap.height())))
        self._points[self._drag] = p
        self.update()

    def mouseReleaseEvent(self, _event) -> None:
        self._drag = -1
        self.setCursor(Qt.CrossCursor)

    def warped(self, bgr: np.ndarray) -> np.ndarray | None:
        """按当前四角做透视变换;面积太小返回 None。"""
        pts = order_points([(p.x(), p.y()) for p in self._points])
        tl, tr, br, bl = pts
        width = int(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl)))
        height = int(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr)))
        if width < 40 or height < 40:
            return None
        dst = np.array(
            [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
            dtype=np.float32,
        )
        matrix = cv2.getPerspectiveTransform(pts, dst)
        return cv2.warpPerspective(bgr, matrix, (width, height))


class CropDialog(QDialog):
    """四角裁剪/透视矫正对话框。"""

    def __init__(self, image_path: str, parent=None):
        super().__init__(parent)
        from preprocess.pipeline import load_image

        self._bgr = load_image(image_path)
        self._canvas = _CropCanvas(_pixmap_from_bgr(self._bgr))

        # 独立运行本对话框时也套用项目主题;主窗口里重复调用无副作用。
        from PyQt5.QtWidgets import QApplication
        from gui.style import apply_theme

        app = QApplication.instance()
        if app is not None:
            apply_theme(app)

        self.setWindowTitle("Crop / correct perspective")
        self.resize(1000, 760)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(8)

        hint = QLabel(
            "Drag the four corners onto the screen corners; Apply crops and "
            "straightens it. / 把四个圆点拖到屏幕四角，再点 Apply 裁剪并拉正。"
        )
        hint.setWordWrap(True)
        hint.setObjectName("previewInfo")
        layout.addWidget(hint)
        layout.addWidget(self._canvas, 1)

        row = QHBoxLayout()
        reset = QPushButton("Reset")
        reset.setCursor(Qt.PointingHandCursor)
        reset.setToolTip("Reset the four corners / 重置四角")
        reset.clicked.connect(self._canvas.reset)
        cancel = QPushButton("Cancel")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        apply = QPushButton("Crop & use")
        apply.setProperty("class", "primary")
        apply.setCursor(Qt.PointingHandCursor)
        apply.setToolTip("Apply crop and re-recognize / 裁剪后重新识别")
        apply.clicked.connect(self._apply)
        row.addWidget(reset)
        row.addStretch()
        row.addWidget(cancel)
        row.addWidget(apply)
        layout.addLayout(row)

        self._result: np.ndarray | None = None

    def _apply(self) -> None:
        self._result = self._canvas.warped(self._bgr)
        if self._result is None:
            QMessageBox.warning(
                self, "Crop too small",
                "Drag the corners farther apart before applying.\n"
                "请把四个角拉开到有效区域后再点 Apply。",
            )
            return
        self.accept()

    def cropped(self) -> np.ndarray | None:
        return self._result


if __name__ == "__main__":
    import sys

    from PyQt5.QtWidgets import QApplication

    app = QApplication(sys.argv)
    dialog = CropDialog(sys.argv[1] if len(sys.argv) > 1 else "assets/test_text.png")
    dialog.show()
    raise SystemExit(app.exec_())
