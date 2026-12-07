# A（组长）GUI 逐行导读

> 本文档把 A 负责的 GUI 代码集中到一份文件里：
> `gui/exporter.py`、`gui/preview.py`、`gui/main_window.py`、`gui/preview_pane.py`。
>
> 阅读原则：
> - 重点看**逻辑**：状态、识别、编辑、结构操作、预览、导出；
> - 控件的颜色、圆角、阴影、位置只做简单说明；
> - “逐行”按可执行语句/逻辑块解释，重复的 Qt 布局调用按块合并。
>
> 配套速查：
> - `A_逐行变量与函数词典.md`
> - `A_main_window_逐行解释.md`
> - `A_preview_pane_逐行解释.md`

---

# Part 1 `gui/exporter.py` 逐行

## 1.1 文件头与导入

```python
"""gui/exporter.py —— 导出与 PDF 编译(compile_pdf: A;export_tex: D 填)"""
```

说明：

- `compile_pdf`：tex → PDF；
- `export_tex`：Document → `.tex`；
- 本文件**不能 import PyQt5**，因为 CLI 也要用。

```python
from __future__ import annotations
import os
import shutil
import subprocess
```

- `future`：延迟类型注解；
- `os`：路径、文件存在性；
- `shutil.which`：找可执行文件；
- `subprocess`：调 xelatex/pdflatex。

## 1.2 `run_hidden(cmd, **kwargs)`

```python
def run_hidden(cmd, **kwargs):
    if os.name == "nt":
        kwargs.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
    return subprocess.run(cmd, **kwargs)
```

逐行：

1. `cmd`：命令列表，如 `["xelatex", ...]`；
2. `kwargs`：传给 `subprocess.run` 的参数；
3. `os.name == "nt"`：Windows；
4. `setdefault`：调用方没传才加；
5. `CREATE_NO_WINDOW`：不弹黑色控制台；
6. `subprocess.run`：执行命令。

**返回**：`subprocess.CompletedProcess`。

## 1.3 `has_xelatex()` / `has_pdflatex()`

```python
def has_xelatex() -> bool:
    return shutil.which("xelatex") is not None

def has_pdflatex() -> bool:
    return shutil.which("pdflatex") is not None
```

- `shutil.which("xelatex")`：在 PATH 中查找；
- 找到返回路径，找不到返回 `None`；
- 转成 `bool`。

**返回**：`bool`。

## 1.4 `compile_pdf(...)`

```python
def compile_pdf(tex_path, out_dir, engine="xelatex", quiet=False) -> str:
```

参数：

- `tex_path`：输入 `.tex`；
- `out_dir`：输出目录；
- `engine`：`xelatex` 或 `pdflatex`；
- `quiet`：是否丢弃日志。

```python
if engine == "xelatex":
    installed = has_xelatex()
else:
    installed = shutil.which(engine) is not None
if not installed:
    raise RuntimeError(f"{engine} is not installed. ...")
```

逐行：

1. xelatex 用专用检查函数；
2. 其它引擎直接 `which`；
3. 没装：抛 `RuntimeError`。

```python
tex_arg = tex_path.replace("\\", "/")
out_arg = out_dir.replace("\\", "/")
```

Windows 反斜杠转正斜杠，避免 TeX 把 `\r` 当控制符。

```python
run_hidden(
    [engine, "-interaction=nonstopmode",
     "-output-directory", out_arg, tex_arg],
    check=False,
    stdout=subprocess.DEVNULL if quiet else None,
    stderr=subprocess.DEVNULL if quiet else None,
)
```

- `-interaction=nonstopmode`：出错不等人敲键盘；
- `-output-directory`：输出目录；
- `check=False`：不因退出码抛异常；
- `quiet=True`：日志丢弃。

```python
pdf_path = os.path.join(
    out_dir, os.path.splitext(os.path.basename(tex_path))[0] + ".pdf"
)
if not os.path.exists(pdf_path):
    log_path = os.path.splitext(tex_path)[0] + ".log"
    raise RuntimeError(f"PDF was not generated. Check the log: {log_path}")
return pdf_path
```

逐行：

1. `basename` 取文件名；
2. `splitext` 去扩展名；
3. 拼 `.pdf`；
4. PDF 不存在 → 抛错并给 `.log` 路径；
5. 存在 → 返回路径。

**返回**：`str`；失败抛 `RuntimeError`。

## 1.5 `export_tex(doc, path)`

```python
def export_tex(doc: dict, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc["tex_source"])
```

逐行：

1. `doc`：Document；
2. `path`：输出 `.tex`；
3. UTF-8 写文件；
4. 只写 `tex_source`，不重建。

**返回**：`None`。

---

# Part 2 `gui/preview.py` 逐行

## 2.1 文件头与常量

```python
"""gui/preview.py —— 编译结果预览(维护: A 胡秉善)"""
```

说明：预览 = 当前 tex → PDF → 逐页 PNG；所见即导出。

```python
from __future__ import annotations
import glob
import os
import shutil
from gui import torch_preload  # noqa: F401
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices, QPixmap
from PyQt5.QtWidgets import (...)
from gui.exporter import compile_pdf, has_pdflatex, has_xelatex, run_hidden
```

- `glob`：找页面 PNG；
- `os`/`shutil`：路径/找 pdftoppm；
- `torch_preload`：先于 PyQt5；
- Qt 组件：对话框/滚动区/按钮；
- exporter：编译 PDF。

```python
PREVIEW_DIR = os.path.join("data", "preview")
PAGE_DPI = 200
PAGE_WIDTH = 820
```

- 预览输出目录；
- 默认 DPI；
- 页面上屏宽度。

## 2.2 `_clean(out_dir, pattern)`

```python
for path in glob.glob(os.path.join(out_dir, pattern)):
    try:
        os.remove(path)
    except OSError:
        pass
```

- 删除匹配文件；
- 删不掉忽略。

**返回**：`None`。

## 2.3 `export_preview_pdf(...)`

```python
def export_preview_pdf(doc, out_dir=PREVIEW_DIR, engine=None) -> str:
    os.makedirs(out_dir, exist_ok=True)
    _clean(out_dir, "preview*")
    tex_path = os.path.join(out_dir, "preview.tex")
    with open(tex_path, "w", encoding="utf-8") as f:
        f.write(doc["tex_source"])
```

逐行：

1. 建目录；
2. 清理旧 `preview*`；
3. 写 `preview.tex`；
4. 内容来自 `doc["tex_source"]`。

```python
    if engine is None:
        engine = "pdflatex" if has_pdflatex() else "xelatex"
    try:
        return compile_pdf(tex_path, out_dir, engine=engine, quiet=True)
    except RuntimeError:
        if engine != "xelatex" and has_xelatex():
            return compile_pdf(tex_path, out_dir, engine="xelatex", quiet=True)
        raise
```

逐行：

1. 没指定引擎：优先 pdflatex；
2. 调 `compile_pdf`，quiet；
3. 失败且不是 xelatex，并且有 xelatex：回退；
4. 否则重新抛错。

**返回**：PDF 路径 `str`；失败抛 `RuntimeError`。

## 2.4 `render_pdf_pages(...)`

```python
def render_pdf_pages(pdf_path, out_dir=PREVIEW_DIR, dpi=PAGE_DPI, width_px=None) -> list[str]:
```

参数：

- PDF 路径；
- 输出目录；
- DPI；
- 目标像素宽（可选）。

```python
pdftoppm = shutil.which("pdftoppm")
if pdftoppm is None:
    raise RuntimeError(...)
```

找 pdftoppm；没有就报错。

```python
_clean(out_dir, "page-*.png")
prefix = os.path.join(out_dir, "page")
cmd = [pdftoppm, "-png"]
if width_px:
    cmd += ["-scale-to-x", str(max(int(width_px), 50)), "-scale-to-y", "-1"]
else:
    cmd += ["-r", str(dpi)]
cmd += [pdf_path.replace("\\", "/"), prefix.replace("\\", "/")]
run_hidden(cmd, check=False, capture_output=True)
```

逐行：

1. 清旧页面；
2. 前缀 `page`；
3. 固定 `-png`；
4. 有目标宽度：按宽度缩放，高度自动；
5. 否则按 DPI；
6. 路径转 `/`；
7. 调 pdftoppm。

```python
pages = sorted(glob.glob(os.path.join(out_dir, "page-*.png")), key=_page_number)
if not pages:
    raise RuntimeError(...)
return pages
```

- 收集 PNG；
- 按页码排序；
- 没有页面 → 报错。

**返回**：`list[str]`。

## 2.5 `_page_number(path)`

```python
stem = os.path.splitext(os.path.basename(path))[0]
try:
    return int(stem.rsplit("-", 1)[1])
except (IndexError, ValueError):
    return 0
```

- `page-12` → `12`；
- 解析失败返回 0。

**返回**：`int`。

## 2.6 `create_preview_dialog(parent, doc)`

```python
if not has_xelatex():
    raise RuntimeError(...)
QApplication.setOverrideCursor(Qt.WaitCursor)
try:
    dpr = parent.devicePixelRatioF() if parent is not None else 1.0
    pdf_path = export_preview_pdf(doc)
    pages = render_pdf_pages(pdf_path, width_px=int(PAGE_WIDTH * dpr))
finally:
    QApplication.restoreOverrideCursor()
```

逐行：

