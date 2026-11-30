# Board2TeX 答辩代码清单(按分工)

> 用法:每人先看「0. 所有人都要懂」,再看自己那一节。
> 目标不是背代码,而是能对着文件讲清 **输入 → 做了什么 → 输出 → 为什么这样做**。
> 每节末尾都有验证命令,答辩前至少自己跑一遍。

---

## 0. 所有人都要懂(10 分钟版)

### 0.1 一条数据流

```
照片路径
  → load_image/preprocess        得到 pre  = {"binary": 二值图, "bgr": 彩色图}
  → analyze_layout(pre["binary"]) 得到 regions = [Region, ...]
  → compose_document(regions)     得到 doc  = {"blocks": [...], "tex_source": "..."}
  → export_tex / compile_pdf      得到 .tex / .pdf
```

入口在 `main.py : pipeline()`:

```python
def pipeline(image_path):
    pre = preprocess(image_path)            # A + B
    regions = analyze_layout(pre["binary"]) # B
    doc = compose_document(regions)         # C
    return pre, regions, doc
```

### 0.2 三个冻结结构(必须能默写字段)

```python
Region = {"bbox": (x, y, w, h), "type": "text"|"formula",
          "order": int, "image": ndarray, "confidence": float}

Block  = {"order": int, "type": str, "content": str,
          "latex": str, "confidence": float, "bbox": (x, y, w, h)}

Document = {"blocks": [Block, ...], "tex_source": str}
```

为什么冻结:**模块之间只认这三个结构**,换算法不用改别人代码。

### 0.3 两条识别链路

| 链路 | 入口 | 适用 | 依赖 |
|---|---|---|---|
| 本地 | `MainWindow.on_run` → `pipeline` | 印刷体/工整板书 | OpenCV + PaddleOCR + pix2tex |
| AI | `MainWindow.on_ai_recognize` → `_ai_recognize_paths` | 手写/双栏/真实照片 | 视觉大模型 API |

两条链路最后都产出同样的 `Document`,所以编辑、预览、导出、笔记全部复用。

### 0.4 错误处理约定

- 文件不存在 → `FileNotFoundError`;存在但读不了 → `ValueError`;
- 外部命令失败 → `RuntimeError`(带日志路径);
- GUI 层捕获后弹窗,**不让异常把窗口卡死**。

### 0.5 一条命令验证全链路

```powershell
python main.py assets/test_text.png data/exports
# 期望: 5 个区域 / 5 个块,生成 result.tex + result.pdf
```

---

## 1. A · 组长(集成 / GUI 框架 / 编译 / 项目管理)

### 1.1 必懂文件

| 文件 | 关键函数 | 要能讲清 |
|---|---|---|
| `main.py` | `pipeline` | 三次函数接力的顺序与数据流 |
| `preprocess/pipeline.py` | `load_image` / `preprocess` / `_decode_image` | 缩放上限、中文路径兼容、四步增强的调用顺序 |
| `gui/main_window.py` | `on_import` / `on_recognize` / `on_ai_recognize` / `_on_block_edited` / `_rebuild_tex` / 导出 | 状态变量、按钮怎么改状态、编辑后为什么能导出新内容 |
| `gui/exporter.py` | `compile_pdf` / `export_tex` / `run_hidden` | 为什么转正斜杠、为什么 `check=False`、为什么导出不 import PyQt5 |
| `gui/preview.py` / `gui/preview_pane.py` | `export_preview_pdf` / `render_pdf_pages` / `PreviewPane` | 编译预览链路、为什么用 pdflatex、为什么放后台线程 |
| `tests/` + `pytest.ini` | 契约测试/验收测试 | 如何用测试守住接口、slow 标记的意义 |

### 1.2 要能回答

1. **为什么 `pipeline()` 只返回三个结构?**
   模块解耦:上游换算法、下游不用改;测试也只需校验结构。
2. **为什么 `gui/exporter.py` 不 import PyQt5?**
   命令行模式也要编译 PDF,无显示器环境 import PyQt5 会崩。
3. **预览为什么 pdflatex、导出为什么 xelatex?**
   预览要快(0.6s vs 3.2s);导出要兼容 Unicode/中文。
4. **实时预览为什么不卡界面?**
   编译在 `QThreadPool`;300ms 防抖;只显示最新一代结果。
5. **测试怎么保证接口没被改坏?**
   `tests/test_contracts.py` 校验字段/类型;新实现若改结构会立刻红。

### 1.3 验证命令

```powershell
python main.py assets/test_text.png data/exports
python -m pytest -q
```

---

## 2. B · 图像增强与版面

### 2.1 必懂文件

