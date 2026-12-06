# 答辩代码清单 · A（胡秉善 · 组长）

> 你负责：图像入口、集成、GUI 框架、PDF 编译、项目管理。
> 答辩目标：能讲清**整条链路怎么接起来**，以及**预览/导出为什么这样做**。
> 界面按钮已改为英文为主（Import / Recognize / Export…），文档里用英文名。

---

## 0. 先懂这些（所有人共用）

### 0.1 一条数据流

```
照片路径
  → preprocess(path)              pre  = {"binary": 二值图, "bgr": 彩色图}
  → analyze_layout(pre["binary"]) regions = [Region, ...]
  → compose_document(regions)     doc  = {"blocks": [...], "tex_source": "..."}
  → export_tex / compile_pdf      .tex / .pdf
```

`main.py`：

```python
def pipeline(image_path):
    pre = preprocess(image_path)            # A + B
    regions = analyze_layout(pre["binary"]) # B
    doc = compose_document(regions)         # C
    return pre, regions, doc
```

### 0.2 三个冻结结构

```python
Region   = {"bbox": (x, y, w, h), "type": "text"|"formula",
            "order": int, "image": ndarray, "confidence": float}

Block    = {"order": int, "type": str, "content": str,
            "latex": str, "confidence": float, "bbox": (x, y, w, h)}

Document = {"blocks": [Block, ...], "tex_source": str}
```

**为什么冻结**：模块之间只认这三个结构；换算法不改下游；测试能守住字段。

### 0.3 两条识别链路

| 链路 | 入口 | 适用 | 依赖 |
|---|---|---|---|
| 本地 | `on_run` → `pipeline` | 印刷体/工整板书，离线且更快 | OpenCV + PaddleOCR + pix2tex |
| AI | `on_ai_recognize` → `_ai_recognize_paths` | 手写/双栏/真实照片，较慢 | 视觉大模型 API |

工具栏 `Engine`（Auto/Local/AI）→ `on_recognize` 分派：
Auto 有 key 用 AI、否则本地；Local 强制 `on_run`；AI 强制 `on_ai_recognize`。
两条最后都产出 `Document`，所以编辑、预览、导出、笔记全部复用。

---

## 1. 你负责的代码地图（按这个顺序读）

| 顺序 | 文件 | 先看什么 |
|---|---|---|
| 1 | `main.py` | `pipeline()` 与命令行入口 |
| 2 | `preprocess/pipeline.py` | `load_image` / `preprocess` / `_decode_image` |
| 3 | `layout/pipeline.py`、`compose/builder.py` | 只记对外函数（接口） |
| 4 | `gui/main_window.py` | 状态变量 + 各按钮槽函数 |
| 5 | `gui/exporter.py` | `compile_pdf` / `export_tex` |
| 6 | `gui/preview.py`、`gui/preview_pane.py` | 编译预览与后台线程 |
| 7 | `tests/`、`pytest.ini` | 契约测试与验收测试 |

其它模块知道“输入输出”即可，细节由 B/C/D 负责。

---

## 2. 核心函数走读

### 2.1 `preprocess.load_image`

```python
if not os.path.exists(path):
    raise FileNotFoundError(path)
img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
h, w = img.shape[:2]
scale = MAX_SIDE / max(h, w)
if scale < 1:
    img = cv2.resize(img, (int(w * scale), int(h * scale)))
```

要讲清：

1. **为什么不用 `cv2.imread`**：Windows 上它走 ANSI 路径，中文文件名直接返回 `None`；
2. **为什么只缩不放**：放大只会更糊；
3. `MAX_SIDE=1600` 控制 CPU 推理时间。

### 2.2 GUI 的四个状态

```python
self.image_paths: list[str]        # 导入的图片
self.pre / self.regions / self.doc # 识别结果
self._page_sizes: list[int]        # 每页多少 Block
self._page_labels: list[str]       # 页标题
```

**按钮本质都是在改这些状态**：

```
Import/Add → image_paths
Recognize  → 按 Engine 选 Local/AI → pre/regions/doc（AI 直接给 doc）
编辑/删除/合并 → doc["blocks"] + page_sizes
Export     → 读 doc
```

### 2.3 `on_recognize`：Engine 决定两条链路

```python
mode = self.engine_combo.currentText().lower()
if mode == "local":
    self.on_run()
elif mode == "ai":
    self.on_ai_recognize()
elif vlm.is_configured():       # auto
    self.on_ai_recognize()
else:
    self.on_run()
```