1. 没 xelatex 报错；
2. 鼠标变等待；
3. `dpr`：屏幕缩放比；
4. 编译；
5. 按物理像素渲染；
6. 恢复鼠标。

```python
dialog = QDialog(parent)
...
for page_path in pages:
    page = QLabel()
    page.setObjectName("previewPage")
    page.setAlignment(Qt.AlignCenter)
    pixmap = QPixmap(page_path)
    pixmap.setDevicePixelRatio(dpr)
    page.setPixmap(pixmap)
    host_layout.addWidget(page)
return dialog
```

构造对话框、滚动区、逐页 QLabel；设置 DPR。

**返回**：`QDialog`。

## 2.7 `show_compiled_preview(parent, doc)`

```python
try:
    dialog = create_preview_dialog(parent, doc)
except RuntimeError as exc:
    QMessageBox.critical(parent, "Preview failed", str(exc))
    return
dialog.exec_()
```

- 创建对话框；
- 失败弹窗；
- 成功 `exec_()`。

**返回**：`None`。

---

# Part 3 `gui/main_window.py` 逐行

> 下面直接使用 `A_main_window_逐行解释.md` 的正文。


> 对应提交：`641b628` 之后的代码；行号以当前文件为准。
> “逐行”按**可执行语句/逻辑块**解释；重复的 Qt 布局代码按块说明，不重复抄十遍 `addWidget`。
> 这个文件是 A 最重要、也最容易被追问的文件。
>
> 变量/函数符号含义另见：`A_逐行变量与函数词典.md`。

---

## 0. 先记住它的五个职责

```text
1. 管状态：image_paths / pre / regions / doc / page_sizes / undo
2. 管导入：Import / Add Images / Reorder / View Source
3. 管识别：Engine 分派 + 本地后台线程 + AI 同步
4. 管编辑：逐行写回 + 删除/合并/分页/撤销
5. 管输出：实时预览 + 导出 tex/pdf + 笔记
```

---

## 1. 文件头与导入（L1–L56）

### L1–L22 模块说明

说明文件职责、布局、编辑区实现、预览/导出。

### L24–L29

```python
from __future__ import annotations
import os
import re
import threading
import numpy as np
```

- `future`：延迟类型注解；
- `os`：路径/文件名；
- `re`：自然排序；
- `threading`：本地识别后台线程；
- `numpy`：图像数组。

### L31–L32

```python
from gui import torch_preload  # noqa: F401
```

**必须先于 PyQt5**：Windows 下先加载 torch 的 DLL，避免 `c10.dll` 初始化失败。

### L34–L47

```python
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
try:
    import paddleocr  # noqa: F401
except Exception:
    pass
```

逐行：

1. 关闭 PaddleX 的模型源联网检查；
2. 尝试提前 import `paddleocr`；
3. 必须在**主线程、PyQt5 之前**完成，否则后台线程首次创建 `TextRecognition` 会报 `PDX has already been initialized`；
4. 没装 paddleocr 也不影响 GUI 启动（后面的识别会报错）。

### L49–L56

```python
from PyQt5.QtCore import QObject, Qt, QTimer, pyqtSignal
...
from config import TEXT_CONF_THRESHOLD
from gui.exporter import compile_pdf, has_xelatex
from gui.preview_pane import PreviewPane
from main import pipeline
from preprocess.pipeline import load_image
```

- Qt 核心/控件；
- 文字低置信度阈值；
- PDF 导出；
- 右侧实时预览；
- 本地识别入口；
- 读图。

---

## 2. 顶层辅助函数

### `_icon_path()`（L59–L62）

```python
def _icon_path() -> str:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "assets", "board2tex.ico")
```

逐行：

1. `__file__`：当前文件路径；
2. 两次 `dirname`：`gui/` → 项目根目录；
3. 拼出绝对路径。

**返回**：`str`。只返回路径，不加载图片；加载由 `QIcon(...)` 完成。

### `_natural_key()`（L65–L68）

```python
def _natural_key(path: str):
    name = os.path.basename(path).lower()
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", name)]
```

作用：让 `board_2.png` 排在 `board_10.png` 前。

**返回**：`list[int | str]`，作为 `sorted(key=...)` 的排序键。

### `ndarray_to_qpixmap()`（L71–L84）

```python
if img.ndim == 2:
    h, w = img.shape
    qimg = QImage(img.data, w, h, w, QImage.Format_Grayscale8)
else:
    rgb = np.ascontiguousarray(img[:, :, ::-1])
    h, w, ch = rgb.shape
    qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
return QPixmap.fromImage(qimg.copy())
```

逐行：

1. 2D：灰度图，`Format_Grayscale8`，每行 `w` 字节；
2. 3D：OpenCV 是 BGR，Qt 要 RGB，`[:, :, ::-1]` 反转通道；
3. `ascontiguousarray`：保证内存连续，QImage 才能正确读；
4. 彩色每行 `3*w` 字节，`Format_RGB888`；
5. `.copy()`：QImage 只引用 NumPy 内存，必须复制，否则数组回收后花屏。

**返回**：`QPixmap`。

---

## 3. 本地识别后台 worker（L87–L134）

### `_LocalRecognitionWorker` 类

为什么用普通 `threading.Thread` 而不是 `QThread`：

- QThread + Paddle/Torch 模型在 Windows 退出时曾出现 `0xC0000409`；
- 普通线程 + Qt 信号实测正常。

### `__init__`（L99–L102）

```python
def __init__(self, paths, parent=None):
    super().__init__(parent)
    self._paths = list(paths)
    self._thread = None
```

- 保存待识别图片路径；
- 线程对象先置空。

**返回**：`None`。

### `start`（L104–L106）

```python
self._thread = threading.Thread(target=self._run, daemon=True)
self._thread.start()
```

- `daemon=True`：主程序退出时不阻塞；
- 启动 `_run`。

**返回**：`None`。

### `join`（L108–L110）

```python
if self._thread is not None:
    self._thread.join(timeout=timeout)
```

等待线程结束，最多 `timeout` 秒。

**返回**：`None`。

### `_run`（L112–L134）

```python
pres, regions_all, docs = [], [], []
total = len(self._paths)
try:
    for index, path in enumerate(self._paths, 1):
        self.progress.emit(...)
        try:
            pre, regions, doc = pipeline(path)
        except Exception as exc:
            self.failed.emit(os.path.basename(path), f"{type(exc).__name__}: {exc}")
            return
        pres.append(pre)
        regions_all.extend(regions)
        docs.append(doc)
    self.succeeded.emit((pres, regions_all, docs))
finally:
    self.done.emit()
```

逐行：

1. 初始化三个结果列表；
2. 逐张图；
3. 发进度信号；
4. 调 `pipeline`：
   - `preprocess` → `analyze_layout` → `compose_document`；
5. 失败：发 `failed`，带文件名和异常类型，然后 `return`；
6. 成功：累加结果；
7. 全部完成：发 `succeeded`，携带 `(pres, regions_all, docs)`；
8. `finally` 一定发 `done`。

**返回**：`None`；结果通过信号。

---

## 4. `MainWindow.__init__`（L137–L162）

```python
super().__init__()
self.setWindowTitle(...)
self.setWindowIcon(QIcon(_icon_path()))
self.resize(1440, 860)
self.setMinimumSize(1200, 680)
```

- 初始化 QMainWindow；
- 标题、图标；
- 默认/最小尺寸。

状态变量：

```python
self.image_paths = []
self.pre = None
self.regions = []
self.doc = None
self._page_sizes = []
self._page_labels = []
self._undo_stack = []
self._undo_btn = None
self.block_edits = {}
self._db = None
self._image_pixmaps = []
self._recognition_worker = None
self._pending_append = False
self._pending_paths = []
self._pending_before = 0
```

逐项：

- `image_paths`：导入图片；
- `pre`：第一张预处理结果；
- `regions`：所有 Region；
- `doc`：Document；
- `_page_sizes`：每页 Block 数；
- `_page_labels`：每页标题；
- `_undo_stack`：结构操作快照；
- `block_edits`：order → QLineEdit；
- `_db`：笔记库连接；
- `_image_pixmaps`：原图缩略图；
- `_recognition_worker`：后台线程；
- `_pending_*`：追加识别时回滚信息。

最后：

```python
self._build_ui()
```

**返回**：`None`。

---

## 5. `_build_ui`（L167–L299）

### 5.1 根布局

```python
central = QWidget()
central.setObjectName("root")
self.setCentralWidget(central)
root = QVBoxLayout(central)
```

- 中央 widget；
- QSS 用 `#root`；
- 竖直主布局。

### 5.2 标题区

```python
header = QHBoxLayout()
title = QLabel("Board2TeX")
badge = QLabel("MVP")
subtitle = QLabel("Whiteboard photos → compilable LaTeX · 板书照片 → LaTeX")
```

- 标题、MVP 徽章、副标题；
- 全部加到 header，最后 `addStretch()`。

### 5.3 按钮行

```python
for text, slot, role, tip in [...]:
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
```

逐行：

1. 每个按钮：文字、槽函数、角色、提示；
2. `class=primary/accent` 给 QSS 用；
3. 手型光标 + tooltip；
4. Undo 单独保存并禁用；
5. 点击连槽；
6. 加到按钮行。

按钮包括：

