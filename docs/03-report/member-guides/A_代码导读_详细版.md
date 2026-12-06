# A（组长）代码导读（详细版）

> 适用：期末答辩前 2~3 天。
> 目标：A 作为组长，能讲清**整条链路 + 自己负责的文件 + 关键取舍**；
> B/C/D 的算法细节知道输入输出即可。
>
> 你名下有 31 个文件，但其中 9 个是空的 `__init__.py`，还有测试/工具/归档脚本。
> **不要按文件名字母顺序读**，按下面 4 遍读。

---

## 0. 四遍阅读法

| 轮次 | 读什么 | 目标 |
|---|---|---|
| 第 1 遍 | `main.py`、`preprocess/pipeline.py`、`gui/exporter.py`、`gui/main_window.py`、`gui/preview_pane.py`、`gui/preview.py` | 能画出数据流，讲清 GUI 主链路 |
| 第 2 遍 | `gui/image_view.py`、`gui/order_dialog.py`、`gui/style.py`、`gui/torch_preload.py`、`compose/template.py`、`config.py` | 知道每个 UI 辅助文件为什么存在 |
| 第 3 遍 | `tests/test_contracts.py`、`tests/test_acceptance.py`、`tests/test_code_ownership.py` | 能被问“怎么保证没改坏” |
| 第 4 遍 | `tools/*`、`docs/03-report/midterm/make_midterm_pptx.py` | 知道工程化/归档脚本，不要求逐行 |

每一遍读完后，用“输入 → 处理 → 输出”各说一遍；说不出来就回到对应函数。

---

## 1. 全局模型（必须背下来）

```text
照片路径
  → preprocess(path)
      pre = {"binary": 二值图, "bgr": 彩色图}
  → analyze_layout(pre["binary"])
      regions = [Region, ...]
  → compose_document(regions)
      doc = {"blocks": [...], "tex_source": "..."}
  → GUI 编辑 / 预览 / 导出
      .tex / .pdf
```

AI 链路：

```text
照片 → preprocess → 视觉模型 → Block 列表 → Document
```

三个冻结结构：

```python
Region = {"bbox": (x, y, w, h), "type": "text"|"formula",
          "order": int, "image": ndarray, "confidence": float}

Block = {"order": int, "type": str, "content": str,
         "latex": str, "confidence": float, "bbox": (x, y, w, h)}

Document = {"blocks": [Block, ...], "tex_source": str}
```

GUI 额外状态：

```python
image_paths        # 导入的图片
_page_sizes        # 每页有多少 Block
_page_labels       # 每页标题
_undo_stack        # 结构操作前的快照
```

为什么冻结：

> 模块之间只认这三个结构；换算法不改下游；测试能直接校验字段。

---

## 2. 第 1 遍：运行时核心

### 2.1 `main.py`

| 函数 | 做什么 | 答辩时要能说 |
|---|---|---|
| `pipeline(image_path)` | 预处理 → 版面 → 识别合成，返回 `(pre, regions, doc)` | 全项目唯一一条龙入口；只传三个冻结结构；CLI/GUI 都复用 |

```python
def pipeline(image_path):
    pre = preprocess(image_path)
    regions = analyze_layout(pre["binary"])
    doc = compose_document(regions)
    return pre, regions, doc
```

`__main__` 部分：读命令行参数、写 `result.tex`、有 xelatex 时编译 PDF。

---

### 2.2 `config.py`

没有函数，只有常量：

- `MAX_SIDE = 1600`：长边限制，控制 CPU 推理时间；
- `TEXT_CONF_THRESHOLD = 0.85`：文字低置信度标红；
- `OCR_MODEL = en_PP-OCRv5_mobile_rec`：本地文字识别模型，可用 `B2T_OCR_MODEL` 覆盖；
- `DATA_DIR/RAW_DIR/LAYOUT_DIR`：数据目录。

答辩时一句：

> 全局常量集中，避免各模块各写一套魔法数字。

---

### 2.3 `compose/template.py`

没有函数，只有 `TEMPLATE` 字符串：

```latex
\documentclass[12pt]{article}
\usepackage{amsmath, amssymb}
\usepackage[margin=2.5cm]{geometry}
\begin{document}
\section*{Board2TeX Export}
% BODY
\end{document}
```

`% BODY` 是占位符，`compose_document` / `_rebuild_tex` 用 `TEMPLATE.replace("% BODY", body)` 填正文。

答辩时一句：

> MVP 是英文 + 公式，所以用 article；中文要换 ctexart，已列入 Future Work。

---

### 2.4 `preprocess/pipeline.py`

| 函数 | 做什么 | 关键点 |
|---|---|---|
| `_decode_image(path)` | 用 `np.fromfile + cv2.imdecode` 读图 | 兼容中文路径；`imread` 在 Windows 会返回 `None` |
| `load_image(path, max_side=1600)` | 读图 + 长边缩放，返回 BGR | 只缩不放；文件不存在/读不了抛异常 |
| `preprocess(path)` | 灰度 → CLAHE → Otsu → 投影裁剪 | 四步增强由 B 的 `enhance.py` 提供；本文件只编排 |

