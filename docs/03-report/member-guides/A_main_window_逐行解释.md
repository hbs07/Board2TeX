# `gui/main_window.py` 逐行解释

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