```text
Import / Add Images / View Source / Reorder / Undo /
Recognize / Export .tex / Export PDF / Save to Note / Notes
```

### 5.4 Engine 下拉框

```python
engine_label = QLabel("Engine")
self.engine_combo = QComboBox()
self.engine_combo.addItems(["Auto", "Local", "AI"])
self.engine_combo.setCurrentIndex(0)
self.engine_combo.setFixedWidth(88)
```

- `Auto` 默认；
- 固定宽 88。

```python
self.engine_combo.setToolTip(
    "Auto: AI if API is configured, else local / 自动\n"
    "Local: PaddleOCR + pix2tex, offline and faster / 本地\n"
    "AI: vision model, needs API and takes longer / AI"
)
```

解释三种模式。

### 5.5 左侧编辑卡片

```python
right_card = QFrame()
right_card.setObjectName("card")
right_layout = QVBoxLayout(right_card)
```

- 卡片容器，QSS 上白底/圆角。

```python
right_title = QLabel("Recognition · editable")
self.right_title = right_title
```

- 标题，后续 `_update_result_title` 会改。

```python
self.editor_area = QScrollArea()
self.editor_area.setObjectName("editorScroll")
self.editor_area.setWidgetResizable(True)
self.editor_area.setFrameShape(QFrame.NoFrame)
```

- 可滚动编辑区；
- 内容自适应宽度。

```python
editor_host = QWidget()
self.editor_layout = QVBoxLayout(editor_host)
...
self.editor_area.setWidget(editor_host)
right_layout.addWidget(self.editor_area, 1)
```

- `editor_layout` 是后面 `show_blocks()` 真正加行的地方。

```python
self._editor_hint = QLabel("Recognition results appear here...")
...
self.editor_layout.addWidget(self._editor_hint)
```

- 初始提示；识别后被清掉。

### 5.6 右侧实时预览 + 分隔条

```python
self.preview_pane = PreviewPane(self, on_open=self.on_preview)
splitter = QSplitter(Qt.Horizontal)
...
splitter.addWidget(right_card)
splitter.addWidget(self.preview_pane)
splitter.setSizes([700, 700])
```

- 左编辑、右预览；
- 两边各占一半；
- `on_open` 指向一次性大预览。

### 5.7 状态栏和主题

```python
self.statusBar().showMessage("Ready")
tex_ok = has_xelatex()
tex_status = QLabel("xelatex ready" if tex_ok else "xelatex not found — .tex only")
self.statusBar().addPermanentWidget(tex_status)
```

- 默认 Ready；
- 右侧常驻显示 xelatex 是否可用。

```python
from gui.style import apply_theme
app = QApplication.instance()
if app is not None:
    apply_theme(app)
```

- 控件建好后应用 QSS；
- 属性选择器依赖 `setProperty` 已经设置。

**返回**：`None`。

### `_add_card_shadow`（L302–L311）

```python
effect = QGraphicsDropShadowEffect(card)
effect.setBlurRadius(26)
effect.setOffset(0, 5)
effect.setColor(QColor(15, 23, 42, 26))
card.setGraphicsEffect(effect)
```

加一层淡投影，让卡片浮起来。

**返回**：`None`。

---

## 6. 编辑区 `show_blocks`（L316–L462）

这是 GUI 最核心的渲染函数。

### 6.1 清空 + 空状态

```python
self._clear_editor()
if not self.doc:
    hint = QLabel("Recognition results appear here...")
    ...
    return
```

- 先清空旧行；
- 没有 doc：显示提示，返回。

### 6.2 计算页标题边界

```python
blocks = self.doc["blocks"]
sizes = self._page_sizes or ([len(blocks)] if blocks else [])
self._page_headers = {}
acc = 0
for idx, size in enumerate(sizes):
    if size > 0:
        self._page_headers[acc] = idx
    acc += size
```

- `page_sizes` 决定每页多少块；
- `acc` 是每页第一行的 order；
- `_page_headers[order] = page_index`，用于插页标题。

### 6.3 遍历每个 Block

```python
for b in self.doc["blocks"]:
    if b["order"] in self._page_headers:
        ...
```

如果当前行是某页第一行，插入：

```text
Page 1 · filename
```

第 2 页起还加 “Merge into previous” 按钮。

### 6.4 风险判断

```python
if b["type"] == "formula":
    from recog.postprocess import braces_balanced
    risky = (not b["latex"].strip()) or (not braces_balanced(b["latex"]))
else:
    risky = 0.0 < conf < TEXT_CONF_THRESHOLD
```

- 公式：空或花括号不配对 → 标红；
- 文字：置信度低于 0.85 → 标红。

### 6.5 创建一行控件

```python
row = QFrame()
row.setObjectName("blockRow")
row_layout = QHBoxLayout(row)
```

- 每行一个卡片。

```python
order_label = QLabel(f"#{order}")
chip = QLabel("FORMULA" if b["type"] == "formula" else "TEXT")
conf_label = QLabel(f"{conf:.2f}")
```

- 行号；
- TEXT/FORMULA 标签；
- 置信度。

```python
edit = QLineEdit(b["latex"])
edit.setObjectName("blockEdit")
edit.setPlaceholderText("(empty)")
edit.setCursorPosition(0)
edit.textChanged.connect(lambda text, o=order: self._on_block_edited(o, text))
```

- 编辑框显示 `latex`；
- 光标拉到开头；
- 改动实时写回。

### 6.6 行内按钮

```python
up = QPushButton("↑")
down = QPushButton("↓")
merge = QPushButton("M")
split = QPushButton("P")
delete = QPushButton("×")
```

- ↑/↓：交换行；
- M：并入上一行；
- P：在此行前分页；
- ×：删除整行。

逐行连接：

```python
up.clicked.connect(lambda _=False, o=order: self._move_block(o, -1))
down.clicked.connect(lambda _=False, o=order: self._move_block(o, 1))
merge.clicked.connect(lambda _=False, o=order: self._merge_row(o))
split.clicked.connect(lambda _=False, o=order: self._split_page(o))
delete.clicked.connect(lambda _=False, o=order: self._delete_block(o))
```

`o=order` 是为了闭包捕获当前行号，避免循环变量晚绑定。

### 6.7 添加到编辑区

```python
row_layout.addWidget(order_label)
row_layout.addWidget(chip)
row_layout.addWidget(conf_label)
row_layout.addWidget(edit, 1)
row_layout.addWidget(up)
row_layout.addWidget(down)
row_layout.addWidget(merge)
row_layout.addWidget(split)
row_layout.addWidget(delete)
self.editor_layout.addWidget(row)
self.block_edits[order] = edit
```

- `edit` 拉伸因子 1，占剩余空间；
- `block_edits` 保存 order → 输入框，方便后续查找。

最后加图例：

```python
legend = QLabel("Red = needs review ...")
self.editor_layout.addWidget(legend)
```

**返回**：`None`。

---

## 7. 结构操作

### `_clear_editor`（L472–L480）

```python
while self.editor_layout.count():
    item = self.editor_layout.takeAt(0)
    widget = item.widget()
    if widget is not None:
        widget.setParent(None)
        widget.deleteLater()
self.block_edits.clear()
```

逐个移除控件并 `deleteLater`，清空映射。

### `_move_block`（L482–L505）

```python
if order + delta < 0 or order + delta >= len(self.doc["blocks"]):
    return
from compose.builder import move_block
self._clear_undo()
self.doc["blocks"], self._page_sizes = move_block(...)
self._rebuild_tex()
```

- 越界直接返回；
- 调 builder 的 `move_block`；
- 清空撤销（文本/顺序改变）；
- 重建 tex。

```python
scroll = self.editor_area.verticalScrollBar().value()
self.show_blocks()
QTimer.singleShot(0, lambda: self.editor_area.verticalScrollBar().setValue(scroll))
```

- 记录滚动位置；
- 重绘后恢复，避免跳动；
- `singleShot(0)` 等布局完成。

```python
self.preview_pane.compile_now(...)
```

立即刷新预览。

### 撤销栈

`_push_undo`（L507–L518）：

```python
self._undo_stack.append((
    [dict(b) for b in self.doc["blocks"]],
    list(self._page_sizes),
    list(self._page_labels),
))
if len(self._undo_stack) > 20:
    self._undo_stack.pop(0)
```

保存 blocks / page_sizes / page_labels 的副本；最多 20 步。

`_clear_undo`：清空。
`_update_undo_btn`：有栈就启用 Undo。
`_undo`（L528–L539）：

```python
blocks, sizes, labels = self._undo_stack.pop()
self.doc["blocks"] = blocks
self._page_sizes = sizes
self._page_labels = labels
self._rebuild_tex()
self.show_blocks()
self.preview_pane.compile_now(...)
```

恢复快照，重建，刷新。

### `_merge_row`（L541–L553）

```python
if not self.doc or order <= 0:
    return
from compose.builder import merge_row
self._push_undo()
self.doc["blocks"], self._page_sizes = merge_row(...)
```

- 第 0 行不能并入上一行；
- push undo；
- 调 builder。

```python
for i, size in enumerate(list(self._page_sizes)):
    if size == 0:
        del self._page_sizes[i]
        if i < len(self._page_labels):
            del self._page_labels[i]
        break
```

跨页合并可能把源页清空：删空页和标签。

### `_delete_block`（L563–L594）