必须能讲：

1. **中文路径坑**：`imread` 走 ANSI 路径 → 返回 `None` → 误报“文件不存在”；
2. **为什么缩放**：CPU 推理时间可控；放大只会更糊；
3. **返回的 `binary` 不保证极性**：layout 入口会统一成“字=白”。

---

### 2.5 `gui/exporter.py`

| 函数 | 做什么 | 关键点 |
|---|---|---|
| `run_hidden(cmd, **kwargs)` | 跑外部命令，Windows 隐藏黑框 | `CREATE_NO_WINDOW`；GUI 用 `pythonw` 时不闪控制台 |
| `has_xelatex()` | 检测 xelatex | 导出前检查并友好提示 |
| `has_pdflatex()` | 检测 pdflatex | 预览优先用快的引擎 |
| `compile_pdf(tex_path, out_dir, engine="xelatex", quiet=False)` | 编译 `.tex` 成 PDF | 路径转 `/`、`nonstopmode`、`check=False` 后用 PDF 是否存在判成败 |
| `export_tex(doc, path)` | 把 `doc["tex_source"]` 写 UTF-8 `.tex` | 只落盘，不重建；重建由调用方做 |

必须能讲：

1. 为什么本文件**不 import PyQt5**：命令行模式也要编译 PDF；
2. 为什么预览 `pdflatex`、导出 `xelatex`：预览快（0.6s vs 3.2s），导出兼容 Unicode/中文；
3. 为什么 `check=False`：xelatex 可能带警告跑完，退出码不为 0 但 PDF 已生成。

---

### 2.6 `gui/main_window.py`

这是最大文件，按 5 组看。

#### A. 构造与界面

| 函数 | 做什么 |
|---|---|
| `_icon_path()` | 返回 `assets/board2tex.ico` 路径 |
| `_natural_key(path)` | 文件名自然排序：`board_2` 在 `board_10` 前 |
| `ndarray_to_qpixmap(img)` | numpy BGR/灰度 → QPixmap；必须 `copy()`，否则数组回收后花屏 |
| `_LocalRecognitionWorker` | 本地识别后台 worker：`start/join/_run`，通过信号回主线程 |
| `MainWindow.__init__` | 初始化所有状态变量，调用 `_build_ui` |
| `_build_ui` | 标题、按钮行、Engine 下拉框、左侧编辑区、右侧预览、状态栏、主题 |
| `_add_card_shadow` | 给卡片加淡投影（QGraphicsDropShadowEffect） |

#### B. 编辑区渲染

| 函数 | 做什么 | 要点 |
|---|---|---|
| `show_blocks` | 把 `doc["blocks"]` 渲染成一行一个输入框 | 页标题、TEXT/FORMULA 标签、置信度、↑/↓、M、P、× |
| `_clear_editor` | 清空编辑区控件 | 换图/重新识别时用 |
| `_on_block_edited(order, text)` | 写回 `block["latex"]`，重建 tex，触发防抖预览 | 文本改动会清空撤销栈 |

#### C. 结构操作

| 函数 | 做什么 | 对 `page_sizes` 的影响 |
|---|---|---|
| `_move_block` | 上移/下移，可跨页 | 跨页时源页 -1、目标页 +1 |
| `_delete_block` | 删除整行 | 所在页 -1；空页清理；order 重排 |
| `_merge_row` | 并入上一行 | 源页 -1；空页清理 |
| `_merge_page` | 两页合并 | 页大小相加，删一页 |
| `_split_page` | 任意行前分页 | 所在页拆成两段 |
| `_push_undo` | 压入 `(blocks, page_sizes, page_labels)` | 最多 20 步 |
| `_clear_undo` / `_update_undo_btn` / `_undo` | 撤销栈管理 | 撤销恢复快照并重建 |

核心思想：

> 结构操作只改 `blocks` + `page_sizes`，不重新识别；改完统一 `_rebuild_tex()` + 刷新预览。

#### D. 导入与识别

| 函数 | 做什么 | 要点 |
|---|---|---|
| `on_import` | 多选导入、自然排序、清空旧结果、加载缩略图、自动识别 | 换图后旧结果全部作废 |
| `_load_pixmaps` | 读图转 QPixmap | 坏图放空 QPixmap，保证索引对齐 |
| `on_add_images` | 追加图片，只识别新图 | Local 走后台；AI 同步；失败回滚 |
| `on_reorder_images` | 打开排序对话框 | 只改顺序，不重新识别 |
| `_apply_page_order` | 按新顺序重排页 | `reorder_pages` + 重编号 |
| `on_view_image` | 查看原图弹窗 | 缩放/翻页 |
| `_engine_mode` | 读 Engine 下拉框：auto/local/ai | 大小写归一 |
| `on_recognize` | 按 Engine 分派 | Auto 有 key 用 AI，否则 Local |
| `on_run` | 启动本地识别 | 转给 `_start_local_recognition` |
| `_start_local_recognition` | 建 worker、连信号、禁用界面、启动线程 | 模型加载不再卡主线程 |
| `_on_local_succeeded` | 成功回调：合并/追加 Document、刷新 | 追加保留旧编辑 |
| `_on_local_failed` | 失败回调：追加时回滚图片、弹窗 | 错误信息带图片名 |
| `_on_local_finished` | 识别结束：清 worker、恢复界面、join | 防止线程泄漏 |
| `on_ai_recognize` | AI 模式入口 | 检查 API key；失败提示 |
| `_ai_recognize_paths` | 逐张预处理→VLM→Block→Document | 同步执行，约 10s/11 行 |

