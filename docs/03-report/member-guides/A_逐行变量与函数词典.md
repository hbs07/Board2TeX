# A 逐行变量与函数词典

> 配合以下两份逐行解释使用：
> - `A_main_window_逐行解释.md`
> - `A_preview_pane_逐行解释.md`
>
> 本文件回答一个更细的问题：
> **每一行里出现的 `self.xxx`、局部变量、`Qxxx`、函数调用，到底是什么。**
>
> 先看“全局符号表”，再看“逐函数局部变量”，最后看两个完整逐行样例。

---

# 1. 读代码前先认识这些“全局状态”

`main_window.py` 里大量出现 `self.xxx`。它们不是临时变量，而是整个窗口共享的状态。

| 符号 | 类型 | 含义 |
|---|---|---|
| `self.image_paths` | `list[str]` | 当前导入的所有图片路径 |
| `self.pre` | `dict | None` | 第一张图的预处理结果：`{"binary", "bgr"}` |
| `self.regions` | `list[dict]` | 所有图的 layout 输出（Region 列表） |
| `self.doc` | `dict | None` | 当前 Document：`{"blocks", "tex_source"}` |
| `self._page_sizes` | `list[int]` | 每页有多少个 Block |
| `self._page_labels` | `list[str]` | 每页标题（文件名/合并后的名字） |
| `self._undo_stack` | `list[tuple]` | 结构操作前的快照 |
| `self._undo_btn` | `QPushButton | None` | 工具栏 Undo 按钮 |
| `self.block_edits` | `dict[int, QLineEdit]` | order → 编辑框 |
| `self._db` | `sqlite3.Connection | None` | 笔记库连接 |
| `self._image_pixmaps` | `list[QPixmap]` | 原图缩略图/查看原图 |
| `self._recognition_worker` | `_LocalRecognitionWorker | None` | 当前后台识别任务 |
| `self._pending_append` | `bool` | 本次识别是不是“追加图片” |
| `self._pending_paths` | `list[str]` | 本次识别涉及的图片 |
| `self._pending_before` | `int` | 追加前的图片数量（失败回滚用） |
| `self.engine_combo` | `QComboBox` | Auto / Local / AI |
| `self.preview_pane` | `PreviewPane` | 右侧实时预览 |
| `self.editor_layout` | `QVBoxLayout` | 左侧编辑区布局 |
| `self.editor_area` | `QScrollArea` | 左侧滚动区 |
| `self.right_title` | `QLabel` | “Recognition · N line(s)” |

一句话：

> `self.xxx` 是跨函数活着的状态；局部变量只在当前函数里活。

---

# 2. Qt 类/函数速查

| 符号 | 是什么 | 在本项目里干什么 |
|---|---|---|
| `QApplication` | Qt 应用对象 | 事件循环、样式、剪贴板 |
| `QMainWindow` | 主窗口基类 | `MainWindow` 继承它 |
| `QWidget` | 通用控件/容器 | 中央区域、页面容器 |
| `QFrame` | 带边框的容器 | 卡片、Block 行 |
| `QVBoxLayout` | 竖直布局 | 主布局、卡片内部 |
| `QHBoxLayout` | 水平布局 | 标题、按钮行、Block 行 |
| `QLabel` | 文本/图片标签 | 标题、置信度、页面预览 |
| `QPushButton` | 按钮 | Import/Recognize/↑/↓/M/P/× |
| `QLineEdit` | 单行输入框 | 每行 LaTeX 编辑 |
| `QComboBox` | 下拉框 | Engine 选择 |
| `QScrollArea` | 滚动区 | 编辑区、预览区 |
| `QSplitter` | 可拖动分栏 | 左编辑/右预览 |
| `QTimer` | 定时器 | 防抖、延迟渲染 |
| `QThreadPool` | 线程池 | 预览编译后台任务 |
| `QRunnable` | 线程池任务基类 | `_CompileTask` |
| `QObject` | Qt 对象基类 | 信号载体 |
| `pyqtSignal` | 信号类型 | 后台→主线程通信 |
| `QPixmap` | 屏幕图像 | 显示页面/原图 |
| `QImage` | 像素图像 | NumPy→Qt 转换 |
| `QIcon` | 图标 | 窗口/应用图标 |
| `QColor` | 颜色 | 阴影 |
| `QGraphicsDropShadowEffect` | 阴影效果 | 卡片投影 |
| `QMessageBox` | 消息框 | 错误/确认提示 |
| `QFileDialog` | 文件选择框 | 导入/导出 |
| `QInputDialog` | 输入选择框 | 笔记选择/命名 |
| `QDialog.Accepted` | 对话框结果常量 | 判断用户点了 OK |
| `QApplication.processEvents()` | 处理事件队列 | AI 循环中让界面刷新 |
| `Qt.PointingHandCursor` | 手型光标 | 按钮 hover |
| `Qt.AlignCenter` | 居中对齐 | 标签/图片 |
| `Qt.KeepAspectRatio` | 保持比例 | 缩放缩略图 |
| `Qt.SmoothTransformation` | 平滑缩放 | 缩放图片不发糊 |

