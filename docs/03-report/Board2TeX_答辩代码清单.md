# Board2TeX 答辩代码清单（索引）

> 详细版已按人拆分到 **[docs/03-report/member-guides/](member-guides/)**：
>
> - [A · 组长](member-guides/答辩代码清单_A.md)
> - [B · 图像增强与版面](member-guides/答辩代码清单_B.md)
> - [C · 识别与合成](member-guides/答辩代码清单_C.md)
> - [D · 应用与评估](member-guides/答辩代码清单_D.md)
>
> 本文只保留“所有人都要懂”的公共部分和分工索引。
> 每个代码文件的主讲/互审见
> [代码归属与互审表](member-guides/代码归属与互审表.md)（有自动检查）。

---

## 0. 所有人都要懂（10 分钟版）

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

### 0.3 两条识别链路

| 链路 | 入口 | 适用 |
|---|---|---|
| 本地 | `on_run` → `pipeline` | 印刷体/工整板书，离线且更快 |
| AI | `on_ai_recognize` → `_ai_recognize_paths` | 手写/双栏/真实照片，需上传并等待推理 |

工具栏 `Engine`（Auto/Local/AI）决定 `on_recognize` 走哪条链路；
本地 `on_run` 在后台线程跑 `pipeline`（模型加载时界面不假死）。
两条最终都产出 `Document`，编辑、预览、导出、笔记完全复用。

### 0.4 错误处理约定

- 文件不存在 → `FileNotFoundError`；存在但读不了 → `ValueError`；
- 外部命令失败 → `RuntimeError`（带日志路径）；
- GUI 捕获后弹窗，不让异常把窗口卡死。

### 0.5 一条命令验证全链路

```powershell
python main.py assets/test_text.png data/exports
# 期望: 5 个区域 / 5 个块,生成 result.tex + result.pdf
```

---

## 1. 分工索引

| 人 | 主讲 | 详细清单 | 三个必讲函数 |
|---|---|---|---|
| A 胡秉善 | 架构、集成、预览/导出、演示 | [A](member-guides/答辩代码清单_A.md) | `pipeline` / `compile_pdf` / `PreviewPane._compile_latest` |
| B 郭佳欣 | 增强、切行、分类 | [B](member-guides/答辩代码清单_B.md) | `split_lines` / `classify_line` / `ensure_foreground_white` |
| C 陶谱州 | OCR/公式、转义、合成 | [C](member-guides/答辩代码清单_C.md) | `recognize` / `escape_latex` / `build_body` |
| D 李若宸 | 编辑/合并/撤销、笔记、评估 | [D](member-guides/答辩代码清单_D.md) | `append_to_note` / `_on_block_edited` / `cer` |

---

## 2. 交叉结对

| 人 | 需要看懂对方什么 | 原因 |
|---|---|---|
| B | `recog/engine.recognize` 的输入输出 | Region 直接影响 C |
| C | `layout/segment.analyze_layout` 的 Region | 分派 text/formula |
| D | `Block` 字段与 `build_body` | 编辑/预览/笔记都依赖 |
| A | 所有入口签名 | 集成、评审、演示兜底 |

---

## 3. 演示动线与代码

| 演示动作 | 代码 |
|---|---|
| 导入照片（自动识别） | `on_import` → `on_recognize` → 按 Engine 走 `vlm.transcribe_array` 或 `pipeline` |
| 裁剪/透视矫正 | `on_crop` → `CropDialog` → `cv2.warpPerspective` → 重新识别 |
| 改一行 | `show_blocks` → `_on_block_edited` → `_rebuild_tex` |
| 删除整行/行合并/分页/页合并 | `_delete_block` / `_merge_row` / `_split_page` / `_merge_page` → `compose.builder` |
| 实时预览 | `PreviewPane.schedule` → 后台 pdflatex → `render_pdf_pages` |
| 导出 PDF | `_rebuild_tex` → `export_tex` → `compile_pdf` |
| 存入笔记 | `on_save_note` → `append_to_note` |
| 展示笔记 | `on_show_notes` → `NotesDialog` |

---

## 4. 老师可能追问

1. **为什么不做端到端大模型？** 离线可用、成本可控、结果可编辑；手写再切 AI。
2. **准确率多少？** 合成集：行数 100%、分类 100%、文字 CER 1.3%、公式匹配 50%；
   实拍另按人工可用率统计。
3. **AI 用在哪？** 骨架/文档起草 + 运行时视觉模型；范围见 README「诚信声明」。
4. **最难的地方？** 接口冻结 + 两条识别链路 + 编辑后的一致性。