`on_recognize` 的核心：

```python
mode = self._engine_mode()
if mode == "local":
    self.on_run()
elif mode == "ai":
    self.on_ai_recognize()
elif vlm.is_configured():
    self.on_ai_recognize()      # auto
else:
    self.on_run()
```

#### E. 预览、导出、笔记

| 函数 | 做什么 | 要点 |
|---|---|---|
| `_current_body` | 按 `_page_sizes` 分页，调 `build_body`，页间 `\newpage` | 多图合并的核心 |
| `_rebuild_tex` | `TEMPLATE.replace("% BODY", body)` | 导出/预览前必调 |
| `_get_db` | 懒加载 SQLite 笔记库 | 第一次用时才建 |
| `closeEvent` | 关闭 DB、join 识别线程、等待预览线程 | 防止退出崩溃 |
| `_update_result_title` | 更新“几行、几个公式、几张图” | 只影响显示 |
| `on_preview` | 编译预览并弹窗 | 先 `_rebuild_tex` |
| `on_export_tex` | 选路径、重建、写 `.tex` | 导出的是人工修改后的内容 |
| `on_export_pdf` | 选路径、重建、写 tex、编译 PDF | 检查 xelatex；失败弹窗 |
| `on_save_note` | 新建/选择笔记并追加正文 | 用 `_current_body()` |
| `on_show_notes` | 打开笔记窗口 | 交给 D 的 `NotesDialog` |

`_current_body` 必须会解释：

```python
blocks = self.doc["blocks"]
sizes = self._page_sizes or [len(blocks)]
for size in sizes:
    part = blocks[start:start + size]
    pages.append(build_body(part))
return "\n\n\\newpage\n\n".join(pages)
```

一句话：

> `page_sizes` 是页边界；`build_body` 只负责一页内的段落/公式；页间由 GUI 插 `\newpage`。

---

### 2.7 `gui/preview_pane.py`

| 函数/类 | 做什么 | 关键点 |
|---|---|---|
| `_Signals` | 后台任务 → 主线程信号 | done/failed 带 generation |
| `_CompileTask` | `QRunnable`：tex→PDF→PNG | 子线程执行，异常发 failed |
| `PreviewPane.__init__` | 状态、定时器、信号、UI | 防抖/缩放/锐化定时器 |
| `_build_ui` | 标题、缩放按钮、滚动区 | 显示状态与页面 |
| `clear` | 清空预览 | 换图/重新识别 |
| `schedule` | 编辑后 300ms 防抖编译 | 不是每键编译 |
| `compile_now` | 立即编译 | 识别完成/结构操作后用 |
| `shutdown` | 等 QThreadPool 结束 | 防止退出崩溃 |
| `_compile_latest` | 启动后台任务/处理 busy/pending | 只编最新 tex |
| `_clean_old_dirs` | 清理旧 `live_*` 目录 | 防止磁盘膨胀 |
| `_on_done` | 接收完成结果 | generation 不匹配就丢弃 |
| `_on_failed` | 显示编译错误 | 只显示最新错误 |
| `_clear_pages` | 清空页面控件 | |
| `_target_width` | 逻辑显示宽 | 栏宽 × 缩放 |
| `_dpr` | 屏幕缩放比 | 125%/150%/200% |
| `_target_pixel_width` | 物理像素宽 | 逻辑宽 × DPR |
| `_render_pages` | 把页面 PNG 上屏 | 1:1 最清晰 |
| `_sharpen` | 按新宽度重渲染 | 拖动分隔条后 |
| `_set_zoom` | 缩放 0.6~3.0 | |
| `resizeEvent` | 窗口变化后延迟重渲染 | |
| `_open_large` | 打开大预览 | 回调主窗口 |

必须能讲：

1. **防抖**：停止输入 300ms 才编译；
2. **后台线程**：`QThreadPool`，主界面不冻结；
3. **代际号**：旧结果直接丢弃；
4. **DPR**：按物理像素渲染，否则高分屏发虚。

---

### 2.8 `gui/preview.py`

| 函数 | 做什么 | 要点 |
|---|---|---|
| `_clean(out_dir, pattern)` | 删除旧预览文件 | 忽略 OSError |
| `export_preview_pdf(doc, out_dir, engine=None)` | 写 preview.tex 并编译 | 优先 pdflatex，失败回退 xelatex |
| `render_pdf_pages(pdf_path, out_dir, dpi, width_px)` | pdftoppm 转 PNG | 可按目标像素宽渲染，保证 1:1 |
| `_page_number(path)` | 从 `page-12.png` 取页码 | 保证 10 页以上排序正确 |
| `create_preview_dialog(parent, doc)` | 编译+渲染+构造对话框 | 返回 dialog，调用方 exec |
| `show_compiled_preview(parent, doc)` | 编译预览入口 | 失败弹 QMessageBox |