```python
if not self.doc: return
if order < 0 or order >= len(...): return
from compose.builder import delete_block
if not self._page_sizes:
    self._page_sizes = [len(self.doc["blocks"])]
```

- 边界检查；
- 兜底页大小。

```python
page, acc = None, 0
for p, size in enumerate(self._page_sizes):
    acc += size
    if order < acc:
        page = p
        break
old_pages = len(self._page_sizes)
```

找到被删行属于第几页，记录旧页数。

```python
self._push_undo()
self.doc["blocks"], self._page_sizes = delete_block(...)
if len(self._page_sizes) < old_pages and page is not None:
    del self._page_labels[page]
```

- push undo；
- 调 builder；
- 如果空页被移除，同步删标签。

```python
self._rebuild_tex()
self.show_blocks()
self.preview_pane.compile_now(...)
```

### `_merge_page`（L596–L615）

```python
if page_index <= 0: return
self._push_undo()
self.doc["blocks"], self._page_sizes = merge_page(...)
self._page_labels[page_index - 1] = ...
del self._page_labels[page_index]
```

把第 N 页并入上一页：
- 页大小相加；
- 标签合并；
- 删除被并页标签。

### `_split_page`（L617–L642）

```python
start, page, offset = 0, None, 0
for p, size in enumerate(self._page_sizes):
    if order < start + size:
        page, offset = p, order - start
        break
    start += size
if page is None or offset <= 0:
    return
```

找到 order 所在页和页内偏移；页首分页无意义。

```python
self._push_undo()
self.doc["blocks"], self._page_sizes = split_page_at(...)
if page < len(self._page_labels):
    base = self._page_labels[page]
    self._page_labels[page:page + 1] = [f"{base} · 上", f"{base} · 下"]
```

拆页，标签一分为二。

---

## 8. 编辑写回与重建

### `_on_block_edited`（L644–L654）

```python
if not self.doc: return
self._clear_undo()
for b in self.doc["blocks"]:
    if b["order"] == order:
        b["latex"] = text
        break
self._rebuild_tex()
self.preview_pane.schedule(self.doc["tex_source"])
```

逐行：

1. 没有 doc 返回；
2. 改文字后旧撤销快照不安全 → 清空；
3. 找到对应 Block，写回 `latex`；
4. 重建 tex；
5. **防抖**预览（不是立即编译）。

### `_current_body`（L656–L671）

```python
blocks = self.doc["blocks"]
sizes = self._page_sizes or ([len(blocks)] if blocks else [])
pages = []
start = 0
for size in sizes:
    part = blocks[start:start + size]
    start += size
    if part:
        pages.append(build_body(part))
return "\n\n\\newpage\n\n".join(p for p in pages if p.strip())
```

逐行：

1. 取 blocks；
2. 没有 page_sizes 就当成一页；
3. 按页切片；
4. 每页调 `build_body`；
5. 页间用 `\newpage` 连接。

**返回**：`str`，不含模板头尾。

### `_rebuild_tex`（L673–L679）

```python
from compose.template import TEMPLATE
self.doc["tex_source"] = TEMPLATE.replace("% BODY", self._current_body())
```

- 用当前 blocks 重建正文；
- 套模板；
- 写回 `doc["tex_source"]`。

**返回**：`None`。

### `_get_db`（L681–L688）

```python
if self._db is None:
    from vault.db import init_db
    os.makedirs("vault", exist_ok=True)
    self._db = init_db(os.path.join("vault", "board2tex.db"))
return self._db
```

懒加载 SQLite，第一次用时建库。

**返回**：`sqlite3.Connection`。

### `closeEvent`（L957–L966）

```python
if self._db is not None:
    self._db.close()
    self._db = None
if self._recognition_worker is not None:
    self._recognition_worker.join(timeout=2.0)
self.preview_pane.shutdown()
super().closeEvent(event)
```

关窗顺序：

1. 关笔记库；
2. 等识别线程（最多 2s）；
3. 等预览线程池；
4. 交给父类。

**返回**：`None`。

---

## 9. 导入与追加

### `on_import`（L693–L721）

```python
paths, _ = QFileDialog.getOpenFileNames(...)
if not paths: return
paths = sorted(paths, key=_natural_key)
self.image_paths = paths
```

- 选图；
- 自然排序；
- 替换 `image_paths`。

```python
self.pre = None
self.regions = []
self.doc = None
self._page_sizes = []
self._page_labels = []
self._clear_undo()
self.show_blocks()
self.preview_pane.clear()
self.right_title.setText("Recognition · editable")
```

换图后旧结果全部作废，避免“图是新的、编辑区还是旧图”。

```python
self._image_pixmaps = []
self._load_pixmaps(paths)
self.statusBar().showMessage(f"Imported {len(paths)} image(s); recognizing…")
self.on_recognize()
```

加载缩略图，自动识别。

### `_load_pixmaps`（L724–L728）

```python
for path in paths:
    try:
        self._image_pixmaps.append(ndarray_to_qpixmap(load_image(path)))
    except Exception:
        self._image_pixmaps.append(QPixmap())
```

逐张读图转 QPixmap；坏图放空 QPixmap，保证索引对齐。

### `on_add_images`（L731–L799）

```python
paths, _ = QFileDialog.getOpenFileNames(...)
new_paths = sorted(paths, key=_natural_key)
```

选新图并排序。

```python
if not self.image_paths:
    ...  # 等同于首次导入
```

没有旧图：直接设 paths，clear，识别。

```python
before = len(self.image_paths)
self.image_paths.extend(new_paths)
self._load_pixmaps(new_paths)
```

记录旧数量，追加路径/缩略图。

```python
from recog import vlm
mode = self._engine_mode()
use_ai = (mode == "ai") or (mode == "auto" and vlm.is_configured())
```

判断走 AI 还是本地。

AI 分支：

```python
if not vlm.is_configured(): 弹窗; 回滚; return
docs = self._ai_recognize_paths(new_paths)
if docs is None: 回滚; return
```

AI 失败：删掉刚追加的路径/缩略图，保持状态一致。

本地分支：

```python
self._start_local_recognition(new_paths, append=True)
return
```

后台识别，成功后走 `_on_local_succeeded`。

AI 成功后：

```python
if self.doc is None:
    self.doc, self._page_sizes = merge_documents(docs)
    self._page_labels = [basename...]
else:
    self.doc["blocks"], self._page_sizes = append_documents(...)
    self._page_labels.extend(...)
```

首次：合并；已有 doc：只追加新页。

```python
self._clear_undo()
self._rebuild_tex()
self.show_blocks()
self._update_result_title()
self.preview_pane.compile_now(...)
```

刷新。

---

## 10. 排序与查看

### `on_reorder_images`（L801–L819）

```python
if len(self._page_sizes) < 2: 提示; return
titles = self._page_labels or [...]
dialog = OrderDialog(self, titles, None)
if dialog.exec_() != QDialog.Accepted: return
order = dialog.order()
if order == list(range(len(order))): return
self._apply_page_order(order)
```

- 少于两页不弹；
- 打开排序对话框；
- 顺序没变直接返回；
- 否则应用。

### `_apply_page_order`（L821–L836）

```python
if not self.doc: return
from compose.builder import reorder_pages
self._clear_undo()
self.doc["blocks"], self._page_sizes = reorder_pages(...)
if len(self._page_labels) == len(order):
    self._page_labels = [self._page_labels[i] for i in order]
self._rebuild_tex()
self.show_blocks()
self.preview_pane.compile_now(...)
```

- 只重排页，不重新识别；
- 标签跟着页走；
- 重建/刷新。

### `on_view_image`（L838–L845）

```python
if not self._image_pixmaps: 提示; return
from gui.image_view import show_image_dialog
titles = [basename(p) ...]
show_image_dialog(self, self._image_pixmaps, titles)
```

打开原图查看器。

---

## 11. Engine 与识别

### `_engine_mode`（L847–L849）

```python
return self.engine_combo.currentText().strip().lower()
```

**返回**：`"auto" | "local" | "ai"`。

### `on_recognize`（L851–L870）

```python
if not self.image_paths: 提示; return
mode = self._engine_mode()
if mode == "local":
    self.on_run(); return
if mode == "ai":
    self.on_ai_recognize(); return
from recog import vlm
if vlm.is_configured():
    self.on_ai_recognize()
else:
    self.on_run()
```

分派：

- Local → 本地；
- AI → AI；
- Auto → 有 key AI，否则本地。

### `on_run`（L872–L876）

```python
if not self.image_paths: 提示; return
self._start_local_recognition(self.image_paths, append=False)
```

启动本地后台识别。

### `_start_local_recognition`（L878–L896）

```python
if self._recognition_worker is not None:
    return
self._pending_append = append
self._pending_paths = list(paths)
self._pending_before = len(self.image_paths) - len(paths) if append else 0
```

- 已有任务不重入；
- 记录 append、路径、回滚起点。

```python
worker = _LocalRecognitionWorker(paths, self)
worker.progress.connect(self.statusBar().showMessage)
worker.succeeded.connect(self._on_local_succeeded)
worker.failed.connect(self._on_local_failed)
worker.done.connect(self._on_local_finished)
self._recognition_worker = worker
self.setEnabled(False)
worker.start()
```

- 创建 worker；
- 连信号；
- 禁用界面（事件循环仍在跑）；
- 启动线程。

**返回**：`None`。

