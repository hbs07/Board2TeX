# 答辩代码清单 · A（胡秉善 · 组长）

> 你负责：图像入口、集成、GUI 框架、PDF 编译、项目管理。
> 答辩目标：能讲清整条链路，重点解释「模块怎么接起来」「预览/导出为什么这样做」。

---

## 0. 先懂这些（所有人共用）

### 数据流

```
照片路径
  → load_image/preprocess        得到 pre  = {"binary": 二值图, "bgr": 彩色图}
  → analyze_layout(pre["binary"]) 得到 regions = [Region, ...]
  → compose_document(regions)     得到 doc  = {"blocks": [...], "tex_source": "..."}
  → export_tex / compile_pdf      得到 .tex / .pdf
```

`main.py`:

```python
def pipeline(image_path):
    pre = preprocess(image_path)            # A + B
    regions = analyze_layout(pre["binary"]) # B
    doc = compose_document(regions)         # C
    return pre, regions, doc
```

### 三个冻结结构

```python
Region = {"bbox": (x, y, w, h), "type": "text"|"formula",
          "order": int, "image": ndarray, "confidence": float}

Block  = {"order": int, "type": str, "content": str,
          "latex": str, "confidence": float, "bbox": (x, y, w, h)}

Document = {"blocks": [Block, ...], "tex_source": str}
```

### 两条识别链路

| 链路 | 入口 | 适用 |
|---|---|---|
| 本地 | `MainWindow.on_run` → `pipeline` | 印刷体/工整板书 |
| AI | `MainWindow.on_ai_recognize` → `_ai_recognize_paths` | 手写/双栏/真实照片 |

两条链路最终都产出同一个 `Document`，所以编辑、预览、导出、笔记全部复用。

---

## 1. 你必懂的代码

| 文件 | 关键函数 | 要能讲清 |
|---|---|---|
| `main.py` | `pipeline` | 三次函数接力的顺序、每步的数据结构 |
| `preprocess/pipeline.py` | `load_image` / `preprocess` / `_decode_image` | 缩放上限、中文路径兼容、四步增强调用顺序 |
| `gui/main_window.py` | `on_import` / `on_recognize` / `on_ai_recognize` / `_on_block_edited` / `_rebuild_tex` | 四个状态变量、按钮如何改状态、编辑后为什么能导出新内容 |
| `gui/exporter.py` | `compile_pdf` / `export_tex` / `run_hidden` | 正斜杠路径、`check=False`、不 import PyQt5、隐藏控制台 |
| `gui/preview.py` / `gui/preview_pane.py` | `export_preview_pdf` / `render_pdf_pages` / `PreviewPane` | 编译预览链路、pdflatex 提速、后台线程与防抖 |
| `tests/` + `pytest.ini` | 契约测试 / 验收测试 | 如何用测试守住接口、slow 标记的意义 |

### 不需要逐行讲

- `gui/style.py` 的 QSS 细节（知道“主题集中管理”即可）；
- `gui/order_dialog.py` 的拖拽实现（知道“按页重排”即可）；
- `eval/` 的具体指标算法（D 主讲）。

---

## 2. 要能回答

1. **为什么 `pipeline()` 只返回三个结构？**
   模块解耦：上游换算法、下游不用改；测试只校验结构。
2. **为什么 `gui/exporter.py` 不 import PyQt5？**
   命令行模式也要编译 PDF；无显示器环境 import PyQt5 会崩。
3. **预览为什么 pdflatex、导出为什么 xelatex？**
   预览要快（0.6s vs 3.2s）；导出要兼容 Unicode/中文。
4. **实时预览为什么不卡界面？**
   编译在 `QThreadPool`；300ms 防抖；只显示最新一代结果。
5. **测试怎么保证接口没被改坏？**
   `tests/test_contracts.py` 校验字段/类型；改结构会立刻红。
6. **多张板书怎么合并？**
   `merge_documents` 连续重编号，每张之间 `\newpage`；追加只识别新图（`append_documents`）。

---

## 3. 三个必须现场讲的函数

| 函数 | 一句话讲法 |
|---|---|
| `main.pipeline` | “全项目唯一一条龙入口：预处理 → 版面 → 识别合成，中间只传三个冻结结构。” |
| `exporter.compile_pdf` | “转正斜杠避开 TeX 控制符；nonstopmode 防卡死；用 PDF 是否存在判成败。” |
| `PreviewPane._compile_latest` | “防抖后把当前 tex 丢到后台线程编译，只接受最新一代结果。” |

---

## 4. 演示动线（你负责开场与收尾）

| 动作 | 对应代码 |
|---|---|
| 导入照片 | `on_import` → 预处理 → `on_ai_recognize`/`on_run` |
| 右侧改一行 | `show_blocks` → `_on_block_edited` → `_rebuild_tex` |
| 实时预览 | `PreviewPane.schedule` → pdflatex → `render_pdf_pages` |
| 导出 PDF | `_rebuild_tex` → `export_tex` → `compile_pdf` |

---

## 5. 验证命令

```powershell
python main.py assets/test_text.png data/exports
python -m pytest -q
```

---

## 6. 老师可能追问

- **为什么不用端到端大模型？** 离线可用、成本可控、结果可编辑；手写再切 AI 模式。
- **系统最难的地方？** 不是单个算法，而是接口冻结 + 两条识别链路 + 编辑后的一致性。
- **AI 用在哪？** 骨架/文档起草 + 运行时的视觉模型功能；范围在 README「诚信声明」。