与 `preview_pane` 的区别：

- `preview.py`：一次性“预览按钮”，生成弹窗；
- `preview_pane.py`：主界面右侧常驻的实时预览。

---

## 3. 第 2 遍：GUI 辅助文件

### 3.1 `gui/image_view.py`

| 函数/类 | 做什么 |
|---|---|
| `ImageDialog.__init__` | 接收 QPixmap 列表、标题、起始页 |
| `_show_index` | 切换当前图，更新标题/尺寸/缩放 |
| `_step` | 上一张/下一张 |
| `_set_scale` | 限制 0.1~4.0 并重绘 |
| `_fit_to_window` | 适应窗口 |
| `_render` | 按 DPR 缩放显示 |
| `show_image_dialog` | 创建并 exec 对话框 |

### 3.2 `gui/order_dialog.py`

| 函数/类 | 做什么 |
|---|---|
| `OrderDialog.__init__` | 列表、缩略图、拖动排序、按钮 |
| `_renumber` | 拖动后重排显示编号 |
| `_move` | 上移/下移 |
| `_reset` | 恢复按文件名顺序 |
| `order` | 返回原索引列表，如 `[2, 0, 1]` |

### 3.3 `gui/style.py`

- 主要是一个巨大的 `QSS` 字符串：颜色、卡片、按钮、输入框、滚动条、预览、对话框；
- `apply_theme(app)`：`Fusion` 风格 + `app.setStyleSheet(QSS)`。

答辩时一句：

> 颜色和控件样式集中在一个文件，`main_window` 不写死颜色。

### 3.4 `gui/torch_preload.py`

没有函数，只有模块级 `import torch`：

> Windows 上必须先 torch 后 PyQt5，否则 `c10.dll` 初始化失败。

---

## 4. 第 3 遍：测试

### 4.1 `tests/test_contracts.py`

| 函数 | 验证什么 |
|---|---|
| `_assert_region` / `_assert_block` | 冻结字段、类型、顺序 |
| `_two_line_binary` / `_fake_regions` | 测试夹具 |
| `test_load_image_returns_bgr_and_respects_max_side` | 读图 + 长边限制 |
| `test_load_image_raises_on_missing_file` | 文件不存在异常 |
| `test_preprocess_returns_binary_and_bgr` | 预处理返回二值图/BGR |
| `test_analyze_layout_returns_valid_regions` | Region 结构合法 |
| `test_split_lines_keeps_dense_document_rows` | 20px 行高不被丢掉 |
| `test_compose_document_returns_blocks_and_tex_source` | Region→Document |
| `test_build_body_returns_string` | 正文是字符串 |
| `test_merge_documents_orders_and_page_breaks` | 多图 order/分页 |
| `test_reorder_pages_renumbers_blocks` | 页重排 |
| `test_append_documents_keeps_existing_blocks` | 追加不覆盖旧编辑 |
| `test_move_block_within_and_across_pages` | 行移动 |
| `test_delete_block_updates_orders_and_pages` | 删除整行 |
| `test_merge_row_same_page_and_cross_page` | 行合并 |
| `test_merge_row_mixed_types_becomes_text` | 混排合并 |
| `test_merge_page_removes_break` | 页合并 |
| `test_split_page_at_arbitrary_row` | 任意分页 |
| `_FakeOcr3` | 假 3.x OCR |
| `test_blank_region_returns_empty_text` | 空行不崩 |
| `test_parse_text_recognition_result` | mobile OCR 返回解析 |
| `test_export_tex_writes_utf8` | UTF-8 导出 |
| `test_compile_pdf_fails_fast_without_xelatex` | 缺引擎快速失败 |
| `test_exporter_does_not_import_pyqt` | 命令行不依赖 Qt |
| `test_pipeline_end_to_end_types` | 全链路类型 |

### 4.2 `tests/test_acceptance.py`

| 函数 | 验证什么 |
|---|---|
| `test_binary_is_single_channel` | 二值图单通道 |
| `test_load_image_supports_chinese_path` | 中文路径 |
| `test_binary_is_binarized` | 只有 0/255 |
| `test_layout_splits_sample_into_ordered_lines` | 样例 5 行 |
| `test_layout_classifies_formula_lines` | 2 行公式 |
| `test_build_body_merges_text_and_wraps_formula` | 段落/公式 |
| `test_build_body_breaks_before_new_sentence` | 新句子分段 |
| `test_recognize_returns_block_for_region` | Region→Block |
| `test_escape_latex_handles_ocr_symbols` | 特殊字符转义 |
| `test_notes_create_append_and_delete` | 笔记 CRUD |
| `test_compile_pdf_end_to_end` | 真编译 PDF |
| `test_preview_renders_pdf_pages` | PDF→PNG |
| `test_main_window_constructs_offscreen` | 无显示器可构造 GUI |
| `test_end_to_end_real_models` | 慢速真模型 |

