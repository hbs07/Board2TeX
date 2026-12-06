# 答辩代码清单 · D（李若宸 · 应用与评估）

> 你负责：编辑/校对、行页合并与撤销、笔记库、评估指标。
> 答辩目标：能解释**识别结果怎么变成用户满意的文档**，以及**怎么量化效果**。

---

## 0. 先懂这些（所有人共用）

```
C 的 Document {"blocks", "tex_source"}
  → 编辑区渲染（一行一个输入框）
  → 改动写回 block["latex"]
  → _rebuild_tex() 重建正文 → 预览 / 导出
```

```python
Block = {"order": int, "type": "text"|"formula", "content": str,
         "latex": str, "confidence": float, "bbox": (x, y, w, h)}
```

---

## 1. 代码地图（按这个顺序读）

| 顺序 | 文件 | 看什么 |
|---|---|---|
| 1 | `gui/main_window.py` 编辑区 | `show_blocks` / `_on_block_edited` |
| 2 | 同文件结构操作 | `_move_block` / `_delete_block` / `_merge_row` / `_merge_page` / `_split_page` / `_undo` |
| 3 | `gui/crop_dialog.py` | 四角拖拽 + `getPerspectiveTransform` 裁剪 |
| 3 | `vault/db.py` | 笔记表与追加 |
| 4 | `gui/notes_dialog.py` | 新建/预览/删除 |
| 5 | `eval/metrics.py` | CER / 公式匹配 / 可用率 |
| 6 | `eval/run_eval.py` | 评估流程与报告 |

---

## 2. 核心逻辑走读

### 2.1 编辑区渲染

`show_blocks()`：

1. 清空旧控件与 `block_edits`；
2. 按 `_page_sizes` 插页标题（`Page N · name`）；
3. 每行一个 `QFrame`：序号、类型徽章、置信度、输入框、`↑ ↓ M P`；
4. 输入框 `textChanged` → `_on_block_edited(order, text)`；
5. 低置信度判断：
   - 文字：`0 < conf < 0.85`；
   - 公式：空结果或花括号不配对（pix2tex 置信度固定 0.8，不能当依据）。

### 2.2 改动写回与重建

```python
def _on_block_edited(self, order, text):
    self._clear_undo()          # 文本改动后旧合并快照不再安全
    for b in self.doc["blocks"]:
        if b["order"] == order:
            b["latex"] = text
            break
    self._rebuild_tex()
    self.preview_pane.schedule(self.doc["tex_source"])
```

`_rebuild_tex()`：按 `_page_sizes` 分段 → `build_body` → 每段之间 `\newpage` → 套模板。

### 2.3 结构操作与页大小

| 操作 | 函数 | 对 `page_sizes` 的影响 |
|---|---|---|
| 行上移/下移 | `move_block` | 跨页时源页 -1、目标页 +1 |
| 删除整行 | `delete_block` | 所在页 -1；空页清理，order 重排 |
| 两行合并 | `merge_row` | 源页 -1；跨页时目标页不变；空页清理 |
| 两页合并 | `merge_page` | 两页大小相加，删掉一页 |
| 任意分页 | `split_page_at` | 所在页拆成 `[offset, size-offset]` |
| 整页重排 | `reorder_pages` | 页大小跟着页走 |

**撤销**：操作前把 `(blocks, page_sizes, page_labels)` 压栈（最多 20 步）；
文本编辑、行移动、页排序、重新识别会清空栈，避免恢复到旧文本。

### 2.4 导出

`on_export_tex` / `on_export_pdf` 都先：

```python
self._rebuild_tex()      # 把编辑后的 blocks 重新写进 doc["tex_source"]
```

PDF 再走 `compile_pdf`（xelatex，带日志路径错误处理）。

### 2.5 笔记库（`vault/db.py`）

```sql
notes(id, title, body, created_at, updated_at)
```

- `body` 只存 LaTeX 正文（不含模板头）；
- `append_to_note`：`old.rstrip() + "\n\n\\newpage\n\n" + new.lstrip()`，
  并刷新 `updated_at`；
- 「Save to Note」：选择已有笔记或新建 → 追加当前正文；
- 「Notes」：新建、预览（套模板编译）、删除。

### 2.6 评估（`eval/`）

| 指标 | 做法 |
|---|---|
| 文字 CER | 编辑距离 ÷ 参考长度，空格先归一化 |
| 公式完全匹配 | 去 `\left/\right`、`\,`、花括号、别名后比较 |
| 公式相似度 | `1 - CER`（归一化后） |
| 人工可用率 | `edits <= 3` 的样本占比 |

`run_eval.py`：逐图 `pipeline` → 按 order 对比 → 汇总 → `data/eval/report.md`。
**口径**：合成集验证算法链路；实拍用 `--mode manual`，两者不能混报。

---

## 3. 要能回答

1. **编辑后为什么导出的是新内容？** `textChanged` 写回 + 导出前 `_rebuild_tex()`。
2. **行合并怎么影响分页？** 源页 -1；跨页时目标页行数不变；空页清理。
3. **页合并怎么实现？** 页大小相加、去掉 `\newpage`、标签合并。
4. **任意分页？** `split_page_at` 把所在页一分为二；页首无效。
5. **撤销为什么会在改文字后失效？** 快照含整份 blocks，改字后恢复会丢改动。
6. **笔记怎么追加？** body 用 `\newpage` 连接，更新时间刷新。
7. **CER 怎么算？** 编辑距离/参考长度；先合并空白。
8. **为什么公式不能只看置信度？** pix2tex 不输出真实置信度，固定 0.8。
9. **删除整行怎么实现？** `delete_block` 删 Block、重排 order、页大小 -1；
   空页移除；操作前压撤销栈。

---

## 4. 三个必须现场讲的函数

| 函数 | 一句话 |
|---|---|
| `db.append_to_note` | “把正文追加到笔记末尾，用 `\newpage` 分隔并刷新时间。” |
| `MainWindow._on_block_edited` | “输入框一改就写回 block、重建 tex、触发防抖预览。” |
| `metrics.cer` | “编辑距离 ÷ 参考长度，空格先归一化。” |

---

## 5. 接口边界

- 你消费 C 的 `Block`；只改 `latex`，不动结构；
- 预览/编译由 A 的 `preview` / `exporter` 提供，你只决定“何时调用”。

---

## 6. 现场验证

```powershell
python -m pytest -q -k notes
python tools/make_eval_assets.py
python -m eval.run_eval
```

评估报告：`data/eval/report.md`；快照：`docs/03-report/Board2TeX_评估报告.md`。

---

## 7. 可能追问

- **为什么用 SQLite？** 单机零配置、标准库自带；笔记量级不需要服务端。
- **CER 之外还看什么？** 行数、分类准确率、公式完全匹配；单看 CER 会掩盖切分问题。
- **低置信度标红规则？** 文字看置信度；公式看空结果/括号配对。
- **合并/分页为什么不用重识别？** 只改结构，Block 内容不变，重建 tex 即可。

---

## 8. 60 秒自检

- [ ] 能画出“渲染 → 编辑 → 重建 → 预览/导出”的闭环；
- [ ] 能说清 `page_sizes` 在四种结构操作下怎么变；
- [ ] 能解释撤销栈为什么会被清空；
- [ ] 能背出笔记表结构与追加分隔符；
- [ ] 能解释 CER 与人工可用率的区别。