### `_on_local_succeeded`（L898–L940）

```python
pres, regions_all, docs = result
paths = self._pending_paths
```

拆结果。

追加分支：

```python
if self._pending_append:
    from compose.builder import append_documents, merge_documents
    self.regions.extend(regions_all)
    if self.doc is None:
        self.pre = pres[0] if pres else None
        self.doc, self._page_sizes = merge_documents(docs)
        self._page_labels = [basename...]
    else:
        self.doc["blocks"], self._page_sizes = append_documents(...)
        self._page_labels.extend(...)
    ...
    return
```

- 追加 Region；
- 首次：合并 docs；
- 已有 doc：只追加；
- 刷新/预览。

非追加分支：

```python
self.pre = pres[0] if pres else None
self.regions = regions_all
self.doc, self._page_sizes = merge_documents(docs)
self._page_labels = [basename...]
...
```

替换整个文档。

### `_on_local_failed`（L942–L948）

```python
if self._pending_append:
    del self.image_paths[self._pending_before:]
    del self._image_pixmaps[self._pending_before:]
QMessageBox.critical(self, "Recognition failed", f"{name}\n{message}")
```

追加失败回滚图片，弹窗。

### `_on_local_finished`（L950–L955）

```python
worker = self._recognition_worker
self._recognition_worker = None
self.setEnabled(True)
if worker is not None:
    worker.join(timeout=1.0)
```

清 worker、恢复界面、join。

---

## 12. AI 识别

### `on_ai_recognize`（L967–L1002）

```python
if not self.image_paths: 提示; return
from recog import vlm
if not vlm.is_configured(): 弹窗; return
docs = self._ai_recognize_paths(self.image_paths)
if docs is None: return
```

- 检查 key；
- 逐张 AI 识别；
- 失败返回。

```python
self.doc, self._page_sizes = merge_documents(docs)
self._page_labels = [basename...]
self.regions = []
...
```

AI 不产生 Region，清空 `regions`。

### `_ai_recognize_paths`（L1004–L1038）

```python
docs = []
self.setEnabled(False)
try:
    for index, path in enumerate(paths, 1):
        self.statusBar().showMessage(...)
        QApplication.processEvents()
        try:
            pre = preprocess(path)
            image = vlm.prepare_for_vlm(pre["binary"])
            blocks = vlm.transcribe_array(image)
        except Exception as exc:
            弹窗; return None
        body = build_body(blocks)
        docs.append({"blocks": blocks, "tex_source": TEMPLATE.replace("% BODY", body)})
finally:
    self.setEnabled(True)
return docs
```

逐行：

1. 结果列表；
2. 禁用界面；
3. 逐张：
   - 更新状态；
   - `processEvents` 让界面刷新；
   - 预处理；
   - 准备图片（base64/缩放）；
   - 调 VLM；
   - 失败弹窗返回 `None`；
4. 成功：`build_body` + 模板 → Document；
5. 恢复界面；
6. 返回 docs。

**返回**：`list[dict] | None`。

---

## 13. 预览、导出、笔记

### `_update_result_title`（L1040–L1046）

```python
blocks = self.doc["blocks"] if self.doc else []
n_formula = sum(...)
self.right_title.setText(f"Recognition · {len(blocks)} line(s) (formula {n_formula}, {len(self.image_paths)} image(s))")
```

更新标题统计。

### `on_preview`（L1048–L1057）

```python
if not self.doc: 提示; return
self._rebuild_tex()
from gui.preview import show_compiled_preview
show_compiled_preview(self, self.doc)
```

先重建，再编译弹窗。

### `on_export_tex`（L1059–L1071）

```python
if not self.doc: 提示; return
path, _ = QFileDialog.getSaveFileName(...)
if not path: return
self._rebuild_tex()
from gui.exporter import export_tex
export_tex(self.doc, path)
self.statusBar().showMessage(...)
```

导出前必须重建。

### `on_export_pdf`（L1073–L1101）

```python
if not self.doc: 提示; return
if not has_xelatex(): 提示; return
path, _ = QFileDialog.getSaveFileName(...)
if not path: return
self._rebuild_tex()
export_tex(self.doc, path)
out_dir = dirname(abspath(path))
try:
    pdf = compile_pdf(path, out_dir)
except RuntimeError as e:
    弹窗; return
self.statusBar().showMessage(...)
```

- 检查 xelatex；
- 写 tex；
- 编译；
- 失败弹窗；
- 成功提示。

### `on_save_note`（L1103–L1145）

```python
if not self.doc: 提示; return
body = self._current_body()
if not body.strip(): 提示; return
```

取当前正文。

```python
from vault.db import append_to_note, create_note, list_notes
con = self._get_db()
notes = list_notes(con)
```

读笔记列表。

```python
labels = [...]
new_label = "＋ New note…"
choice, ok = QInputDialog.getItem(...)
if not ok: return
```

选已有或新建。

```python
if choice == new_label:
    title, ok = QInputDialog.getText(...)
    note_id = create_note(con, title)
else:
    index = labels.index(choice)
    note_id, note_title, _ = notes[index]
append_to_note(con, note_id, body)
```

新建/选择后追加。

### `on_show_notes`（L1147–L1159）

```python
con = self._get_db()
from gui.notes_dialog import NotesDialog
NotesDialog(self, con).exec_()
```

打开笔记窗口。

---

## 14. `__main__`（L1162–L1172）

```python
QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
app = QApplication([])
app.setApplicationName("Board2TeX")
app.setWindowIcon(QIcon(_icon_path()))
window = MainWindow()
window.show()
app.exec_()
```

逐行：

1. 开启高 DPI 缩放；
2. 创建 QApplication；
3. 应用名；
4. 图标；
5. 主窗口；
6. 显示；
7. 进入事件循环。

---

## 15. 返回值总结

| 方法 | 返回 |
|---|---|
| `_icon_path` | `str` |
| `_natural_key` | `list[int | str]` |
| `ndarray_to_qpixmap` | `QPixmap` |
| `_LocalRecognitionWorker.__init__/start/join/_run` | `None`（信号返回结果） |
| `MainWindow.__init__` | `None` |
| `_build_ui` | `None` |
| `_add_card_shadow` | `None` |
| `show_blocks` | `None` |
| `_clear_editor` | `None` |
| `_move_block` | `None` |
| `_push_undo/_clear_undo/_update_undo_btn/_undo` | `None` |
| `_merge_row/_delete_block/_merge_page/_split_page` | `None` |
| `_on_block_edited` | `None` |
| `_current_body` | `str` |
| `_rebuild_tex` | `None` |
| `_get_db` | `sqlite3.Connection` |
| `closeEvent` | `None` |
| `on_import` | `None` |
| `_load_pixmaps` | `None` |
| `on_add_images` | `None` |
| `on_reorder_images` | `None` |
| `_apply_page_order` | `None` |
| `on_view_image` | `None` |
| `_engine_mode` | `str` |
| `on_recognize` | `None` |
| `on_run` | `None` |
| `_start_local_recognition` | `None` |
| `_on_local_succeeded` | `None` |
| `_on_local_failed` | `None` |
| `_on_local_finished` | `None` |
| `on_ai_recognize` | `None` |
| `_ai_recognize_paths` | `list[dict] | None` |
| `_update_result_title` | `None` |
| `on_preview` | `None` |
| `on_export_tex` | `None` |
| `on_export_pdf` | `None` |
| `on_save_note` | `None` |
| `on_show_notes` | `None` |

---

## 16. 一句话答辩

> `main_window.py` 是集成中心：管理三类状态，负责导入、Engine 分派、本地后台识别、逐行编辑、删除/合并/分页/撤销、实时预览、导出和笔记；所有操作最终都落到 `doc["blocks"]` + `_page_sizes`，再由 `_rebuild_tex()` 生成 `tex_source`。

---

# Part 4 `gui/preview_pane.py` 逐行

> 下面直接使用 `A_preview_pane_逐行解释.md` 的正文。


> 对应提交：`641b628` 之后的代码。
> “逐行”按**可执行语句/逻辑块**解释；空行、纯括号换行合并说明。
> 这个文件只负责“主界面右侧实时预览”，不负责一次性预览弹窗（那是 `gui/preview.py`）。
>
> 变量/函数符号含义另见：`A_逐行变量与函数词典.md`。

---

## 1. 文件头与依赖（L1–L34）

```python
"""gui/preview_pane.py —— 主界面里的实时编译预览(维护: A 胡秉善)"""
```

模块说明：

- 为什么单独一个文件：
  1. 防抖：停止输入 300ms 后才编译；
  2. 后台线程：编译在 `QThreadPool`；
  3. 只显示最新一次结果。

```python
from __future__ import annotations
```

延迟解析类型注解，允许 `str | None` 这类写法。

```python
import glob
import os
import shutil
```

- `glob`：找 `data/preview/live_*` 旧目录；
- `os`：路径拼接；
- `shutil`：删除旧目录。

```python
from gui import torch_preload  # noqa: F401
```

**必须早于 PyQt5**：先加载 torch 的 DLL，避免 Windows `c10.dll` 初始化失败。

```python
from PyQt5.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, pyqtSignal
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (...)
```

- `QObject`：信号载体；
- `QRunnable`：线程池任务；
- `QThreadPool`：后台线程池；
- `QTimer`：防抖/延迟；
- `pyqtSignal`：跨线程发结果；
- `QPixmap`：显示页面图片；
- 其余是布局/控件。