### 4.3 `tests/test_code_ownership.py`

- `test_every_code_file_has_owner_and_reviewer`：调用工具的 `check()`，保证每个 `.py` 有主讲/互审。

---

## 5. 第 4 遍：工具与归档

### 5.1 `tools/check_env.py`

| 函数 | 做什么 |
|---|---|
| `log` | 打印步骤状态 |
| `run` | 跑命令并返回结果 |
| `venv_python` | 找虚拟环境 Python |
| `phase0` | 检查 Python 版本 |
| `phase1` | 创建/检查虚拟环境 |
| `phase2` | 安装依赖 |
| `phase2b_repair_cv2` | 修复 OpenCV 安装 |
| `phase3` | import 冒烟 |
| `phase4` | 模型暖机 |
| `write_report` | 生成环境报告 |
| `main` | 串起所有阶段 |

### 5.2 `tools/check_code_ownership.py`

| 函数 | 做什么 |
|---|---|
| `parse_mapping` | 解析 Markdown 归属表 |
| `_has_git` | 是否有 `.git` |
| `_git_files` | 列出 git 跟踪的 `.py` |
| `_walk_files` | 没有 git 时遍历目录 |
| `list_code_files` | 合并文件列表 |
| `check` | 检查缺失/过期/角色非法 |
| `main` | 打印结果，返回退出码 |

### 5.3 其他工具

| 文件 | 函数 | 做什么 |
|---|---|---|
| `tools/env_smoke.py` | 无 | 由 `check_env` 生成的 import 冒烟脚本 |
| `tools/make_code_zip.py` | `_should_skip` / `_iter_files` / `main` | 生成提交用核心代码 zip |
| `tools/make_eval_assets.py` | `render_board` / `main` | 生成 4 张合成评估图 + labels |
| `tools/make_icon.py` | `main` | 生成 `assets/board2tex.ico` |
| `tools/make_test_assets.py` | `make_board` | 生成 `assets/test_text.png` |
| `docs/03-report/midterm/make_midterm_pptx.py` | `_set_run_font` / `_fill_text` / `add_textbox` / `add_shape` / `add_bullets` / `set_notes` / `build` / `new_slide` / `main` | 期中 PPT 归档脚本，**不要求逐行** |

### 5.4 空文件

`compose/__init__.py`、`eval/__init__.py`、`gui/__init__.py`、`layout/__init__.py`、`preprocess/__init__.py`、`recog/__init__.py`、`tests/__init__.py`、`vault/__init__.py`：只有包初始化，无函数。

---

## 6. 三个必讲函数 + 一个加分项

### 6.1 `main.pipeline`

> 全项目唯一一条龙入口：预处理 → 版面 → 识别合成；中间只传三个冻结结构。

### 6.2 `gui.exporter.compile_pdf`

> 转正斜杠、`nonstopmode`、`check=False` 后检查 PDF 是否存在；Windows 下隐藏控制台。

### 6.3 `PreviewPane._compile_latest`

> 防抖后把当前 tex 丢到 `QThreadPool`，用 generation 只接受最新结果。

### 6.4 加分项：`_start_local_recognition`

> 本地识别在后台线程跑，模型加载时窗口不冻结；状态通过信号回主线程。

---

## 7. 60 秒自检

- [ ] 画出 `pre → regions → doc`；
- [ ] 默写 Region/Block/Document 字段；
- [ ] 解释 `page_sizes` 和 `\newpage`；
- [ ] 解释 Engine 三种模式；
- [ ] 解释为什么预览用 pdflatex、导出用 xelatex；
- [ ] 解释 `_rebuild_tex` 在哪些地方调用；
- [ ] 解释中文路径、Qt/torch 顺序、本地慢三个坑。

---

# 8. 全函数返回值速查

> GUI 槽函数/绘图函数大多数**返回 None**，这是正常的：
> 它们通过修改 `self` 状态、发 Qt 信号、写文件来“返回结果”。
> 真正有返回值的函数，下面逐个标出。

## 8.1 `main.py`

| 函数 | 返回 |
|---|---|
| `pipeline(image_path)` | `tuple[dict, list[dict], dict]`：`(pre, regions, doc)` |

## 8.2 `preprocess/pipeline.py`

| 函数 | 返回 |
|---|---|
| `_decode_image(path)` | `np.ndarray | None`；BGR 三通道，读失败返回 `None` |
| `load_image(path, max_side)` | `np.ndarray`，BGR `uint8`，长边 ≤ max_side；文件不存在抛 `FileNotFoundError`，坏图抛 `ValueError` |
| `preprocess(path)` | `dict`：`{"binary": 2D uint8 二值图, "bgr": 3D uint8 BGR 图}` |

## 8.3 `gui/exporter.py`

| 函数 | 返回 |
|---|---|
| `run_hidden(cmd, **kwargs)` | `subprocess.CompletedProcess` |
| `has_xelatex()` | `bool` |
| `has_pdflatex()` | `bool` |
| `compile_pdf(...)` | `str`：生成的 PDF 路径；失败抛 `RuntimeError` |
| `export_tex(doc, path)` | `None`；写 UTF-8 文件 |