- AI：`_ai_recognize_paths` → 预处理 → `vlm.transcribe_array` → 直接得到 Block；
- 本地：`on_run` → `_start_local_recognition` → 后台线程跑 `pipeline(path)`；
  状态栏显示进度，模型加载时窗口不会假死；
- 本地文字默认 mobile 识别模型（约 0.7 秒/行）；pix2tex 首次冷启动约 1 分钟，
  之后约 2 秒；AI 要上传+远程推理（约 10 秒/11 行）。

### 2.4 编辑后为什么导出的是新内容

```
QLineEdit.textChanged
  → _on_block_edited(order, text)   # 写回 block["latex"]
  → _rebuild_tex()                  # 用整个 blocks 重新 build_body
  → preview_pane.schedule(tex)      # 防抖 300ms 后重编
```

导出前 `on_export_tex` / `on_export_pdf` 都会再调一次 `_rebuild_tex()`。

### 2.5 实时预览（重点）

- `PreviewPane.schedule()`：停止输入 300ms 后才编译；
- `QThreadPool` 跑 `_CompileTask`：`pdflatex` 编译 → `pdftoppm` 转 PNG；
- **代际号**：只显示最新一次结果，旧结果丢弃；
- **DPR**：渲染宽 = 逻辑宽 × `devicePixelRatio`，否则 200% 缩放屏上会糊；
- 拖动分隔条时先缩放缓存，停手 350ms 后按新宽度重渲染（1:1）。

### 2.6 `compile_pdf` 的三个细节

```python
run_hidden([engine, "-interaction=nonstopmode",
            "-output-directory", out_arg, tex_arg],
           check=False, ...)
```

1. 路径 `\` 转 `/`：TeX 把 `\r` 当控制符；
2. `nonstopmode`：出错不等人敲键盘；
3. `check=False` + 检查 PDF 是否存在：xelatex 经常“带警告跑完”；
4. `run_hidden`：`pythonw` 下不弹黑框。

---

## 3. 要能回答

1. **为什么 `pipeline()` 只返回三个结构？**
   模块解耦；测试只校验结构；换算法不改下游。
2. **为什么 `gui/exporter.py` 不 import PyQt5？**
   命令行模式也要编译 PDF；无显示器环境 import Qt 会崩。
3. **预览为什么 pdflatex、导出为什么 xelatex？**
   预览要快（0.6s vs 3.2s）；导出兼容 Unicode/中文。
4. **实时预览为什么不会卡界面？**
   后台线程 + 防抖 + 只显示最新一代结果。
5. **测试怎么保证接口没被改坏？**
   `tests/test_contracts.py` 校验字段/类型；改结构立刻红。
6. **多张板书怎么合并？**
   `merge_documents` 连续重编号，每张之间 `\newpage`；追加只识别新图。
7. **为什么 GUI 启动要先 import torch 再 import PyQt5？**
   Windows 上顺序反了会导致 torch 的 `c10.dll` 初始化失败。
8. **中文路径为什么以前报“文件不存在”？**
   `cv2.imread` 不认中文路径，返回 `None` 被当成文件不存在。

---

## 4. 三个必须现场讲的函数

| 函数 | 一句话 |
|---|---|
| `main.pipeline` | “全项目唯一一条龙入口：预处理 → 版面 → 识别合成，中间只传三个冻结结构。” |
| `exporter.compile_pdf` | “转正斜杠、nonstopmode、用 PDF 是否存在判成败；后台启动不弹黑框。” |
| `PreviewPane._compile_latest` | “防抖后把当前 tex 丢后台线程，只接受最新一代结果。” |

---

## 5. 现场验证

```powershell
python main.py assets/test_text.png data/exports
python -m pytest -q
```

期望：5 个区域 / 5 个块；tex + PDF；测试 46 passed。

---

## 6. 演示动线（你负责开场与收尾）

| 动作 | 代码 |
|---|---|
| 导入照片 | `on_import` → `on_recognize` → 按 Engine 走 `on_ai_recognize` / `on_run` |
| 改一行 | `show_blocks` → `_on_block_edited` → `_rebuild_tex` |
| 预览 | `PreviewPane.schedule` → pdflatex → `render_pdf_pages` |
| 导出 | `_rebuild_tex` → `export_tex` → `compile_pdf` |

---

## 7. 60 秒自检

- [ ] 能画出 `pre → regions → doc` 的图；
- [ ] 能默写三个结构的字段；
- [ ] 能解释预览为什么用 pdflatex、导出为什么用 xelatex；
- [ ] 能说出 `_rebuild_tex` 在哪些地方被调用；
- [ ] 能解释 `run_hidden` 和 DPR 两处工程处理。
