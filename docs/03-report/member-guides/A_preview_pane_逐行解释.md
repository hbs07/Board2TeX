# `gui/preview_pane.py` 逐行解释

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