## 8.4 `gui/main_window.py`

### 顶层辅助/worker

| 函数/方法 | 返回 |
|---|---|
| `_icon_path()` | `str` |
| `_natural_key(path)` | `list[int | str]`，用于 `sorted(key=...)` |
| `ndarray_to_qpixmap(img)` | `QPixmap` |
| `_LocalRecognitionWorker.__init__` | `None` |
| `_LocalRecognitionWorker.start()` | `None`；启动线程 |
| `_LocalRecognitionWorker.join(timeout)` | `None` |
| `_LocalRecognitionWorker._run()` | `None`；结果通过 `succeeded/failed/progress/done` 信号发出 |

### MainWindow 构造/界面

| 方法 | 返回 |
|---|---|
| `__init__` | `None` |
| `_build_ui` | `None` |
| `_add_card_shadow(card)` | `None` |

### MainWindow 编辑区

| 方法 | 返回 |
|---|---|
| `show_blocks` | `None` |
| `_clear_editor` | `None` |
| `_on_block_edited(order, text)` | `None` |
| `_current_body` | `str`：按页拼好的 LaTeX 正文（不含模板头尾） |
| `_rebuild_tex` | `None`；写入 `self.doc["tex_source"]` |

### MainWindow 结构操作

| 方法 | 返回 |
|---|---|
| `_move_block(order, delta)` | `None` |
| `_push_undo` | `None` |
| `_clear_undo` | `None` |
| `_update_undo_btn` | `None` |
| `_undo` | `None` |
| `_merge_row(order)` | `None` |
| `_delete_block(order)` | `None` |
| `_merge_page(page_index)` | `None` |
| `_split_page(order)` | `None` |

### MainWindow 导入/识别

| 方法 | 返回 |
|---|---|
| `on_import` | `None` |
| `_load_pixmaps(paths)` | `None`；追加 `_image_pixmaps` |
| `on_add_images` | `None` |
| `on_reorder_images` | `None` |
| `_apply_page_order(order)` | `None` |
| `on_view_image` | `None` |
| `_engine_mode` | `str`：`"auto" | "local" | "ai"` |
| `on_recognize` | `None` |
| `on_run` | `None` |
| `_start_local_recognition(paths, append)` | `None` |
| `_on_local_succeeded(result)` | `None` |
| `_on_local_failed(name, message)` | `None` |
| `_on_local_finished` | `None` |
| `on_ai_recognize` | `None` |
| `_ai_recognize_paths(paths)` | `list[dict] | None`：每个元素是一张图的 `Document`；失败 `None` |

### MainWindow 预览/导出/笔记

| 方法 | 返回 |
|---|---|
| `_get_db` | `sqlite3.Connection` |
| `closeEvent(event)` | `None` |
| `_update_result_title` | `None` |
| `on_preview` | `None` |
| `on_export_tex` | `None` |
| `on_export_pdf` | `None` |
| `on_save_note` | `None` |
| `on_show_notes` | `None` |

## 8.5 `gui/preview_pane.py`

| 函数/方法 | 返回 |
|---|---|
| `_Signals` | 无普通方法；只有 `done(int, list, int)` / `failed(int, str)` 信号 |
| `_CompileTask.__init__` | `None` |
| `_CompileTask.run` | `None`；通过 signals 发结果 |
| `PreviewPane.__init__` | `None` |
| `_build_ui` | `None` |
| `clear` | `None` |
| `schedule(tex_source)` | `None`；启动 300ms 定时器 |
| `compile_now(tex_source)` | `None`；立即触发 |
| `shutdown` | `None` |
| `_compile_latest` | `None` |
| `_clean_old_dirs(keep)` | `None` |
| `_on_done(generation, pages, width)` | `None` |
| `_on_failed(generation, message)` | `None` |
| `_clear_pages` | `None` |
| `_target_width` | `int` |
| `_dpr` | `float` |
| `_target_pixel_width` | `int` |
| `_render_pages` | `None` |
| `_sharpen` | `None` |
| `_set_zoom(value)` | `None` |
| `resizeEvent(event)` | `None` |
| `_open_large` | `None` |

## 8.6 `gui/preview.py`

| 函数 | 返回 |
|---|---|
| `_clean(out_dir, pattern)` | `None` |
| `export_preview_pdf(doc, out_dir, engine)` | `str`：PDF 路径；失败抛 `RuntimeError` |
| `render_pdf_pages(pdf_path, out_dir, dpi, width_px)` | `list[str]`：按页序的 PNG 路径 |
| `_page_number(path)` | `int` |
| `create_preview_dialog(parent, doc)` | `QDialog` |
| `show_compiled_preview(parent, doc)` | `None` |

## 8.7 GUI 辅助