```python
from gui.exporter import has_xelatex
from gui.preview import export_preview_pdf, render_pdf_pages
```

复用：

- `has_xelatex()`：检查环境；
- `export_preview_pdf()`：tex → PDF；
- `render_pdf_pages()`：PDF → PNG。

```python
LIVE_DIR = os.path.join("data", "preview")
DEBOUNCE_MS = 300
MIN_PANE_WIDTH = 260
```

- 实时预览输出目录；
- 防抖 300ms；
- 右侧面板最小宽度。

---

## 2. `_Signals`（L37–L39）

```python
class _Signals(QObject):
    done = pyqtSignal(int, list, int)
    failed = pyqtSignal(int, str)
```

作用：后台 `_CompileTask` 不能直接改 GUI，只能发信号。

- `done(generation, pages, width)`：
  - `generation`：第几代任务；
  - `pages`：PNG 路径列表；
  - `width`：渲染宽度。
- `failed(generation, message)`：失败信息。

**返回**：类本身没有普通方法；只有信号。

---

## 3. `_CompileTask`（L42–L61）

```python
class _CompileTask(QRunnable):
    """后台任务: tex -> PDF -> 逐页 PNG。"""
```

`QRunnable` 是丢进 `QThreadPool` 的任务。

### `__init__`（L45–L52）

```python
def __init__(self, generation, tex_source, out_dir, width_px, signals):
    super().__init__()
    self.generation = generation
    self.doc = {"tex_source": tex_source}
    self.out_dir = out_dir
    self.width_px = width_px
    self.signals = signals
```

逐行：

1. `super().__init__()`：初始化 QRunnable；
2. `generation`：任务代号，用来丢弃旧结果；
3. `self.doc`：`export_preview_pdf` 需要 `doc["tex_source"]`，所以包成字典；
4. `out_dir`：本次输出目录；
5. `width_px`：目标像素宽；
6. `signals`：回主线程的信号对象。

**返回**：构造函数返回 `None`。

### `run`（L54–L61）

```python
def run(self):
    try:
        pdf_path = export_preview_pdf(self.doc, self.out_dir)
        pages = render_pdf_pages(pdf_path, self.out_dir, width_px=self.width_px)
    except Exception as exc:
        self.signals.failed.emit(self.generation, str(exc))
        return
    self.signals.done.emit(self.generation, pages, self.width_px)
```

逐行：

1. 后台线程执行；
2. `export_preview_pdf`：写 `preview.tex` → 调 pdflatex/xelatex → 返回 PDF 路径；
3. `render_pdf_pages`：pdftoppm → PNG 路径列表；
4. 任一步异常：发 `failed`，然后 `return`；
5. 成功：发 `done`。

**返回**：`None`；结果通过信号发出。

---

## 4. `PreviewPane.__init__`（L67–L101）

```python
def __init__(self, parent=None, on_open=None):
```

- `parent`：Qt 父控件；
- `on_open`：点 Expand 时的回调（主窗口的 `on_preview`）。

```python
super().__init__(parent)
self.setObjectName("card")
self._on_open = on_open
```

- 初始化 QFrame；
- 设置对象名，QSS 用 `QFrame#card` 上样式；
- 保存回调。

```python
self._tex = None
self._last_compiled = None
self._generation = 0
self._busy = False
self._pending = False
```

- `_tex`：当前待编译 tex；
- `_last_compiled`：上次成功编译的 tex，内容相同就不重复编译；
- `_generation`：代际号；
- `_busy`：是否有任务在跑；
- `_pending`：编译期间是否又有新编辑。

```python
self._pixmaps = []
self._pdf_path = None
self._page_dir = None
self._rendered_width = 0
```

- 页面 QPixmap 列表；
- 当前 PDF 路径；
- 页面目录；
- 上次渲染的物理宽度。

```python
self._signals = _Signals()
self._signals.done.connect(self._on_done)
self._signals.failed.connect(self._on_failed)
```

创建信号对象，接到主线程槽。

```python
self._timer = QTimer(self)
self._timer.setSingleShot(True)
self._timer.setInterval(DEBOUNCE_MS)
self._timer.timeout.connect(self._compile_latest)
```

防抖定时器：只触发一次，300ms 后调用 `_compile_latest`。

```python
self._scale_timer = QTimer(self)
self._scale_timer.setSingleShot(True)
self._scale_timer.setInterval(60)
self._scale_timer.timeout.connect(self._render_pages)
```

拖动分隔条时，60ms 后先快速缩放。

```python
self._sharpen_timer = QTimer(self)
self._sharpen_timer.setSingleShot(True)
self._sharpen_timer.setInterval(350)
self._sharpen_timer.timeout.connect(self._sharpen)
```

停手 350ms 后，按新宽度重新渲染，避免模糊。

```python
self._build_ui()
```

构建界面。

**返回**：`None`。

---

## 5. `_build_ui`（L104–L159）

逐块：

```python
layout = QVBoxLayout(self)
layout.setContentsMargins(14, 12, 14, 14)
layout.setSpacing(8)
```

外层竖直布局，设置边距和间距。

```python
head = QHBoxLayout()
title = QLabel("Live Preview")
title.setObjectName("cardTitle")
self._status = QLabel("Waiting for recognition")
self._status.setObjectName("previewStatus")
```

标题和状态标签；`_status` 后面会显示 `Compiling…`、`Page 1 / N`、`Compile failed`。

```python
self._zoom = 1.0
self._zoom_label = QLabel("100%")
```

当前缩放比例和显示文字。

```python
zoom_out = QPushButton("−")
...
zoom_out.clicked.connect(lambda: self._set_zoom(self._zoom / 1.25))
```

缩小按钮，每次除以 1.25。

```python
zoom_in = QPushButton("+")
...
zoom_in.clicked.connect(lambda: self._set_zoom(self._zoom * 1.25))
```

放大按钮。

```python
self._zoom_btn = QPushButton("Expand")
...
self._zoom_btn.clicked.connect(self._open_large)
self._zoom_btn.setEnabled(False)
```

Expand 按钮：打开大预览；没内容时禁用。

```python
head.addWidget(title)
...
layout.addLayout(head)
```

把标题、状态、缩放按钮加入顶部行。

```python
self._scroll = QScrollArea()
self._scroll.setObjectName("previewScroll")
self._scroll.setWidgetResizable(True)
self._scroll.setMinimumWidth(MIN_PANE_WIDTH)
```

滚动区，最小宽度 260。

```python
self._host = QWidget()
self._host.setObjectName("previewHost")
self._host_layout = QVBoxLayout(self._host)
...
self._host_layout.addStretch()
self._scroll.setWidget(self._host)
layout.addWidget(self._scroll, 1)
```

页面容器，末尾加 stretch，把页面顶到上面。

**返回**：`None`。

---

## 6. 对外 API

### `clear`（L162–L175）

```python
def clear(self):
    self._timer.stop()
    self._scale_timer.stop()
    self._sharpen_timer.stop()
```

停止所有定时器。

```python
    self._tex = None
    self._last_compiled = None
    self._pixmaps = []
    self._pdf_path = None
    self._page_dir = None
    self._rendered_width = 0
```

清空状态。

```python
    self._clear_pages()
    self._status.setText("Waiting for recognition")
    self._zoom_btn.setEnabled(False)
```

清空页面控件，恢复提示，禁用 Expand。

**返回**：`None`。

### `schedule`（L177–L184）

```python
def schedule(self, tex_source):
    self._tex = tex_source
    if not has_xelatex():
        self._status.setText("xelatex not installed")
        return
    self._status.setText("Editing…")
    self._timer.start()
```

逐行：

1. 保存最新 tex；
2. 没有 xelatex：提示并返回；
3. 有：状态改 `Editing…`；
4. 启动 300ms 定时器。

**返回**：`None`。注意：这里**不立即编译**。

### `compile_now`（L186–L190）

```python
def compile_now(self, tex_source):
    self._tex = tex_source
    self._timer.stop()
    self._compile_latest()
```

用于识别完成/结构操作后：不等防抖，立即编译。

### `shutdown`（L192–L197）

```python
def shutdown(self):
    self._timer.stop()
    self._scale_timer.stop()
    self._sharpen_timer.stop()
    QThreadPool.globalInstance().waitForDone(5000)
```

关窗时停止定时器，并最多等 5 秒让后台编译结束，避免 Qt 销毁运行中的任务导致崩溃。

**返回**：`None`。

---

## 7. 内部编译逻辑

### `_compile_latest`（L200–L221）

```python
if not self._tex:
    return
```

没有 tex，直接返回。

```python
if self._busy:
    self._pending = True
    return
```

已有任务在跑：记 `_pending`，等当前任务结束再编最新。

```python
if self._tex == self._last_compiled:
    return
```

内容没变，不重复编。

```python
if not has_xelatex():
    self._status.setText("xelatex not installed — preview unavailable")
    return
```

没装 xelatex，提示。

```python
self._busy = True
self._generation += 1
self._status.setText("Compiling…")
out_dir = os.path.join(LIVE_DIR, f"live_{self._generation}")
self._clean_old_dirs(out_dir)
```

- 标记 busy；
- 代际号 +1；
- 状态；
- 本次输出目录；
- 清理旧目录。