---

# 3. 第三方函数/模块速查

| 符号 | 含义 |
|---|---|
| `np.ascontiguousarray` | 把 NumPy 数组变成连续内存 |
| `np.fromfile` | 从文件读字节 |
| `cv2.imdecode` | 从字节流解码图片 |
| `cv2.resize` | 缩放图片 |
| `os.path.abspath` | 转绝对路径 |
| `os.path.dirname` | 取父目录 |
| `os.path.basename` | 取文件名 |
| `os.path.join` | 拼路径 |
| `re.split` | 按正则切分 |
| `sorted(..., key=_natural_key)` | 自然排序 |
| `pipeline(path)` | 本地识别一条龙 |
| `preprocess(path)` | 预处理 |
| `analyze_layout(binary)` | 版面切行 |
| `compose_document(regions)` | Region→Document |
| `build_body(blocks)` | Block→LaTeX 正文 |
| `merge_documents(docs)` | 多图合并 |
| `append_documents(...)` | 追加图片 |
| `move_block(...)` | 行移动 |
| `delete_block(...)` | 删除整行 |
| `merge_row(...)` | 行合并 |
| `merge_page(...)` | 页合并 |
| `split_page_at(...)` | 任意分页 |
| `reorder_pages(...)` | 页重排 |
| `compile_pdf(...)` | tex→PDF |
| `export_tex(...)` | 写 .tex |
| `has_xelatex()` | 检查 xelatex |

---

# 4. `main_window` 局部变量速查

## `show_blocks`

| 变量 | 含义 |
|---|---|
| `blocks` | `self.doc["blocks"]` |
| `sizes` | 每页 Block 数 |
| `acc` | 当前页第一行的 order |
| `idx` | 页索引 |
| `size` | 当前页 Block 数 |
| `page_idx` | 当前行属于第几页 |
| `name` | 页标题 |
| `header_row` | 页标题行容器 |
| `hlay` | 页标题行布局 |
| `header` | 页标题标签 |
| `merge_btn` | “Merge into previous”按钮 |
| `order` | 当前 Block 的 order |
| `conf` | 置信度 |
| `risky` | 是否标红 |
| `tip` | 标红提示 |
| `row` | 当前 Block 行容器 |
| `row_layout` | 行布局 |
| `order_label` | `#0` 等行号 |
| `chip` | TEXT/FORMULA 标签 |
| `conf_label` | 置信度标签 |
| `edit` | 当前行输入框 |
| `up/down` | 上移/下移按钮 |
| `merge` | 合并按钮 |
| `split` | 分页按钮 |
| `delete` | 删除按钮 |
| `legend` | 底部图例 |

## 结构操作

| 变量 | 含义 |
|---|---|
| `order` | 目标行号 |
| `delta` | +1/-1 |
| `page` | 页索引 |
| `offset` | 行在页内偏移 |
| `start` | 当前页起始 order |
| `acc` | 累加行数 |
| `old_pages` | 操作前页数 |
| `blocks` | 撤销快照里的 blocks |
| `sizes` | 撤销快照里的 page_sizes |
| `labels` | 撤销快照里的 page_labels |

## 识别

| 变量 | 含义 |
|---|---|
| `paths` | 本次识别图片列表 |
| `append` | 是否追加模式 |
| `total` | 图片总数 |
| `index` | 当前第几张 |
| `pre` | 单张预处理结果 |
| `regions` | 单张 Region |
| `doc` | 单张 Document |
| `pres` | 所有预处理结果 |
| `regions_all` | 所有 Region |
| `docs` | 所有 Document |
| `result` | worker 返回的三元组 |
| `mode` | `auto/local/ai` |
| `use_ai` | 是否走 AI |
| `worker` | 后台线程对象 |

## 导出/笔记

| 变量 | 含义 |
|---|---|
| `path` | 用户选择的文件路径 |
| `body` | 当前 LaTeX 正文 |
| `out_dir` | PDF 输出目录 |
| `pdf` | 编译后的 PDF 路径 |
| `notes` | 笔记列表 |
| `labels` | 下拉框显示项 |
| `choice` | 用户选中的项 |
| `note_id` | 笔记数据库 id |
| `note_title` | 笔记标题 |

---

# 5. 完整逐行样例一：`_start_local_recognition`

```python
878  def _start_local_recognition(self, paths: list[str], append: bool) -> None:
879      """启动后台识别;模型加载/CPU 推理不再阻塞主线程。"""
880      if self._recognition_worker is not None:
881          return
```

逐行：