| 文件 | 关键函数 | 要能讲清 |
|---|---|---|
| `preprocess/enhance.py` | `to_gray` / `normalize` / `binarize` / `crop_content` | 每一步的输入输出、CLAHE 参数、Otsu 阈值、投影裁剪 |
| `layout/segment.py` | `ensure_foreground_white` / `split_lines` / `_merge_fragments` / `analyze_layout` | 极性统一、水平投影切行、上下标碎片合并、Region 组装 |
| `layout/classify.py` | `classify_line` | 四个特征与阈值、为什么用墨迹占比、15/15 调参过程 |
| `layout/visualize.py` | `draw_regions` | 红/绿框、编号写在哪 |
| `layout/pipeline.py` | 转口 + 自测脚本 | 为什么 layout 只暴露 `analyze_layout` |

### 2.2 要能回答

1. **为什么切行前要把图变成"字=白"?**
   投影统计 `>0` 的像素;统一极性后全模块只处理一种约定,不会反色出错。
2. **`split_lines` 怎么判断一行开始/结束?**
   行前景像素数从 0 变 >0 是开始,从 >0 变 0 是结束;高度 < `min_h` 当噪声丢掉。
3. **上下标被切开怎么办?**
   `_merge_fragments`:间隙小且高度远小于上一行时并回去(例:`\sum_{k}` 的 k)。
4. **为什么不用"高宽比"一个特征分类?**
   短文本行(如 `Limits`)也很"紧凑";加入墨迹占比/字高差异/面积离群后 15 行全对。
5. **双栏/手写为什么切不出来?**
   行与行之间没有完整空白、整宽投影永远有墨迹;属于版面/模型能力边界,改用 AI 识别。

### 2.3 验证命令

```powershell
python -m layout.pipeline assets/test_text.png data/layout_check
python -m preprocess.enhance assets/test_text.png data/enhance_check
python -m pytest -q -k "layout or binary"
```

看 `data/layout_check/annotated.png`:5 个框,2 个红框(公式)、3 个绿框。

---

## 3. C · 识别与合成

### 3.1 必懂文件

| 文件 | 关键函数 | 要能讲清 |
|---|---|---|
| `recog/ocr_engine.py` | `get_ocr` / `_run_ocr` / `recognize_text` / `warm_up` | 单例、3.x/2.x 返回结构、空结果处理、为什么空格拼接 |
| `recog/formula.py` | `get_tex` / `_ensure_dark_text` / `recognize_formula` | pix2tex 要白底黑字、经验置信度 0.8 |
| `recog/postprocess.py` | `escape_latex` / `clean_latex` / `braces_balanced` | 文字转义 vs 公式清洗、Unicode 修正、括号配对 |
| `recog/engine.py` | `recognize` / `_to_engine_image` | 按 type 分派、极性翻转、窄行过滤、空 Block |
| `compose/builder.py` | `build_body` / `compose_document` | 排序、公式 `$$`、续行合并、标题分段、空行跳过 |
| `compose/template.py` | `TEMPLATE` | 导言区/`% BODY` 占位 |
| `compose/builder.py`(辅助) | `merge_documents` / `append_documents` / `reorder_pages` / `move_block` / `merge_row` / `merge_page` / `split_page_at` | 多图合并、页/行结构调整(知道用途即可逐行讲) |

### 3.2 要能回答

1. **`escape_latex` 和 `clean_latex` 能混用吗?**
   不能:文字行是普通文本,必须转义 `% & _` 等;公式行是 LaTeX 源码,转义会破坏语法。
2. **为什么识别前要翻转极性?**
   layout 输出"字=白、背景=黑";两个引擎都按"白底黑字"训练。
3. **PaddleOCR 3.x 与 2.x 差异?**
   3.x `predict` 返回 dict/list(`rec_texts`);2.x `ocr` 返回嵌套 list;先试 3.x,没有 `predict` 才回退。
4. **空图为什么曾崩?**
   3.x 的 `.ocr()` 只是 `predict` 兼容壳,不接受 `cls`;空结果被误判成版本问题 → `TypeError`。现改成"空就返回空"。
5. **段落怎么合并?**
   上一行没以 `.:;!?` 结尾且本行小写开头 → 视为续行;否则另起一段(标题不会被吸进正文)。
6. **多图怎么合并?**
   `merge_documents` 连续重编号,每张之间 `\newpage`。

### 3.3 验证命令

```powershell
python -m recog.engine assets/test_text.png
python -m compose.builder
python -m pytest -q -k "recognize or build_body or merge"
```

---

## 4. D · 应用与评估(编辑 / 笔记 / 评估)