```python
QThreadPool.globalInstance().start(
    _CompileTask(self._generation, self._tex, out_dir,
                 self._target_pixel_width(), self._signals)
)
```

把任务丢线程池；`_target_pixel_width()` 是物理像素宽。

**返回**：`None`。

### `_clean_old_dirs`（L223–L228）

```python
os.makedirs(keep, exist_ok=True)
for path in glob.glob(os.path.join(LIVE_DIR, "live_*")):
    if os.path.abspath(path) == os.path.abspath(keep):
        continue
    shutil.rmtree(path, ignore_errors=True)
```

创建当前目录；删除除当前目录外的所有 `live_*`。

### `_on_done`（L230–L248）

```python
self._busy = False
if generation != self._generation:
    return
```

任务结束；如果代号不是最新，丢弃旧结果。

```python
if self._pending:
    self._pending = False
    self._compile_latest()
    return
```

编译期间又编辑过：立即编最新，不显示旧图。

```python
self._page_dir = os.path.dirname(pages[0]) if pages else None
self._pdf_path = os.path.join(self._page_dir, "preview.pdf") ...
self._rendered_width = width
self._pixmaps = [QPixmap(p) for p in pages]
self._render_pages()
self._last_compiled = self._tex
self._status.setText(f"Page 1 / {len(pages)}")
self._zoom_btn.setEnabled(True)
```

保存目录/PDF/宽度，转 QPixmap，上屏，记录已编译 tex，更新状态，启用 Expand。

### `_on_failed`（L250–L264）

```python
self._busy = False
if generation != self._generation:
    return
if self._pending:
    self._pending = False
    self._compile_latest()
    return
```

只处理最新一代；有 pending 就先重编。

```python
self._clear_pages()
self._status.setText("Compile failed")
error = QLabel(message.splitlines()[0][:120])
error.setObjectName("previewError")
error.setWordWrap(True)
self._host_layout.insertWidget(0, error)
self._zoom_btn.setEnabled(False)
```

清空页面，显示第一行错误，禁用 Expand。

### `_clear_pages`（L266–L273）

```python
while self._host_layout.count():
    item = self._host_layout.takeAt(0)
    widget = item.widget()
    if widget is not None:
        widget.setParent(None)
        widget.deleteLater()
self._host_layout.addStretch()
```

逐个移除页面控件，最后补回 stretch。

---

## 8. 尺寸、DPR、渲染

### `_target_width`（L275–L278）

```python
fit_width = max(self._scroll.viewport().width() - 30, MIN_PANE_WIDTH)
return max(int(fit_width * self._zoom), 50)
```

返回逻辑显示宽度：栏宽 × 缩放，最小 50。

### `_dpr`（L280–L282）

```python
return float(self.devicePixelRatioF() or 1.0)
```

返回屏幕缩放比，1.0/1.25/1.5/2.0。

### `_target_pixel_width`（L284–L286）

```python
return max(int(self._target_width() * self._dpr()), 50)
```

物理像素宽 = 逻辑宽 × DPR。

### `_render_pages`（L288–L306）

```python
self._clear_pages()
dpr = self._dpr()
target_px = self._target_pixel_width()
```

清空旧页面，算 DPR 和目标物理宽。

```python
for pixmap in self._pixmaps:
    if pixmap.width() == target_px:
        pm = pixmap
    else:
        pm = pixmap.scaledToWidth(target_px, Qt.SmoothTransformation)
    pm.setDevicePixelRatio(dpr)
    label = QLabel()
    label.setObjectName("livePage")
    label.setAlignment(Qt.AlignCenter)
    label.setPixmap(pm)
    self._host_layout.insertWidget(self._host_layout.count() - 1, label)
```

逐页：

- 宽度已匹配就用原图，否则平滑缩放；
- 设置 DPR；
- 放进 QLabel；
- 插到 stretch 之前。

```python
if self._pdf_path and abs(self._rendered_width - target_px) > int(8 * dpr):
    self._sharpen_timer.start()
```

尺寸变化较大：350ms 后重新渲染清晰版。

### `_sharpen`（L308–L323）

```python
if not self._pdf_path or not self._page_dir:
    return
target = self._target_pixel_width()
if abs(self._rendered_width - target) <= int(8 * self._dpr()):
    return
try:
    pages = render_pdf_pages(self._pdf_path, self._page_dir, width_px=target)
except Exception:
    return
self._pixmaps = [QPixmap(p) for p in pages]
self._rendered_width = target
self._render_pages()
```

按新宽度重新 pdftoppm 渲染；失败就保留旧图。

### `_set_zoom`（L325–L330）

```python
self._zoom = max(0.6, min(3.0, value))
self._zoom_label.setText(f"{self._zoom * 100:.0f}%")
if self._pixmaps:
    self._render_pages()
```

限制 0.6~3.0，更新标签，重绘。

### `resizeEvent`（L332–L335）

```python
super().resizeEvent(event)
if self._pixmaps:
    self._scale_timer.start()
```

窗口尺寸变化：60ms 后先缩放。

### `_open_large`（L337–L339）

```python
if self._on_open is not None and self._pixmaps:
    self._on_open()
```

调用主窗口回调，打开大预览。

---

## 9. 返回值总结

| 方法 | 返回 |
|---|---|
| `_Signals` | 无普通方法；只有信号 |
| `_CompileTask.__init__` | `None` |
| `_CompileTask.run` | `None`；结果通过信号 |
| `PreviewPane.__init__` | `None` |
| `_build_ui` | `None` |
| `clear` | `None` |
| `schedule` | `None` |
| `compile_now` | `None` |
| `shutdown` | `None` |
| `_compile_latest` | `None` |
| `_clean_old_dirs` | `None` |
| `_on_done` | `None` |
| `_on_failed` | `None` |
| `_clear_pages` | `None` |
| `_target_width` | `int` |
| `_dpr` | `float` |
| `_target_pixel_width` | `int` |
| `_render_pages` | `None` |
| `_sharpen` | `None` |
| `_set_zoom` | `None` |
| `resizeEvent` | `None` |
| `_open_large` | `None` |

---

## 10. 一句话答辩

> `preview_pane.py` 是右侧实时预览：编辑后 300ms 防抖，把 tex 丢到 `QThreadPool` 用 pdflatex 编译、pdftoppm 转图，用 generation 只显示最新结果；按 DPR 渲染，拖动分栏后还会重渲染清晰版。

---

# Part 5 GUI 辅助文件（简读）

这些文件不需要逐行，但要知道用途：

| 文件 | 作用 | 读法 |
|---|---|---|
| `gui/style.py` | QSS 颜色、圆角、按钮、滚动条 | 只看 `apply_theme(app)`；具体颜色不用背 |
| `gui/image_view.py` | 查看原图、缩放、翻页 | 知道 `ImageDialog` / `show_image_dialog` 即可 |
| `gui/order_dialog.py` | 多图页顺序调整 | 知道 `OrderDialog.order()` 返回 `list[int]` |
| `gui/notes_dialog.py` | 笔记列表/预览/删除（D 负责） | 知道它接收 SQLite 连接即可 |
| `gui/torch_preload.py` | 先 import torch，再 import PyQt5 | 一句话：避免 Windows `c10.dll` 失败 |

### `gui/style.py`

```python
def apply_theme(app):
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
```

**返回**：`None`。  
作用：把颜色/圆角/控件样式统一应用到 QApplication。

### `gui/image_view.py`

- `ImageDialog`：图片查看器；
- `show_image_dialog(parent, images, titles)`：创建并执行弹窗；
- 支持上一张/下一张、缩放、适应窗口、DPR 渲染。

**返回**：`show_image_dialog` 返回 `None`。

### `gui/order_dialog.py`

- 列表拖动/上移/下移/按文件名恢复；
- `order()` 返回 `list[int]`，表示新顺序对应的原索引。

### `gui/torch_preload.py`

```python
try:
    import torch
except Exception:
    pass
```

没有函数；import 本模块就会提前加载 torch DLL。

---

# Part 6 GUI 逻辑自检

## 必答 10 问

1. `doc` 是哪两个 key？
2. `page_sizes` 存在哪里？为什么不在 `doc` 里？
3. `_current_body()` 返回什么？
4. `_rebuild_tex()` 改了哪个字段？
5. 删除整行时 `page_sizes` 怎么变？
6. 本地识别为什么不会卡界面？
7. `_start_local_recognition` 返回什么？结果怎么回来？
8. 预览为什么要防抖/线程池/generation？
9. 预览为什么用 pdflatex，导出为什么用 xelatex？
10. `compile_pdf` 返回什么？失败抛什么？

## 30 秒口述版

> GUI 的核心是状态管理：导入/识别更新 `doc`，编辑和结构操作只改 `blocks + page_sizes`，`_rebuild_tex` 生成 `tex_source`；预览在后台线程编译并只显示最新结果，导出前再次重建并调 xelatex 生成 PDF。

---

# Appendix A. 每个函数的作用总表

> 这一节只列“函数名 → 一句话作用 → 返回”，方便你快速查。
> 详细逐行解释看前面各 Part。

## A.1 `gui/exporter.py`