- `878` `_start_local_recognition`：方法名；`self` 当前窗口；`paths` 本次要识别的图片；`append` 是否追加；返回 `None`。
- `879` docstring：作用说明。
- `880` `self._recognition_worker`：当前后台任务；`is not None` 表示已有任务。
- `881` `return`：有任务就不重复启动。

```python
882
883      self._pending_append = append
884      self._pending_paths = list(paths)
885      self._pending_before = (
886          len(self.image_paths) - len(paths) if append else 0
887      )
```

- `883` `_pending_append`：保存本次是否追加，成功/失败回调要用。
- `884` `_pending_paths`：复制一份路径，防止外部列表后续变化。
- `885-887` `_pending_before`：
  - `len(self.image_paths)`：当前总图片数；
  - `len(paths)`：本次新图数；
  - 差值就是追加前的数量；失败时从这里回滚；
  - 非追加模式为 0。

```python
889      worker = _LocalRecognitionWorker(paths, self)
```

- `worker`：局部变量，后台任务对象；
- `_LocalRecognitionWorker`：前面定义的 QObject/线程包装类；
- `self`：父对象，保证生命周期。

```python
890      worker.progress.connect(self.statusBar().showMessage)
```

- `worker.progress`：信号，携带字符串；
- `.connect(...)`：信号连接到槽；
- `self.statusBar()`：主窗口状态栏；
- `showMessage`：显示文本。

```python
891      worker.succeeded.connect(self._on_local_succeeded)
892      worker.failed.connect(self._on_local_failed)
893      worker.done.connect(self._on_local_finished)
```

- `succeeded`：成功信号，携带 `(pres, regions_all, docs)`；
- `failed`：失败信号，携带 `(图片名, 错误信息)`；
- `done`：结束信号，无论成功失败都发。

```python
894      self._recognition_worker = worker
895      self.setEnabled(False)
896      worker.start()
```

- `894` 保存 worker，防止被垃圾回收；
- `895` 禁用主窗口，避免识别期间用户乱点（事件循环仍在跑，不会假死）；
- `896` 启动后台线程。

**返回**：`None`；识别结果通过 `succeeded` 信号回来。

---

# 6. 完整逐行样例二：`_compile_latest`

```python
200  def _compile_latest(self):
201      if not self._tex:
202          return
```

- `self._tex`：当前待编译的 LaTeX 源码；空就返回。

```python
203      if self._busy:
204          self._pending = True
205          return
```

- `self._busy`：是否已有编译任务；
- `self._pending`：编译期间是否又有新编辑；
- 有任务就记 pending，不重复启动。

```python
206      if self._tex == self._last_compiled:
207          return
```

- `self._last_compiled`：上次成功编译的 tex；
- 内容相同就不重复编译。

```python
208      if not has_xelatex():
209          self._status.setText("xelatex not installed — preview unavailable")
210          return
```

- `has_xelatex()`：检查 xelatex；
- `self._status`：预览状态标签；
- `setText`：更新文本。

```python
212      self._busy = True
213      self._generation += 1
214      self._status.setText("Compiling…")
215      out_dir = os.path.join(LIVE_DIR, f"live_{self._generation}")
216      self._clean_old_dirs(out_dir)
```

- `_busy`：标记正在编译；
- `_generation`：代际号，自增；
- `out_dir`：本次输出目录；
- `_clean_old_dirs`：删旧 `live_*`。

```python
218      QThreadPool.globalInstance().start(
219          _CompileTask(self._generation, self._tex, out_dir,
220                       self._target_pixel_width(), self._signals)
221      )
```

- `QThreadPool.globalInstance()`：全局线程池；
- `.start(...)`：提交任务；
- `_CompileTask(...)`：任务对象；
- `self._signals`：回主线程的信号；
- `self._target_pixel_width()`：目标物理像素宽。

**返回**：`None`；结果通过 `_signals` 回主线程。

---

# 7. 你可以这样练习

拿任意一行问自己四个问题：

```text
1. 这行出现的 self.xxx 是什么状态？
2. 这行新增的局部变量是什么？
3. 这行调用的函数属于 Qt、项目模块还是标准库？
4. 这行是改状态、发信号、写文件，还是只做判断？
```

例如：

```python
self.doc["blocks"], self._page_sizes = move_block(
    self.doc["blocks"], self._page_sizes, order, delta
)
```

- `self.doc["blocks"]`：Document 里的行列表；
- `self._page_sizes`：每页行数；
- `move_block`：C 写的结构操作函数；
- `order`：要移动的行号；
- `delta`：+1/-1；
- 返回值：`(new_blocks, new_sizes)`，再解包回两个状态。

---

# 8. 一句话

> `self.xxx` 是窗口级状态，局部变量只活在当前函数；Qt 类负责界面和事件，项目模块负责算法和结构操作。读每一行时，先分清它属于哪一类，再判断它是在改状态、发信号还是写文件。