| 文件/函数 | 返回 |
|---|---|
| `image_view.ImageDialog.__init__` | `None` |
| `ImageDialog._show_index` | `None` |
| `ImageDialog._step` | `None` |
| `ImageDialog._set_scale` | `None` |
| `ImageDialog._fit_to_window` | `None` |
| `ImageDialog._render` | `None` |
| `show_image_dialog` | `None` |
| `order_dialog.OrderDialog.__init__` | `None` |
| `OrderDialog._renumber` | `None` |
| `OrderDialog._move` | `None` |
| `OrderDialog._reset` | `None` |
| `OrderDialog.order` | `list[int]`：原索引顺序 |
| `style.apply_theme(app)` | `None` |
| `torch_preload` | 无函数；import 副作用 |

## 8.8 测试

| 文件/函数 | 返回 |
|---|---|
| `test_contracts.py` 中所有 `test_*` | `None`；靠 `assert` 判失败 |
| `_assert_region` / `_assert_block` | `None`；失败抛 `AssertionError` |
| `_two_line_binary` | `np.ndarray` |
| `_fake_regions` | `list[dict]` |
| `test_acceptance.py` 中所有 `test_*` | `None` |
| `test_code_ownership.test_every_code_file_has_owner_and_reviewer` | `None` |

## 8.9 工具/归档

| 函数 | 返回 |
|---|---|
| `check_env.log` | `None` |
| `check_env.run` | `tuple[int, str]`：退出码 + stdout/stderr |
| `check_env.venv_python` | `Path` |
| `check_env.phase0/1/2/2b/3` | `bool` |
| `check_env.phase4` | `None` |
| `check_env.write_report` | `None` |
| `check_env.main` | 不返回；`sys.exit(0/1)` |
| `check_code_ownership.parse_mapping` | `dict[str, tuple[str, str]]` |
| `_has_git` | `bool` |
| `_git_files` / `_walk_files` / `list_code_files` | `list[str]` |
| `check` | `dict`：total/mapped/missing/stale/invalid |
| `main` | `int`：0 成功，1 失败 |
| `make_code_zip._should_skip` | `bool` |
| `_iter_files` | generator，逐个 `yield str` |
| `make_code_zip.main` | `int` |
| `make_eval_assets.render_board` | `None` |
| `make_eval_assets.main` | `None` |
| `make_icon.main` | `None` |
| `make_test_assets.make_board` | `str`：图片路径 |
| `make_midterm_pptx.add_textbox/add_shape/add_bullets` | 对应的 python-pptx shape 对象 |
| `_set_run_font/_fill_text/set_notes` | `None` |
| `build/new_slide` | python-pptx slide 对象 |
| `main` | `None` |

---

# 9. `doc = compose_document(regions)` 到底是什么

> 这是最容易问混的一个点：`doc` 不是函数，是 `compose_document` 返回的**字典**。

## 9.1 函数本体

`compose/builder.py`：

```python
def compose_document(regions: list[dict]) -> dict:
    from recog.engine import recognize

    blocks = [recognize(r) for r in regions]
    body = build_body(blocks)
    return {
        "blocks": blocks,
        "tex_source": TEMPLATE.replace("% BODY", body),
    }
```

## 9.2 返回值类型

```python
doc: dict
```

结构必须符合冻结契约：

```python
Document = {
    "blocks": [Block, ...],
    "tex_source": str,
}
```

## 9.3 两个 key 分别是什么

| key | 类型 | 用途 |
|---|---|---|
| `blocks` | `list[dict]` | GUI 编辑区的源数据；每一行一个 Block |
| `tex_source` | `str` | 完整可编译的 LaTeX 文档，预览/导出直接用它 |

Block 的字段：

```python
{
    "order": int,          # 行号，从 0 开始
    "type": str,           # "text" 或 "formula"
    "content": str,        # 识别出的原始内容
    "latex": str,          # 真正写入 tex 的内容
    "confidence": float,   # 置信度
    "bbox": (x, y, w, h),  # 在原图中的位置
}
```

## 9.4 一个具体例子

假设 `regions` 只有两行：

```python
regions = [
    {..., "type": "text",    "order": 0},
    {..., "type": "formula", "order": 1},
]
```

返回的 `doc` 大概是：

```python
doc = {
    "blocks": [
        {
            "order": 0,
            "type": "text",
            "content": "Derivative Rules",
            "latex": "Derivative Rules",
            "confidence": 0.99,
            "bbox": (60, 100, 500, 50),
        },
        {
            "order": 1,
            "type": "formula",
            "content": r"\frac{d}{dx}x^2=2x",
            "latex": r"\frac{d}{dx}x^2=2x",
            "confidence": 0.8,
            "bbox": (60, 200, 600, 80),
        },
    ],
    "tex_source": (
        "\\documentclass[12pt]{article}\n"
        "\\usepackage{amsmath, amssymb}\n"
        "\\usepackage[margin=2.5cm]{geometry}\n"
        "\\begin{document}\n"
        "\\section*{Board2TeX Export}\n"
        "Derivative Rules\n\n"
        "$$ \\frac{d}{dx}x^2=2x $$\n"
        "\\end{document}\n"
    ),
}
```

## 9.5 它和 `pipeline()` 的返回值区别

```python
pre, regions, doc = pipeline(path)
```

- `pre`：预处理结果；
- `regions`：版面切出来的行；
- `doc`：识别 + 合成后的 Document。