### 4.1 必懂文件

| 文件 | 关键函数 | 要能讲清 |
|---|---|---|
| `gui/main_window.py`(编辑区) | `show_blocks` / `_on_block_edited` / `_move_block` / `_merge_row` / `_merge_page` / `_split_page` / `_undo` | 一行一个输入框、改动写回、结构操作与页大小 |
| `gui/main_window.py`(导出) | `on_export_tex` / `on_export_pdf` / `_rebuild_tex` | 导出前必须重建 tex |
| `vault/db.py` | `init_db` / `create_note` / `append_to_note` / `get_note` / `delete_note` | 表结构、追加分隔符、更新时间 |
| `gui/notes_dialog.py` | `NotesDialog` | 新建/预览/删除笔记 |
| `eval/metrics.py` | `cer` / `formula_exact` / `usable_rate` | 编辑距离、公式归一化、人工可用率 |
| `eval/run_eval.py` | `evaluate_board` / `summarize` / `write_report` | 自动指标怎么算、报告怎么生成 |

### 4.2 要能回答

1. **编辑后为什么导出的是新内容?**
   输入框 `textChanged` → 写回 `block["latex"]`;导出前 `_rebuild_tex()` 用 blocks 重建正文。
2. **行合并/页合并怎么影响分页?**
   行合并:源页 -1(跨页时目标页不变);页合并:两页大小相加,去掉 `\newpage`。
3. **任意分页怎么实现?**
   `split_page_at`:在某行处把所在页大小一分为二;页首行不能分页。
4. **撤销为什么会在改文字后失效?**
   快照包含整份 blocks;打字后再恢复会丢改动,所以编辑/移动/排序后清空撤销栈。
5. **笔记怎么存?**
   `notes(id,title,body,created_at,updated_at)`;body 只存正文,追加时用 `\newpage` 连接。
6. **评估口径?**
   合成板书:行数/分类/CER/公式匹配;实拍:人工记录改动次数算可用率。两者不能混着报。

### 4.3 验证命令

```powershell
python -m pytest -q -k notes
python tools/make_eval_assets.py
python -m eval.run_eval
```

---

## 5. 交叉部分(结对要求)

| 人 | 需要看懂对方什么 | 原因 |
|---|---|---|
| B | `recog/engine.recognize` 的输入输出 | Region 字段直接影响 C 的识别 |
| C | `layout/segment.analyze_layout` 的 Region 结构 | 分派 text/formula 的依据 |
| D | `Block` 字段与 `build_body` | 编辑写回、预览、笔记都依赖 |
| A | 所有模块的入口签名 | 集成、评审、演示兜底 |

---

## 6. 每人 3 个"必须现场讲"的函数

| 人 | 函数 1 | 函数 2 | 函数 3 |
|---|---|---|---|
| A | `main.pipeline` | `exporter.compile_pdf` | `PreviewPane._compile_latest` |
| B | `segment.split_lines` | `classify.classify_line` | `segment.ensure_foreground_white` |
| C | `engine.recognize` | `postprocess.escape_latex` | `builder.build_body` |
| D | `db.append_to_note` | `MainWindow._on_block_edited` | `metrics.cer` |

---

## 7. 演示动线与代码对应

| 演示动作 | 代码路径 |
|---|---|
| 导入照片(自动识别) | `on_import` → `preprocess` → `vlm.transcribe_array` 或 `pipeline` |
| 右侧改一行 | `show_blocks` → `_on_block_edited` → `_rebuild_tex` |
| 行合并/分页/页合并 | `_merge_row` / `_split_page` / `_merge_page` → `compose.builder` |
| 右侧实时预览 | `PreviewPane.schedule` → 后台 pdflatex → `render_pdf_pages` |
| 导出 PDF | `_rebuild_tex` → `export_tex` → `compile_pdf` |
| 存入笔记 | `on_save_note` → `append_to_note` |
| 展示笔记 | `on_show_notes` → `NotesDialog` → 编译预览 |

---

## 8. 老师可能追问的通用问题

1. **为什么不做端到端大模型?**
   离线可用、成本可控、结果可编辑;手写场景再切到 AI 模式,形成两条链路。
2. **识别准确率多少?**
   合成集:行数 100%、分类 100%、文字 CER 1.3%、公式完全匹配 50%;
   实拍需按人工可用率口径,不能拿合成数字冒充。
3. **AI 用在哪?**
   骨架/文档/讲稿起草 + 运行时的视觉模型功能;范围写在 README「诚信声明」。
4. **系统最难的地方?**
   不是单个算法,而是接口冻结 + 两条识别链路 + 编辑后的重建/导出一致性。