| 函数 | 作用 | 返回 |
|---|---|---|
| `run_hidden(cmd, **kwargs)` | 跑外部命令，Windows 隐藏控制台 | `CompletedProcess` |
| `has_xelatex()` | 检查是否安装 xelatex | `bool` |
| `has_pdflatex()` | 检查是否安装 pdflatex | `bool` |
| `compile_pdf(...)` | 调 LaTeX 引擎把 tex 编成 PDF | `str`，PDF 路径；失败抛 `RuntimeError` |
| `export_tex(doc, path)` | 把 `doc["tex_source"]` 写成 UTF-8 `.tex` | `None` |

## A.2 `gui/preview.py`

| 函数 | 作用 | 返回 |
|---|---|---|
| `_clean(out_dir, pattern)` | 删除目录下匹配的旧预览文件 | `None` |
| `export_preview_pdf(doc, out_dir, engine)` | 写 preview.tex 并编译成 PDF，优先 pdflatex，失败回退 xelatex | `str`，PDF 路径 |
| `render_pdf_pages(pdf_path, out_dir, dpi, width_px)` | 用 pdftoppm 把 PDF 每页转成 PNG | `list[str]` |
| `_page_number(path)` | 从 `page-12.png` 解析页码 | `int` |
| `create_preview_dialog(parent, doc)` | 编译、渲染并构造预览对话框 | `QDialog` |
| `show_compiled_preview(parent, doc)` | 创建并 `exec_` 预览弹窗，失败弹窗提示 | `None` |

## A.3 `gui/main_window.py` 顶层函数/worker

| 函数/方法 | 作用 | 返回 |
|---|---|---|
| `_icon_path()` | 返回 `assets/board2tex.ico` 的绝对路径 | `str` |
| `_natural_key(path)` | 生成文件名自然排序 key | `list[int | str]` |
| `ndarray_to_qpixmap(img)` | NumPy 灰度/BGR → Qt QPixmap | `QPixmap` |
| `_LocalRecognitionWorker.__init__` | 保存待识别路径，初始化线程句柄 | `None` |
| `_LocalRecognitionWorker.start` | 启动普通 Python 后台线程 | `None` |
| `_LocalRecognitionWorker.join` | 等待线程结束，最多 timeout 秒 | `None` |
| `_LocalRecognitionWorker._run` | 逐张跑 `pipeline`，通过信号发进度/结果/错误 | `None` |

## A.4 `MainWindow`

| 方法 | 作用 | 返回 |
|---|---|---|
| `__init__` | 初始化窗口、状态变量、UI | `None` |
| `_build_ui` | 搭建标题、按钮、Engine、编辑区、预览、状态栏 | `None` |
| `_add_card_shadow` | 给卡片加淡投影 | `None` |
| `show_blocks` | 把 `doc["blocks"]` 渲染成一行一个编辑框 | `None` |
| `_clear_editor` | 清空编辑区所有控件 | `None` |
| `_move_block` | 上移/下移一行，可跨页，更新 page_sizes | `None` |
| `_push_undo` | 保存结构操作前快照 | `None` |
| `_clear_undo` | 清空撤销栈 | `None` |
| `_update_undo_btn` | 根据栈是否为空启用/禁用 Undo | `None` |
| `_undo` | 恢复最近一次结构操作快照 | `None` |
| `_merge_row` | 把当前行并入上一行 | `None` |
| `_delete_block` | 删除整行，更新页大小并清理空页 | `None` |
| `_merge_page` | 把当前页并入上一页 | `None` |
| `_split_page` | 在当前行前插入分页 | `None` |
| `_on_block_edited` | 把编辑框内容写回 Block，重建 tex，防抖预览 | `None` |
| `_current_body` | 按 page_sizes 拼出完整 LaTeX 正文（不含模板头尾） | `str` |
| `_rebuild_tex` | 用 blocks 重建 `doc["tex_source"]` | `None` |
| `_get_db` | 懒加载并返回 SQLite 笔记库连接 | `sqlite3.Connection` |
| `closeEvent` | 关 DB、等识别线程、等预览线程 | `None` |
| `on_import` | 选图、排序、清空旧结果、自动识别 | `None` |
| `_load_pixmaps` | 读图转 QPixmap，坏图放空占位 | `None` |
| `on_add_images` | 追加图片；Local 后台识别，AI 同步识别 | `None` |
| `on_reorder_images` | 打开页排序对话框 | `None` |
| `_apply_page_order` | 按新顺序重排 blocks/page_sizes/labels | `None` |
| `on_view_image` | 打开原图查看器 | `None` |
| `_engine_mode` | 读取 Engine 下拉框 | `str`：`auto/local/ai` |
| `on_recognize` | 按 Engine 分派本地/AI/Auto | `None` |
| `on_run` | 启动本地识别 | `None` |
| `_start_local_recognition` | 创建 worker、连信号、禁用界面、启动线程 | `None` |
| `_on_local_succeeded` | 本地识别成功：合并/追加 Document，刷新 UI | `None` |
| `_on_local_failed` | 本地识别失败：追加模式回滚，弹错误框 | `None` |
| `_on_local_finished` | 识别结束：清 worker、恢复界面、join | `None` |
| `on_ai_recognize` | AI 识别入口：检查 key、逐张识别、合并 doc | `None` |
| `_ai_recognize_paths` | 逐张预处理→VLM→Blocks→Document | `list[dict] | None` |
| `_update_result_title` | 更新“几行/几个公式/几张图” | `None` |
| `on_preview` | 重建 tex 并打开一次性编译预览 | `None` |
| `on_export_tex` | 重建 tex 并导出 `.tex` | `None` |
| `on_export_pdf` | 重建 tex、写 tex、编译 PDF | `None` |
| `on_save_note` | 把当前正文追加到已有/新建笔记 | `None` |
| `on_show_notes` | 打开笔记窗口 | `None` |

## A.5 `gui/preview_pane.py`

| 函数/方法 | 作用 | 返回 |
|---|---|---|
| `_Signals` | 定义完成/失败信号 | 无普通方法 |
| `_CompileTask.__init__` | 保存 generation/tex/输出目录/宽度/信号 | `None` |
| `_CompileTask.run` | 后台 tex→PDF→PNG，发 done/failed | `None` |
| `PreviewPane.__init__` | 初始化预览状态、定时器、信号、UI | `None` |
| `_build_ui` | 构建标题、状态、缩放按钮、滚动区 | `None` |
| `clear` | 清空预览和状态 | `None` |
| `schedule` | 300ms 防抖后编译 | `None` |
| `compile_now` | 立即编译，不等防抖 | `None` |
| `shutdown` | 停止定时器并等待线程池 | `None` |
| `_compile_latest` | 启动后台编译任务，处理 busy/pending | `None` |
| `_clean_old_dirs` | 删除旧 `live_*` 目录 | `None` |
| `_on_done` | 接收结果，丢弃旧 generation，刷新页面 | `None` |
| `_on_failed` | 显示最新一次编译错误 | `None` |
| `_clear_pages` | 清空页面控件 | `None` |
| `_target_width` | 计算逻辑显示宽度 | `int` |
| `_dpr` | 获取屏幕缩放比 | `float` |
| `_target_pixel_width` | 计算物理像素宽 | `int` |
| `_render_pages` | 把页面 PNG 显示到 QLabel | `None` |
| `_sharpen` | 按新宽度重新渲染清晰版 | `None` |
| `_set_zoom` | 设置 0.6~3.0 缩放并重绘 | `None` |
| `resizeEvent` | 窗口尺寸变化后延迟重绘 | `None` |
| `_open_large` | 调用主窗口打开大预览 | `None` |

## A.6 GUI 辅助文件

| 函数/方法 | 作用 | 返回 |
|---|---|---|
| `style.apply_theme(app)` | 应用 Fusion 风格和 QSS 主题 | `None` |
| `image_view.ImageDialog.__init__` | 初始化图片查看器 | `None` |
| `ImageDialog._show_index` | 切换当前图片并重绘 | `None` |
| `ImageDialog._step` | 上一张/下一张 | `None` |
| `ImageDialog._set_scale` | 设置缩放比例 | `None` |
| `ImageDialog._fit_to_window` | 适应窗口大小 | `None` |
| `ImageDialog._render` | 按 DPR 缩放并显示图片 | `None` |
| `show_image_dialog` | 创建并执行图片查看弹窗 | `None` |
| `order_dialog.OrderDialog.__init__` | 初始化页排序对话框 | `None` |
| `OrderDialog._renumber` | 拖动后重排显示编号 | `None` |
| `OrderDialog._move` | 上移/下移选中项 | `None` |
| `OrderDialog._reset` | 恢复按文件名顺序 | `None` |
| `OrderDialog.order` | 返回新顺序对应的原索引列表 | `list[int]` |
| `notes_dialog.NotesDialog.__init__` | 初始化笔记列表/按钮 | `None` |
| `NotesDialog._refresh` | 重新读取笔记并刷新列表 | `None` |
| `NotesDialog._selected` | 返回当前选中的笔记 | `tuple | None` |
| `NotesDialog._new` | 新建笔记 | `None` |
| `NotesDialog._preview` | 编译预览选中笔记 | `None` |
| `NotesDialog._delete` | 确认后删除选中笔记 | `None` |
| `torch_preload` | 无函数；import 时提前加载 torch | 无 |

---

## A.7 一句话总结

> 这份文档按文件、按函数给出“作用 + 返回”，前面是逐行逻辑，后面是速查表；复习时先看总表定位，再回到对应 Part 看细节。