`doc` 是最后交给 GUI 的东西。

## 9.6 它和 `merge_documents()` 的区别

```python
doc, page_sizes = merge_documents(docs)
```

- `merge_documents` 返回 **两个值**；
- `doc` 还是 Document；
- `page_sizes` 是单独的列表，GUI 存在 `self._page_sizes`。

`page_sizes` 不在 `doc` 里面，这是常见追问点。

## 9.7 GUI 里怎么用 doc

```python
self.doc = doc
```

- 编辑区渲染 `self.doc["blocks"]`；
- 编辑一行 → 写回 `block["latex"]`；
- `_rebuild_tex()` 重新 `build_body` → 更新 `self.doc["tex_source"]`；
- 预览/导出读取 `self.doc["tex_source"]`。

一句话：

> `blocks` 是编辑用的源数据，`tex_source` 是编译用的最终稿；`_rebuild_tex()` 负责让两者同步。

---

# 10. `OCR_MODEL` 这一行是什么

```python
OCR_MODEL = os.environ.get("B2T_OCR_MODEL", "en_PP-OCRv5_mobile_rec")
```

## 10.1 逐段解释

```python
os.environ.get("B2T_OCR_MODEL", "en_PP-OCRv5_mobile_rec")
```

1. 先查环境变量 `B2T_OCR_MODEL`；
2. 有值就用它；
3. 没值就用默认 `en_PP-OCRv5_mobile_rec`。

等价于：

```python
if "B2T_OCR_MODEL" in os.environ:
    OCR_MODEL = os.environ["B2T_OCR_MODEL"]
else:
    OCR_MODEL = "en_PP-OCRv5_mobile_rec"
```

## 10.2 默认模型名拆解

```text
en                 英文
PP-OCRv5           PaddleOCR 第 5 代
mobile             轻量版，CPU 快
rec                只做识别，不做检测
```

为什么只做识别：

> layout 已经把板书切成一行一行，`TextRecognition` 直接识别每一行即可；再跑检测模型是浪费。

## 10.3 在哪里使用

`recog/ocr_engine.py`：

```python
from config import OCR_MODEL

model_name = os.environ.get("B2T_OCR_MODEL", OCR_MODEL)
_ocr = TextRecognition(model_name=model_name)
```

## 10.4 如何覆盖

PowerShell：

```powershell
$env:B2T_OCR_MODEL = "PP-OCRv5_mobile_rec"
python -m gui.main_window
```

cmd：

```cmd
set B2T_OCR_MODEL=PP-OCRv5_mobile_rec
python -m gui.main_window
```

常用模型：

| 模型 | 适用 |
|---|---|
| `en_PP-OCRv5_mobile_rec` | 默认，英文，最快 |
| `PP-OCRv5_mobile_rec` | 中英文混合，mobile |
| `PP-OCRv5_server_rec` | 精度更高，但 CPU 很慢，不建议演示 |

注意：

- 设置后要**重启程序**；
- 不要设成空字符串，否则不会回退默认值；
- 环境变量只影响本地文字识别，不影响 AI 链路。

---

# 11. 两小时代码阅读任务单

## 第 1 小时：主链路

| 时间 | 文件 | 完成标准 |
|---|---|---|
| 10 min | `main.py` + 三个结构 | 能默写 `pipeline` 返回 `(pre, regions, doc)` |
| 15 min | `preprocess/pipeline.py` | 能解释 `imdecode`、`MAX_SIDE`、返回 dict |
| 15 min | `gui/exporter.py` | 能解释 `compile_pdf` 的返回/异常/四个细节 |
| 20 min | `gui/preview.py` + `preview_pane.py` | 能解释防抖、线程池、DPR、返回值 |

## 第 2 小时：GUI

| 时间 | 文件 | 完成标准 |
|---|---|---|
| 30 min | `gui/main_window.py` 状态 + 编辑 + 结构操作 | 能解释 `page_sizes` 和删除/合并 |
| 15 min | 识别部分 | 能画出 `on_recognize → on_run → worker → 信号` |
| 10 min | 导出/笔记 | 能解释 `_rebuild_tex` 在哪些地方调用 |
| 5 min | 自检 | 回答第 7 节 8 个问题 |

---

# 12. 最终自检：必须脱口而出的 10 句话

1. `pipeline()` 返回 `(pre, regions, doc)`。
2. `pre` 是 `{"binary", "bgr"}`。
3. `regions` 是 `list[Region]`。
4. `doc` 是 `{"blocks": list[Block], "tex_source": str}`。
5. `doc["blocks"]` 是编辑源数据，`doc["tex_source"]` 是编译稿。
6. `_rebuild_tex()` 用 blocks 重建 tex_source。
7. `page_sizes` 不在 doc 里，GUI 单独保存。
8. `compile_pdf()` 返回 PDF 路径，失败抛 `RuntimeError`。
9. GUI 槽函数大多返回 `None`，结果在状态/信号/文件里。
10. `OCR_MODEL` 是本地文字识别模型名，可用 `B2T_OCR_MODEL` 覆盖。
